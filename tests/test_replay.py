"""Test replay."""

import numpy as np
import pandas as pd
import pytest

from airquality import SchemaError, chronological_replay, rolling_replay


def observations():
    """Include a missing raw value and flags to exercise unmodified replay."""
    return pd.DataFrame(
        {"purpleair_raw": [1., 2., np.nan, 4., 5.], "paired_valid": [True, True, False, True, True]},
        index=pd.date_range("2022-01-01", periods=5, freq="h", tz="UTC", name="utc"),
    )


def test_generator_is_lazy_and_preserves_raw_values():
    """Read observations lazily and retain the original measurement values."""
    frame = observations()
    stream = chronological_replay(frame)
    assert iter(stream) is stream
    time, values = next(stream)
    assert time == frame.index[0]
    values["purpleair_raw"] = 999
    assert frame.iloc[0]["purpleair_raw"] == 1
    remaining = list(stream)
    assert np.isnan(remaining[1][1]["purpleair_raw"])
    assert remaining[-1][0] == frame.index[-1]


def test_queue_removes_oldest_and_never_includes_future_observations():
    """Expire older observations and keep future hours out of each queue."""
    frame = observations()
    steps = list(rolling_replay(frame, window_hours=3))
    assert [len(step.observations) for step in steps] == [1, 2, 3, 3, 3]
    assert steps[3].expired_timestamps == (frame.index[0],)
    for position, step in enumerate(steps):
        pd.testing.assert_frame_equal(
            step.observations, frame.iloc[max(0, position - 2):position + 1], check_freq=False,
        )
        assert step.observations.index.max() == step.timestamp
    steps[-1].observations.iloc[0, 0] = 999
    assert np.isnan(steps[-2].observations.iloc[1, 0])
    assert np.isnan(frame.iloc[2, 0])


def test_gaps_expire_by_elapsed_time_and_single_hour_window():
    """Expire by elapsed time across gaps and check a one-hour window."""
    frame = observations().iloc[[0, 1, 4]]
    steps = list(rolling_replay(frame, window_hours=3))
    assert steps[-1].expired_timestamps == tuple(frame.index[:2])
    assert list(steps[-1].observations.index) == [frame.index[-1]]
    assert all(len(step.observations) == 1 for step in rolling_replay(frame, window_hours=1))
    assert list(rolling_replay(frame.iloc[:0])) == []


@pytest.mark.parametrize("kind", ["reverse", "duplicate", "naive", "off_hour", "missing", "columns"])
def test_replay_rejects_ambiguous_timestamps_and_columns(kind):
    """Reject ambiguous replay indices and duplicate column names."""
    frame = observations()
    if kind == "reverse":
        frame = frame.iloc[::-1]
    elif kind == "duplicate":
        frame = pd.concat([frame, frame.iloc[-1:]])
    elif kind == "naive":
        frame.index = frame.index.tz_localize(None)
    elif kind == "off_hour":
        frame.index += pd.Timedelta(minutes=30)
    elif kind == "missing":
        frame.index = pd.DatetimeIndex([pd.NaT] * len(frame), tz="UTC")
    else:
        frame.columns = ["raw", "raw"]
    with pytest.raises(SchemaError):
        list(chronological_replay(frame))


@pytest.mark.parametrize("size, error", [(0, ValueError), (-1, ValueError), (True, TypeError), (2.5, TypeError)])
def test_invalid_window_size(size, error):
    """Require a positive integer rolling window."""
    with pytest.raises(error):
        list(rolling_replay(observations(), window_hours=size))


def test_invalid_replay_input():
    """Reject inputs that cannot represent chronological observations."""
    with pytest.raises(TypeError):
        list(chronological_replay([]))
