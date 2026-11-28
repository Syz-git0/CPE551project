"""Replay hourly observations through a bounded queue."""

from collections import deque
from collections.abc import Iterator
from dataclasses import dataclass

import pandas as pd

from .dataset import SchemaError


@dataclass
class ReplayWindow:
    """An independent window table and the timestamps removed at this step."""

    timestamp: pd.Timestamp
    observations: pd.DataFrame
    expired_timestamps: tuple[pd.Timestamp, ...]


def chronological_replay(hourly: pd.DataFrame) -> Iterator[tuple[pd.Timestamp, dict]]:
    """Yield ordered observations, preserving missing values and gaps."""
    if not isinstance(hourly, pd.DataFrame):
        raise TypeError("hourly must be a pandas DataFrame")
    times = hourly.index
    if not isinstance(times, pd.DatetimeIndex) or str(times.tz) != "UTC":
        raise SchemaError("Replay requires a UTC DatetimeIndex")
    if times.hasnans or times.has_duplicates or not times.is_monotonic_increasing:
        raise SchemaError("Replay requires unique timestamps in chronological order")
    if not times.equals(times.floor("h")):
        raise SchemaError("Replay requires observations on hourly boundaries")
    if not hourly.columns.is_unique:
        raise SchemaError("Replay requires unique column names")
    for timestamp, values in zip(times, hourly.itertuples(index=False, name=None)):
        yield timestamp, dict(zip(hourly.columns, values))


def rolling_replay(hourly: pd.DataFrame, *, window_hours: int = 6) -> Iterator[ReplayWindow]:
    """Yield independent windows in (current - window_hours, current]; expire by time."""
    if isinstance(window_hours, bool) or not isinstance(window_hours, int):
        raise TypeError("window_hours must be an integer")
    if window_hours < 1:
        raise ValueError("window_hours must be positive")
    queue = deque(maxlen=window_hours)
    for timestamp, observation in chronological_replay(hourly):
        cutoff = timestamp - pd.Timedelta(hours=window_hours)
        expired = []
        while queue and queue[0][0] <= cutoff:
            expired.append(queue.popleft()[0])
        queue.append((timestamp, observation))
        times = pd.DatetimeIndex([time for time, _ in queue], name=hourly.index.name)
        window = pd.DataFrame([values for _, values in queue], index=times, columns=hourly.columns)
        window.attrs.update(hourly.attrs)
        window.attrs["window_hours"] = window_hours
        yield ReplayWindow(timestamp, window, tuple(expired))
