"""Tests for geographic eligibility, weighting, history, and causal features.

Author: Christina Bennett
Group: 21, CPE551

Controlled fixtures verify behavior without modifying project datasets.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))

from airquality.dataset import AirQualityDataset
from airquality.features import build_feature_tables
from airquality.forecast_schema import validate_features


def make_dataset(include_weather=False):
    """Construct target, nearby, and distant sensors with known readings."""
    times = pd.date_range(
        "2022-01-01", periods=40, freq="h", tz="UTC"
    )
    names = ["pm2.5_atm"]
    units = {"pm2.5_atm": "ug/m3"}

    if include_weather:
        names += ["humidity", "temperature", "pressure"]
        units.update({
            "humidity": "percent",
            "temperature": "degF",
            "pressure": "millibar",
        })

    values = np.empty((4, 40, len(names)), dtype=float)
    for position, concentration in enumerate([100, 10, 20, 9999]):
        values[position, :, 0] = concentration

    if include_weather:
        values[:, :, 1] = 50
        values[:, :, 2] = 70
        values[:, :, 3] = 1000

    return AirQualityDataset(
        values=values,
        sensor_ids=["target", "near1", "near2", "far"],
        latitudes=[37.76, 37.77, 37.78, 37.96],
        longitudes=[-122.40] * 4,
        timestamps=times,
        feature_names=names,
        units=units,
        source="Controlled feature tests",
    )


def build_at(dataset, positions=(24,), **settings):
    """Build features for explicitly selected origins."""
    return build_feature_tables(
        dataset,
        "target",
        forecast_origins=dataset.timestamps[list(positions)],
        **settings,
    )


def test_geographic_selection_and_inverse_distance_weighting():
    """Exclude the target/distant sensor and verify inverse-distance weights."""
    dataset = make_dataset()
    features, _ = build_at(dataset, max_distance_km=5, max_neighbors=2)

    selected = {
        item["sensor_id"] for item in features.attrs["neighbors"]
    }
    assert selected == {"near1", "near2"}
    assert features.iloc[0]["neighbor_eligible_count"] == 2

    # Along one meridian, the distances are in the ratio 1:2.
    # Inverse-distance weights are therefore in the ratio 2:1.
    expected = (10 * 2 + 20) / 3
    assert np.isclose(
        features.iloc[0]["neighbor_pm25_lag_0h"],
        expected,
        rtol=1e-10,
        atol=1e-10,
    )


def test_maximum_neighbor_count_selects_closest_sensor():
    """A one-neighbor limit must select the closest eligible sensor."""
    features, _ = build_at(make_dataset(), max_neighbors=1)

    assert features.attrs["neighbors"][0]["sensor_id"] == "near1"
    assert len(features.attrs["neighbors"]) == 1
    assert np.isclose(
        features.iloc[0]["neighbor_pm25_lag_0h"], 10
    )


def test_weights_renormalize_over_valid_available_neighbors():
    """Missing, negative, and infinite readings cannot influence the mean."""
    for invalid in [np.nan, -1.0, np.inf]:
        dataset = make_dataset()
        dataset.values[1, 24, 0] = invalid
        features, _ = build_at(dataset, max_neighbors=2)

        assert features.iloc[0]["neighbor_available_count_lag_0h"] == 1
        assert np.isclose(
            features.iloc[0]["neighbor_pm25_lag_0h"], 20
        )


def test_minimum_neighbor_requirement_is_enforced():
    """Insufficient neighbors produce NaN rather than a fabricated average."""
    dataset = make_dataset()
    dataset.values[1, 24, 0] = np.nan
    features, _ = build_at(
        dataset, max_neighbors=2, min_neighbors=2
    )

    assert features.iloc[0]["neighbor_available_count_lag_0h"] == 1
    assert pd.isna(features.iloc[0]["neighbor_pm25_lag_0h"])
    assert features.iloc[0]["neighbor_history_complete"] == 0


def test_no_eligible_neighbors_remain_explicitly_unavailable():
    """A restrictive radius must not silently admit distant sensors."""
    features, _ = build_at(
        make_dataset(), max_distance_km=0.1
    )

    assert features.iloc[0]["neighbor_eligible_count"] == 0
    assert features.iloc[0]["neighbor_available_count_lag_0h"] == 0
    assert pd.isna(features.iloc[0]["neighbor_pm25_lag_0h"])


def test_invalid_neighbor_coordinates_are_excluded():
    """A sensor without valid coordinates cannot become a spatial neighbor."""
    dataset = make_dataset()

    # Mutate only this fixture to exercise the feature producer's guard.
    dataset.latitudes[1] = np.nan
    features, _ = build_at(dataset)

    assert {
        item["sensor_id"] for item in features.attrs["neighbors"]
    } == {"near2"}
    assert np.isclose(
        features.iloc[0]["neighbor_pm25_lag_0h"], 20
    )


def test_colocated_sensor_does_not_cause_division_by_zero():
    """The documented distance floor keeps colocated weighting finite."""
    dataset = make_dataset()
    dataset.latitudes[1] = dataset.latitudes[0]
    features, _ = build_at(dataset, max_neighbors=2)

    value = features.iloc[0]["neighbor_pm25_lag_0h"]
    assert np.isfinite(value)
    assert 10 <= value < 10.1


def test_insufficient_initial_history_is_not_filled():
    """Early origins retain unavailable lags and incomplete-history flags."""
    features, _ = build_at(make_dataset(), positions=(0,))

    assert len(features) == 1
    assert features.iloc[0]["target_pm25_lag_0h"] == 100
    assert pd.isna(features.iloc[0]["target_pm25_lag_1h"])
    assert pd.isna(features.iloc[0]["target_pm25_lag_24h"])
    assert features.iloc[0]["target_history_complete"] == 0


def test_missing_hour_is_not_replaced_by_previous_available_row():
    """Elapsed-hour lags must preserve a gap in the observation timeline."""
    original = make_dataset()
    keep = np.ones(len(original.timestamps), dtype=bool)
    keep[1] = False

    dataset = AirQualityDataset(
        values=original.values[:, keep, :],
        sensor_ids=original.sensor_ids,
        latitudes=original.latitudes,
        longitudes=original.longitudes,
        timestamps=original.timestamps[keep],
        feature_names=original.feature_names,
        units=original.units,
        source=original.source,
    )

    features, _ = build_feature_tables(
        dataset,
        "target",
        forecast_origins=original.timestamps[[2]],
        lag_hours=(0, 1, 2),
    )

    assert pd.isna(features.iloc[0]["target_pm25_lag_1h"])
    assert features.iloc[0]["target_pm25_lag_2h"] == 100
    assert features.iloc[0]["neighbor_available_count_lag_1h"] == 0


def test_unavailable_future_target_is_not_manufactured():
    """Retain both horizon rows even when the six-hour label is unavailable."""
    dataset = make_dataset()
    _, targets = build_at(dataset, positions=(38,))

    assert len(targets) == 2
    one_hour = targets.loc[targets.horizon_hours.eq(1)].iloc[0]
    six_hour = targets.loc[targets.horizon_hours.eq(6)].iloc[0]

    assert one_hour.target_time == dataset.timestamps[38] + pd.Timedelta(hours=1)
    assert six_hour.target_time == dataset.timestamps[38] + pd.Timedelta(hours=6)
    assert one_hour.observed == 100
    assert pd.isna(six_hour.observed)


def test_future_weather_and_pm25_cannot_change_earlier_features():
    """Changing future readings must not alter any earlier feature values."""
    dataset = make_dataset(include_weather=True)
    origins = dataset.timestamps[24:27]

    before, before_targets = build_feature_tables(
        dataset, "target", forecast_origins=origins
    )
    assert {"humidity", "temperature", "pressure"}.issubset(before.columns)

    future = dataset.timestamps > origins.max()
    dataset.values[:, future, :] += 10000

    after, after_targets = build_feature_tables(
        dataset, "target", forecast_origins=origins
    )

    pd.testing.assert_frame_equal(before, after)
    assert not before_targets["observed"].equals(
        after_targets["observed"]
    )


def test_feature_table_remains_compatible_with_shared_schema():
    """Numeric features exclude labels and satisfy the actual shared schema."""
    features, _ = build_at(make_dataset(include_weather=True))

    validate_features(features)
    assert not {
        "observed", "target_time", "model_prediction", "baseline_prediction"
    }.intersection(features.columns)