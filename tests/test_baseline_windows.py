"""Check rolling-baseline horizons and incomplete historical windows."""

import numpy as np
import pandas as pd
import pytest

from airquality.baseline import predict_rolling_average
from airquality.dataset import AirQualityDataset
from airquality.forecast_inputs import (
    EXPERIMENT_SPLITS,
    chronological_split,
    prepare_forecast_inputs,
)


@pytest.fixture(scope="module")
def baseline_inputs():
    """Load the project's agreed validation period once for these tests."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    dataset = AirQualityDataset.from_purpleair(root / "data" / "PurpleAirSF-1H")
    features, targets, observations = prepare_forecast_inputs(
        dataset, end=EXPERIMENT_SPLITS["validation"][1]
    )
    validation_features, _ = chronological_split(
        features,
        targets,
        start=EXPERIMENT_SPLITS["validation"][0],
        end=EXPERIMENT_SPLITS["validation"][1],
    )
    origin = validation_features.index[
        validation_features.index.get_level_values("sensor_id") == "147831"
    ][0]
    requested = pd.MultiIndex.from_tuples(
        [origin], names=["sensor_id", "forecast_origin"]
    )
    return observations, origin, requested


def test_one_and_six_hour_predictions_use_the_same_origin_window(baseline_inputs):
    observations, origin, requested = baseline_inputs
    rows = predict_rolling_average(observations, requested, window_hours=6)

    assert set(rows["horizon_hours"]) == {1, 6}
    assert rows["prediction_status"].eq("available").all()
    assert rows["baseline_prediction"].notna().all()
    assert rows["baseline_prediction"].nunique() == 1
    assert rows["window_end_utc"].eq(origin[1]).all()
    assert rows["window_start_utc"].eq(
        origin[1] - pd.Timedelta(hours=5)
    ).all()

    for horizon in (1, 6):
        row = rows.loc[rows["horizon_hours"] == horizon].iloc[0]
        assert row["target_time"] == origin[1] + pd.Timedelta(hours=horizon)


def test_missing_validation_hour_makes_both_horizons_unavailable(baseline_inputs):
    observations, origin, requested = baseline_inputs
    with_gap = observations.copy(deep=True)
    with_gap.loc[
        ("147831", origin[1] - pd.Timedelta(hours=2)), "concentration"
    ] = np.nan

    rows = predict_rolling_average(with_gap, requested, window_hours=6)

    assert set(rows["horizon_hours"]) == {1, 6}
    assert rows["baseline_prediction"].isna().all()
    assert rows["prediction_status"].eq("unavailable").all()
    assert rows["missing_hour_count"].eq(1).all()
    assert rows["status_reason"].str.contains("missing_window_hours=1").all()


def test_insufficient_initial_history_is_unavailable(baseline_inputs):
    observations, _, _ = baseline_inputs
    first_hour = observations.index.get_level_values("utc").min()
    requested = pd.MultiIndex.from_tuples(
        [("147831", first_hour)],
        names=["sensor_id", "forecast_origin"],
    )

    rows = predict_rolling_average(observations, requested, window_hours=6)

    assert set(rows["horizon_hours"]) == {1, 6}
    assert rows["baseline_prediction"].isna().all()
    assert rows["prediction_status"].eq("unavailable").all()
    assert rows["missing_hour_count"].ge(5).all()