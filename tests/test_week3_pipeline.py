"""Test week3 pipeline."""

from copy import deepcopy
import ast
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from threadpoolctl import threadpool_limits

from airquality import AirQualityDataset, SchemaError
from airquality.data_io import file_digest, write_table
from airquality.forecast_inputs import prepare_forecast_inputs
from airquality.replay import replay_forecasts
from airquality.model_data import load_data, positions, tree_features
from airquality.models import GlobalGradientBoosting
from airquality.study import next_day_inputs, run_next_day_study
from airquality.study import validate_frozen_selection


def test_main_notebook_is_valid_and_code_compiles():
    """Catch malformed notebook merges and invalid Python before the demo."""
    import nbformat

    path = Path(__file__).resolve().parents[1] / "main.ipynb"
    notebook = nbformat.read(path, as_version=4)
    nbformat.validate(notebook)
    for cell in notebook.cells:
        if cell.cell_type == "code":
            ast.parse(cell.source)


def dataset_from(data):
    """Convert the forecast fixture into an AirQualityDataset."""
    values = np.concatenate([data.pm25[:, :, None], data.environment], axis=-1).transpose(1, 0, 2)
    return AirQualityDataset(values, data.sensor_ids, data.coordinates[:, 0], data.coordinates[:, 1],
        data.times, ["pm2.5_atm", "humidity", "temperature", "pressure"],
        {"pm2.5_atm": "ug/m3", "humidity": "percent", "temperature": "degF", "pressure": "millibar"}, "test")


@pytest.mark.parametrize("name,unit", [("pm2.5_atm", "mg/m3"), ("temperature", "degC"),
                                        ("humidity", "fraction"), ("pressure", "Pa")])
def test_both_feature_paths_reject_incompatible_units(data, name, unit):
    """Require compatible measurement units in both feature pipelines."""
    source = dataset_from(data)
    source.units[name] = unit
    with pytest.raises(SchemaError):
        load_data(dataset=source)
    with pytest.raises(SchemaError):
        prepare_forecast_inputs(source)


def test_missing_hour_remains_a_missing_hour_in_all_model_arrays(data):
    """Preserve a missing hourly slot across aligned model inputs."""
    source = dataset_from(data)
    keep = np.arange(len(source.timestamps)) != 25
    source = AirQualityDataset(source.values[:, keep], source.sensor_ids, source.latitudes,
        source.longitudes, source.timestamps[keep], source.feature_names, source.units, source.source)
    aligned = load_data(dataset=source)
    assert len(aligned.times) == len(data.times)
    assert np.isnan(aligned.pm25[25]).all()
    features, names = tree_features(aligned)
    assert np.isnan(features[26, :, names.index("pm25_lag_1h")]).all()
    assert np.isnan(features[26, :, names.index("pm25_mean_6h")]).all()


def test_real_tree_queue_predictions_match_batch_and_ignore_future(data):
    """Compare queue and batch tree predictions and perturb future observations."""
    origins = positions(data, "validation", limit=4)
    start = data.times[origins[0]]
    end = start + pd.Timedelta(hours=4)
    with threadpool_limits(limits=2):
        model = GlobalGradientBoosting(max_iter=3)
        model.fit_predict(data, origins, train_limit=24)
        replay = pd.DataFrame(replay_forecasts(data, model, start=start, end=end, context_hours=25))
        requested = data.times.get_indexer(pd.date_range(start, end, freq="h", inclusive="left"))
        batch = model.predict(data, requested)
        np.testing.assert_allclose(replay.model_prediction.to_numpy().reshape(-1, 2), batch)
        changed = deepcopy(data)
        changed.pm25[requested[0] + 1:] = 99999
        changed.environment[requested[0] + 1:] = -99999
        first = list(replay_forecasts(changed, model, start=start, end=start + pd.Timedelta(hours=1), context_hours=25))
    np.testing.assert_allclose([row["model_prediction"] for row in first], batch[0])
    assert replay.window_end.equals(replay.forecast_origin)
    assert replay.queued_hours.eq(25).all()
    assert replay.groupby("horizon_hours").forecast_origin.apply(lambda x: x.is_monotonic_increasing).all()
    assert (replay.target_time - replay.forecast_origin == pd.to_timedelta(replay.horizon_hours, unit="h")).all()
    assert "observed" not in replay


def test_replay_empty_warmup_and_timezone_boundaries(data):
    """Check warmup, empty ranges and UTC boundaries before replay prediction."""
    class MustNotPredict:
        """Detect model calls before replay has sufficient history."""
        def predict(self, *args, **kwargs):
            """Fail if replay requests a prediction without enough history."""
            raise AssertionError("Insufficient context must not call the model")
    start = data.times[0]
    rows = list(replay_forecasts(data, MustNotPredict(), start=start,
        end=start + pd.Timedelta(hours=2), context_hours=25))
    assert len(rows) == 4 and all(row["status_reason"] == "insufficient_history" for row in rows)
    assert list(replay_forecasts(data, MustNotPredict(), start=data.times[-1] + pd.Timedelta(hours=1),
        end=data.times[-1] + pd.Timedelta(hours=2))) == []
    with pytest.raises(SchemaError):
        list(replay_forecasts(data, MustNotPredict(), start="2022-09-01", end="2022-09-02"))
    with pytest.raises(ValueError):
        list(replay_forecasts(data, MustNotPredict(), start=start, end=start))


def test_csv_roundtrip_preserves_precision_flags_nulls_and_metadata(tmp_path):
    """Round-trip numeric precision, validity flags and metadata through CSV."""
    frame = pd.DataFrame({"raw": [15.9, np.nan, -1.], "valid": [True, False, False]},
        index=pd.date_range("2022-01-01", periods=3, freq="h", tz="UTC", name="utc"))
    frame.attrs.update(units="ug/m3", timestamp_status="provisional")
    path = tmp_path / "aligned.csv"
    info = write_table(frame, path)
    restored = pd.read_csv(path, index_col=0, parse_dates=True)
    pd.testing.assert_frame_equal(frame, restored, check_freq=False)
    assert info["sha256"] == file_digest(path)
    assert json.loads(path.with_suffix(".metadata.json").read_text())["attributes"] == frame.attrs


def test_next_day_labels_are_24_slots_and_inputs_cannot_see_tomorrow(data):
    """Require full next-day labels and exclude tomorrow's values from features."""
    features, labels = next_day_inputs(data)
    first = labels.loc[labels.sensor_id == "147831"].iloc[2]
    origin = data.times.get_loc(first.forecast_origin)
    assert first.forecast_origin.hour == 7
    assert first.target_window_start_utc == first.forecast_origin + pd.Timedelta(hours=1)
    assert first.target_window_end_utc == first.forecast_origin + pd.Timedelta(hours=25)
    assert first.observed == pytest.approx(data.pm25[origin + 1:origin + 25, 0].mean())
    changed = deepcopy(data)
    changed.pm25[origin + 1:] = 9999
    changed.environment[origin + 1:] = 9999
    other_features, _ = next_day_inputs(changed)
    np.testing.assert_array_equal(features[:3], other_features[:3])
    changed.pm25[origin + 2, 0] = np.nan
    _, other_labels = next_day_inputs(changed)
    row = other_labels.loc[(other_labels.sensor_id == "147831")
                           & (other_labels.forecast_origin == first.forecast_origin)].iloc[0]
    assert row.valid_hours == 23 and np.isnan(row.observed)


def test_next_day_split_purges_crossing_windows_and_reports_matched_scores(data, tmp_path):
    """Exclude cross-split daily windows and score methods on matched days."""
    result = run_next_day_study(data, tmp_path, threads=2)
    for split, end in (("validation", "2022-11-01"), ("test", "2023-01-01")):
        records = result[split]["records"]
        scores = result[split]["scores"]
        assert records.target_window_end_utc.le(pd.Timestamp(end, tz="UTC")).all()
        assert scores.paired_count.nunique() == 1 and scores.paired_count.min() > 0
    config = json.loads((tmp_path / "configuration.json").read_text())
    assert config["refit_on_validation"] is False


def test_final_test_gate_rejects_changed_settings_before_reading_artifacts(tmp_path):
    """Reject changed model settings before accessing fitted artifacts."""
    path = tmp_path / "selection.json"
    path.write_text(json.dumps({"settings": {"seed": 42}}))
    with pytest.raises(ValueError, match="seed"):
        validate_frozen_selection(SimpleNamespace(selection=path, seed=123))


def test_final_test_gate_cannot_substitute_an_unverified_dataset(tmp_path):
    """Require the packaged input data for frozen test inference."""
    with pytest.raises(ValueError, match="packaged data"):
        validate_frozen_selection(SimpleNamespace(data_folder=tmp_path, selection=tmp_path / "absent.json"))


def test_final_test_gate_rejects_a_mutated_fitted_artifact(tmp_path, monkeypatch):
    """Detect a changed fitted checkpoint through its saved digest."""
    import airquality.study as artifacts
    monkeypatch.setattr(artifacts, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(artifacts, "experiment_hashes", lambda: {"input": "unchanged"})
    folder = tmp_path / "validation"
    folder.mkdir()
    scores, checkpoint = folder / "scores.csv", folder / "model.bin"
    scores.write_text("validation scores\n")
    checkpoint.write_bytes(b"frozen fitted artifact")
    selection = {"settings": {}, "experiment_hashes": {"input": "unchanged"},
        "checkpoint_hashes": {"validation/model.bin": file_digest(checkpoint)},
        "validation_folder": "validation", "validation_scores_sha256": file_digest(scores)}
    path = tmp_path / "selection.json"
    path.write_text(json.dumps(selection))
    assert validate_frozen_selection(SimpleNamespace(selection=path)) == selection
    checkpoint.write_bytes(b"changed fitted artifact")
    with pytest.raises(ValueError, match="Fitted artifact changed"):
        validate_frozen_selection(SimpleNamespace(selection=path))


@pytest.mark.parametrize("origins", [np.array([-1]), np.array([0, 0]), np.array([1.5]), np.array([], dtype=int)])
def test_prediction_indices_cannot_wrap_or_repeat(data, origins):
    """Reject origins that could wrap, repeat or select invalid array positions."""
    from airquality.model_data import validate_prediction_origins
    with pytest.raises(ValueError, match="origins"):
        validate_prediction_origins(data, origins)
