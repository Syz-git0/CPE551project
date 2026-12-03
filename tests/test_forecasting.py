"""Test forecasting."""

import json
import logging

import numpy as np
import pandas as pd
import pytest
from threadpoolctl import threadpool_limits

from airquality import (AirQualityDataset, SchemaError, evaluate_forecasts,
                        fit_forecaster, predict_forecasts, predict_persistence)
from airquality.forecast_inputs import chronological_split, prepare_forecast_inputs
from airquality.timing import timed


@pytest.fixture
def dataset():
    """Create a small hourly dataset for forecast contract tests."""
    times = pd.date_range("2022-08-28", periods=192, freq="h", tz="UTC")
    values = np.empty((3, len(times), 4))
    for sensor in range(3):
        values[sensor, :, 0] = 10 + np.sin(np.arange(len(times)) / 6) + sensor
    values[:, :, 1:] = [50, 65, 1000]
    return AirQualityDataset(
        values, ["147831", "neighbor1", "neighbor2"], [37.77, 37.771, 37.78],
        [-122.4, -122.401, -122.42], times,
        ["pm2.5_atm", "humidity", "temperature", "pressure"],
        {"pm2.5_atm": "ug/m3", "humidity": "percent", "temperature": "degF", "pressure": "millibar"}, "test",
    )


@pytest.fixture
def tables(dataset):
    """Prepare features, targets and observations from the fixture."""
    return prepare_forecast_inputs(dataset)


@pytest.fixture
def fitted(tables):
    """Fit a tree forecaster using the training portion of the fixture."""
    features, targets, _ = tables
    train_x, train_y = chronological_split(features, targets, start="2022-08-28", end="2022-09-01")
    val_x, val_y = chronological_split(features, targets, start="2022-09-01", end="2022-09-04")
    with threadpool_limits(limits=2):
        model = fit_forecaster(train_x, train_y, model_name="tree",
                               validation_features=val_x, validation_targets=val_y)
    return model, val_x, val_y


def test_preparation_preserves_inputs_and_paired_labels(dataset, tables):
    """Keep forecast labels paired with their origins while preserving source data."""
    original = dataset.values.copy()
    features, targets, observations = tables
    assert features.index.names == ["sensor_id", "forecast_origin"]
    assert observations.index.names == ["sensor_id", "utc"]
    assert "observed" not in features and "target_time" not in features
    target = targets.loc[(targets.sensor_id == "147831") & (targets.horizon_hours == 6)].iloc[30]
    assert target.observed == dataset.values[0, 36, 0]
    assert target.target_time == target.forecast_origin + pd.Timedelta(hours=6)
    assert features.attrs["timestamp_status"] == "provisional"
    np.testing.assert_array_equal(dataset.values, original)


def test_feature_values_do_not_depend_on_later_observations(dataset, tables):
    """Change later observations and verify that earlier features stay fixed."""
    original = tables[0]
    cutoff = dataset.timestamps[40]
    dataset.values[:, 41:, :] = 9999
    changed, _, _ = prepare_forecast_inputs(dataset)
    earlier = original.index.get_level_values("forecast_origin") <= cutoff
    pd.testing.assert_frame_equal(original.loc[earlier], changed.loc[earlier])
    key = ("147831", cutoff)
    assert original.loc[key, "pm25_lag_6h"] == pytest.approx(dataset.values[0, 34, 0])
    assert original.loc[key, "pm25_mean_6h"] == pytest.approx(dataset.values[0, 35:41, 0].mean())


def test_missing_hours_are_not_shortened_windows(dataset):
    """Preserve elapsed-hour windows when an intermediate reading is absent."""
    keep = np.arange(len(dataset.timestamps)) != 37
    with_gap = AirQualityDataset(dataset.values[:, keep, :], dataset.sensor_ids,
                                dataset.latitudes, dataset.longitudes, dataset.timestamps[keep],
                                dataset.feature_names, dataset.units, dataset.source)
    features, _, observations = prepare_forecast_inputs(with_gap)
    assert np.isnan(features.loc[("147831", dataset.timestamps[40]), "pm25_mean_6h"])
    assert np.isnan(observations.loc[("147831", dataset.timestamps[37]), "concentration"])


@pytest.mark.parametrize("feature, unit", [
    ("pm2.5_atm", "mg/m3"), ("humidity", "fraction"),
    ("temperature", "degC"), ("pressure", "pascal"),
])
def test_preparation_rejects_incompatible_measurement_units(dataset, feature, unit):
    """Reject environmental or PM measurements in incompatible units."""
    dataset.units[feature] = unit
    original = dataset.values.copy()
    with pytest.raises(SchemaError, match=f"Forecast input {feature} requires"):
        prepare_forecast_inputs(dataset)
    np.testing.assert_array_equal(dataset.values, original)
    assert dataset.units[feature] == unit


def test_split_purges_targets_at_validation_boundary(tables):
    """Exclude training origins whose target falls in the validation period."""
    features, targets, _ = tables
    x, y = chronological_split(features, targets, start="2022-08-28", end="2022-09-01")
    assert y.target_time.max() < pd.Timestamp("2022-09-01", tz="UTC")
    assert y.attrs["boundary_excluded_count"] == 21  # (1 + 6) labels per sensor.
    assert x.index.get_level_values("forecast_origin").max() < pd.Timestamp("2022-09-01", tz="UTC")


def test_predictions_are_label_free_and_keep_requested_horizons(fitted):
    """Predict without labels and retain each requested forecast horizon."""
    model, features, _ = fitted
    origins = features.index[:6]
    with threadpool_limits(limits=2):
        result = predict_forecasts(model, features, origins)
        reordered = predict_forecasts(model, features.iloc[:, ::-1], origins)
    pd.testing.assert_frame_equal(result, reordered)
    assert len(result) == 12
    assert result.prediction_status.eq("available").all()
    assert result.timestamp_status.eq("provisional").all()
    assert (result.target_time - result.forecast_origin == pd.to_timedelta(result.horizon_hours, unit="h")).all()
    assert "observed" not in result


def test_unavailable_feature_rows_are_returned_not_dropped(fitted):
    """Keep unavailable origins and report their prediction status."""
    model, features, _ = fitted
    origins = features.index[:2]
    changed = features.copy()
    changed.loc[origins[0]] = np.nan
    changed = changed.drop(index=origins[1])
    result = predict_forecasts(model, changed, origins)
    assert result.model_prediction.isna().all()
    assert set(result.status_reason) == {"all_features_missing", "missing_feature_row"}


@pytest.mark.parametrize("problem", ["label_column", "duplicate", "naive", "unit", "string"])
def test_invalid_feature_contract_is_rejected(tables, problem):
    """Reject malformed feature tables before fitting or inference."""
    features, targets, _ = tables
    changed = features.copy()
    if problem == "label_column":
        changed["observed"] = 1
    elif problem == "duplicate":
        changed = pd.concat([changed, changed.iloc[:1]])
    elif problem == "naive":
        changed.index = pd.MultiIndex.from_arrays([
            changed.index.get_level_values(0), changed.index.get_level_values(1).tz_localize(None),
        ], names=changed.index.names)
    elif problem == "unit":
        changed.attrs["units"] = "mg/m3"
    else:
        changed["text"] = "bad"
    with pytest.raises(SchemaError):
        fit_forecaster(changed, targets, model_name="tree")


def test_training_validation_overlap_is_rejected(tables):
    """Reject training targets that overlap the validation period."""
    features, targets, _ = tables
    with pytest.raises(SchemaError, match="Validation must follow"):
        fit_forecaster(features, targets, model_name="tree",
                       validation_features=features, validation_targets=targets)


def test_training_target_units_cannot_silently_differ(tables):
    """Check target concentration units before fitting the model."""
    features, targets, _ = tables
    targets = targets.copy()
    targets.attrs["units"] = "mg/m3"
    with pytest.raises(SchemaError, match="target units"):
        fit_forecaster(features, targets, model_name="tree")


@pytest.mark.parametrize("name", ["chronos", "graph"])
def test_unpublished_backends_never_silently_fall_back(tables, name):
    """Raise an explicit error for unsupported public model backends."""
    features, targets, _ = tables
    with pytest.raises(NotImplementedError):
        fit_forecaster(features, targets, model_name=name)


def readings(values):
    """Index concentration values by sensor and UTC hour."""
    times = pd.date_range("2022-09-01", periods=len(values), freq="h", tz="UTC")
    index = pd.MultiIndex.from_product([["147831"], times], names=["sensor_id", "utc"])
    return pd.DataFrame({"concentration": np.array(values, dtype=float)}, index=index)


@pytest.mark.parametrize("bad, expected", [(np.nan, "missing_origin_reading"),
                                         (-1, "invalid_origin_reading"), (np.inf, "invalid_origin_reading")])
def test_persistence_requires_valid_origin_without_filling(bad, expected):
    """Require a valid issuance-time reading for strict persistence."""
    observations = readings([10, bad, 999])
    origins = observations.index[1:2].set_names(["sensor_id", "forecast_origin"])
    result = predict_persistence(observations, origins)
    assert len(result) == 2 and result.baseline_prediction.isna().all()
    assert result.prediction_status.eq("unavailable").all()
    assert result.status_reason.eq(expected).all()
    assert result.baseline_source_time.isna().all()


def test_explicit_bounded_persistence_cannot_use_future():
    """Restrict bounded persistence to eligible readings at or before issuance."""
    observations = readings([10, np.nan, np.nan, 999])
    origins = observations.index[1:3].set_names(["sensor_id", "forecast_origin"])
    result = predict_persistence(observations, origins, max_age_hours=1)
    first = result.loc[result.forecast_origin == observations.index[1][1]]
    second = result.loc[result.forecast_origin == observations.index[2][1]]
    assert first.baseline_prediction.eq(10).all() and first.baseline_age_hours.eq(1).all()
    assert second.baseline_prediction.isna().all()
    assert (first.baseline_source_time <= first.forecast_origin).all()


def test_strict_persistence_uses_same_reading_for_both_horizons():
    """Use one origin reading for both persistence horizons."""
    observations = readings([10, 15, 999])
    origins = observations.index[:2].set_names(["sensor_id", "forecast_origin"])
    result = predict_persistence(observations, origins)
    assert result.baseline_prediction.tolist() == [10, 15, 10, 15]
    assert result.baseline_age_hours.eq(0).all()
    assert (result.baseline_source_time == result.forecast_origin).all()


def evaluation_tables():
    """Build paired observation and forecast tables for scoring."""
    observations = readings([9, 18, 33])
    origins = observations.index.set_names(["sensor_id", "forecast_origin"])
    baseline = predict_persistence(observations, origins, horizons=(1,))
    targets = baseline[["sensor_id", "forecast_origin", "target_time", "horizon_hours"]].copy()
    targets["observed"] = [10., 20., 30.]
    first = baseline.drop(columns=["baseline_prediction"]).copy()
    first["model_name"] = "first"
    first["model_prediction"] = [10., 18., 34.]
    second = first.copy()
    second["model_name"] = "second"
    second["model_prediction"] = [np.nan, 22., 32.]
    return pd.concat([first, second], ignore_index=True), baseline, targets


def test_shared_mask_excludes_for_every_method_and_reports_reasons():
    """Score all methods on shared rows and retain the exclusion reason."""
    models, baseline, targets = evaluation_tables()
    records, scores = evaluate_forecasts(models, baseline, targets)
    assert scores.paired_count.eq(2).all() and scores.excluded_count.eq(1).all()
    first = scores.loc[scores.model_name == "first"].iloc[0]
    assert first.mae == 3 and first.rmse == pytest.approx(3.1622776601683795)
    assert json.loads(first.excluded_reason_counts) == {"model:second:missing_prediction_or_record": 1}
    assert records.groupby("model_name").evaluation_status.apply(lambda values: (values == "excluded").sum()).eq(1).all()
    assert scores.timestamp_status.eq("provisional").all()


def test_entire_missing_model_row_is_explicitly_excluded():
    """Report a missing prediction row as an excluded case."""
    models, baseline, targets = evaluation_tables()
    models = models.drop(index=3)
    records, scores = evaluate_forecasts(models, baseline, targets)
    assert scores.excluded_count.eq(1).all()
    assert records.loc[(records.model_name == "second") & (records.forecast_origin == baseline.forecast_origin.iloc[0]),
                       "model_prediction"].isna().all()


def test_no_common_pairs_reports_unavailable_scores_not_zero():
    """Report unavailable metrics when no observation pairs can be scored."""
    models, baseline, targets = evaluation_tables()
    targets["observed"] = np.nan
    _, scores = evaluate_forecasts(models, baseline, targets)
    assert scores.mae.isna().all() and scores.rmse.isna().all()
    assert scores.score_status.eq("no_common_pairs").all() and scores.excluded_count.eq(3).all()


def test_multiple_exclusion_reasons_are_retained_for_the_same_case():
    """Preserve multiple reasons for excluding a single forecast."""
    models, baseline, targets = evaluation_tables()
    targets.loc[0, "observed"] = np.nan
    baseline.loc[0, "baseline_prediction"] = np.nan
    baseline.loc[0, "prediction_status"] = "unavailable"
    baseline.loc[0, "status_reason"] = "missing_origin_reading"
    records, scores = evaluate_forecasts(models, baseline, targets)
    counts = json.loads(scores.excluded_reason_counts.iloc[0])
    assert counts == {"missing_observed": 1, "missing_origin_reading": 1,
                      "model:second:missing_prediction_or_record": 1}
    assert scores.excluded_count.eq(1).all()
    assert records.loc[records.evaluation_status == "excluded", "status_reason"].str.contains("missing_origin_reading").all()


@pytest.mark.parametrize("problem", ["duplicate", "target_time", "units"])
def test_incompatible_evaluation_tables_fail(problem):
    """Reject incompatible prediction and observation tables."""
    models, baseline, targets = evaluation_tables()
    if problem == "duplicate":
        targets = pd.concat([targets, targets.iloc[:1]])
    elif problem == "target_time":
        targets["target_time"] += pd.Timedelta(hours=1)
    else:
        models["units"] = "mg/m3"
    with pytest.raises(SchemaError):
        evaluate_forecasts(models, baseline, targets)


def test_timing_preserves_return_values_metadata_and_exception(caplog):
    """Preserve the wrapped function's result, metadata and original exception."""
    @timed
    def example(value):
        """Original docstring."""
        return value
    original = RuntimeError("failure")
    @timed
    def fail():
        """Raise the original exception to exercise failure logging."""
        raise original
    with caplog.at_level(logging.INFO, logger="airquality.timing"):
        assert example(5) == 5 and example.__name__ == "example"
        with pytest.raises(RuntimeError) as caught:
            fail()
    assert caught.value is original and example.__doc__ == "Original docstring."
    assert [record.function_status for record in caplog.records] == ["success", "failed"]


def test_random_forest_uses_shared_feature_table(dataset):
    """Train a forest on the shared columns and predict both horizons by name."""
    from sklearn.ensemble import RandomForestRegressor
    from airquality.features import build_feature_tables

    features, targets = build_feature_tables(dataset, "147831")
    train_x, train_y = chronological_split(features, targets, start="2022-08-28", end="2022-09-01")
    val_x, val_y = chronological_split(features, targets, start="2022-09-01", end="2022-09-04")
    model = fit_forecaster(train_x, train_y, model_name="random_forest",
                           validation_features=val_x, validation_targets=val_y)
    assert model.feature_names == tuple(features.columns)
    assert "neighbor_pm25_lag_0h" in model.feature_names
    assert all(isinstance(estimator[-1], RandomForestRegressor)
               for estimator in model.estimators.values())
    predictions = predict_forecasts(model, val_x.iloc[:, ::-1], val_x.index[:3])
    assert predictions.model_name.eq("random_forest").all()
    assert predictions.groupby("horizon_hours").size().to_dict() == {1: 3, 6: 3}
    assert np.isfinite(predictions.model_prediction).all()
