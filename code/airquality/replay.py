"""Replay aligned historical observations using a bounded hourly deque.

Group 21, Shengyong Zhang. Inputs are UTC hourly preprocessing tables.
Outputs retain raw values and validity flags; no forecast model is required.
Dependencies: collections, dataclasses, pandas.
"""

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
    """Yield one observation at a time, rejecting ambiguous time order.

    Validation runs when iteration starts. Missing values and gaps are preserved;
    callers must not treat the row count as proof of continuous coverage.
    """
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
    """Yield trailing windows covering (current - window_hours, current].

    Expire old observations before appending the current one. At most window_hours
    hourly records are retained; gaps shorten the queue rather than extending its
    time coverage. Every returned DataFrame is separate from the queue and input.
    """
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
