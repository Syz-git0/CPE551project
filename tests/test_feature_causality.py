"""Verify causal features and exact forecast/target pairing.

Author: Christina Bennett
Group: 21, CPE551

Controlled test data is used only for verification, not model training.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))

from airquality.dataset import AirQualityDataset
from airquality.features import build_feature_tables


def make_test_dataset():
    """Construct a small hourly dataset with two nearby neighbors."""
    times = pd.date_range(
        "2022-01-01", periods=40, freq="h", tz="UTC"
    )

    return AirQualityDataset(
        values=np.arange(120, dtype=float).reshape(3, 40, 1),
        sensor_ids=["target", "neighbor1", "neighbor2"],
        latitudes=[37.76, 37.76, 37.76],
        longitudes=[-122.40, -122.39, -122.38],
        timestamps=times,
        feature_names=["pm2.5_atm"],
        units={"pm2.5_atm": "ug/m3"},
        source="Controlled causality test",
    )


def test_future_observations_cannot_change_features():
    """Changing all future sensors must leave earlier features identical."""
    dataset = make_test_dataset()
    origins = dataset.timestamps[24:27]

    original_features, original_targets = build_feature_tables(
        dataset,
        "target",
        forecast_origins=origins,
    )

    # Modify only observations strictly after the latest requested origin.
    # This fixture exists in memory; no project data files are modified.
    future = dataset.timestamps > origins.max()
    dataset.values[:, future, :] += 10000

    changed_features, changed_targets = build_feature_tables(
        dataset,
        "target",
        forecast_origins=origins,
    )

    pd.testing.assert_frame_equal(
        original_features, changed_features
    )

    # Future labels must respond to the changed future observations.
    assert not original_targets["observed"].equals(
        changed_targets["observed"]
    )


def test_origins_pair_with_exact_one_and_six_hour_targets():
    """Each origin has separate, correctly identified endpoint labels."""
    dataset = make_test_dataset()
    origins = dataset.timestamps[24:27]

    features, targets = build_feature_tables(
        dataset,
        "target",
        forecast_origins=origins,
    )

    assert len(features) == len(origins)
    assert len(targets) == len(origins) * 2
    assert set(targets["horizon_hours"]) == {1, 6}
    assert not targets.duplicated(
        ["sensor_id", "forecast_origin", "horizon_hours"]
    ).any()

    assert (
        targets["target_time"] - targets["forecast_origin"]
        == pd.to_timedelta(targets["horizon_hours"], unit="h")
    ).all()

    target_series = dataset.series("target", "pm2.5_atm")

    for row in targets.itertuples(index=False):
        assert row.sensor_id == "target"
        assert row.observed == target_series.loc[row.target_time]

    # Labels and target timestamps must not enter the numeric feature table.
    assert not {
        "observed", "target_time", "horizon_hours"
    }.intersection(features.columns)