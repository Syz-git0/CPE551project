"""Test dataset addition."""

import numpy as np
import pandas as pd
import pytest

from airquality import AirQualityDataset, SchemaError


def sample(start=0, count=3, **overrides):
    """Build identifiable values for a short two-sensor, two-feature segment."""
    hours = np.arange(start, start + count, dtype=float)
    arguments = dict(
        values=np.stack([np.column_stack([hours, hours + 10]),
                         np.column_stack([hours + 100, hours + 110])]),
        sensor_ids=["a", "b"], latitudes=[37.7, 37.8], longitudes=[-122.4, -122.5],
        timestamps=pd.date_range("2022-01-01", periods=start + count, freq="h", tz="UTC")[start:],
        feature_names=["pm", "humidity"], units={"pm": "ug/m3", "humidity": "percent"},
        source="test",
    )
    arguments.update(overrides)
    return AirQualityDataset(**arguments)


def test_addition_sorts_and_deduplicates_without_changing_inputs():
    """Join overlapping segments in time order while preserving both inputs."""
    left, right = sample(2), sample(0)
    joined = left + right
    assert joined.shape == (2, 5, 2)
    np.testing.assert_array_equal(joined.values, sample(0, 5).values)
    joined.values[0, 0, 0] = 999
    joined.latitudes[0] = 0
    joined.sensor_ids[0] = "changed"
    assert right.values[0, 0, 0] == 0
    assert left.latitudes[0] == 37.7
    assert left.sensor_ids[0] == "a"


def test_addition_aligns_sensor_and_feature_names():
    """Align sensor and feature axes by name before combining arrays."""
    left, right = sample(0, 2), sample(2, 2)
    reordered = sample(2, 2, values=right.values[::-1, :, ::-1],
                       sensor_ids=["b", "a"], latitudes=right.latitudes[::-1],
                       longitudes=right.longitudes[::-1], feature_names=["humidity", "pm"])
    np.testing.assert_array_equal((left + reordered).values, sample(0, 4).values)


@pytest.mark.parametrize("override", [
    {"source": "other"}, {"sensor_ids": ["a", "c"]},
    {"latitudes": [37.6, 37.8]}, {"longitudes": [-122.3, -122.5]},
    {"feature_names": ["other", "humidity"], "units": {"other": "ug/m3", "humidity": "percent"}},
    {"units": {"pm": "mg/m3", "humidity": "percent"}},
])
def test_addition_rejects_incompatible_metadata(override):
    """Reject segments with different sources, units or sensor metadata."""
    with pytest.raises(SchemaError):
        sample() + sample(3, **override)


@pytest.mark.parametrize("replacement", [999, np.nan])
def test_addition_rejects_conflicting_overlap(replacement):
    """Reject disagreeing readings at a shared timestamp."""
    right = sample(2)
    right.values[0, 0, 0] = replacement
    with pytest.raises(SchemaError, match="Conflicting"):
        sample() + right


def test_addition_preserves_nan_overlap_and_timestamp_gaps():
    """Retain missing readings and time gaps across a join."""
    left, right = sample(), sample()
    left.values[0, 0, 0] = right.values[0, 0, 0] = np.nan
    assert np.isnan((left + right).values[0, 0, 0])
    joined = sample(0, 1) + sample(5, 1)
    assert joined.shape[1] == 2
    assert joined.timestamps[1] - joined.timestamps[0] == pd.Timedelta(hours=5)


def test_empty_dataset_and_invalid_operand():
    """Exercise empty dataset joins and unsupported operand types."""
    empty = sample(0, 0)
    assert "empty" in str(empty)
    assert "no timestamps" in repr(empty)
    np.testing.assert_array_equal((empty + sample()).values, sample().values)
    assert "2 sensors, 3 timestamps, 2 features" in str(sample())
    with pytest.raises(TypeError):
        sample() + 1


@pytest.mark.parametrize("override", [
    {"latitudes": [np.nan, 37.8]}, {"longitudes": [-122.4, np.inf]},
    {"feature_names": ["pm", "pm"]},
    {"timestamps": pd.DatetimeIndex([pd.NaT], tz="UTC"), "values": np.zeros((2, 1, 2))},
])
def test_ambiguous_metadata_is_rejected(override):
    """Reject ambiguous sensor or feature identities."""
    with pytest.raises(SchemaError):
        sample(**override)
