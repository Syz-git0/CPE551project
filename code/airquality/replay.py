"""Replay hourly observations through a bounded queue."""

from collections import deque
from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .dataset import SchemaError
from .forecast_schema import validate_times
from .model_data import ForecastData, HORIZONS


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


def replay_forecasts(data: ForecastData, model, *, start, end,
                     sensor_id: str = "147831", model_name: str = "tree",
                     context_hours: int = 256) -> Iterator[dict]:
    """Yield forecasts from trailing context within [start, end); exclude future labels."""
    boundaries = validate_times([start, end], "replay boundaries")
    start, end = boundaries
    if start >= end:
        raise ValueError("Replay requires start < end")
    if isinstance(context_hours, bool) or not isinstance(context_hours, int) or context_hours < 1:
        raise ValueError("context_hours must be a positive integer")
    sensor = data.sensor_position(sensor_id)
    selected = (data.times >= start - pd.Timedelta(hours=context_hours - 1)) & (data.times < end)
    values = np.concatenate([data.pm25[:, :, None], data.environment], axis=-1)
    observations = pd.DataFrame(values[selected].reshape(int(selected.sum()), len(data.sensor_ids) * 4),
                                index=data.times[selected])
    previous = None
    for step in rolling_replay(observations, window_hours=context_hours):
        if step.timestamp < start:
            continue
        window = step.observations
        if previous is not None and step.timestamp <= previous:
            raise RuntimeError("Forecast origins must advance chronologically")
        previous = step.timestamp
        history = window.to_numpy().reshape(len(window), len(data.sensor_ids), 4)
        baseline = history[-1, sensor, 0]
        prediction = np.full(len(HORIZONS), np.nan)
        reason = "insufficient_history"
        if len(window) == context_hours:
            past = ForecastData(window.index, data.sensor_ids.copy(), history[:, :, 0].copy(),
                                history[:, :, 1:].copy(), data.coordinates.copy())
            prediction = model.predict(past, np.array([len(window) - 1]), sensor_id=sensor_id)[0]
            reason = ""
        for column, horizon in enumerate(HORIZONS):
            available = bool(np.isfinite(prediction[column]))
            yield {"sensor_id": sensor_id, "forecast_origin": step.timestamp,
                   "target_time": step.timestamp + pd.Timedelta(hours=horizon),
                   "horizon_hours": horizon, "model_name": model_name,
                   "model_prediction": prediction[column], "baseline_prediction": baseline,
                   "window_start": window.index[0], "window_end": window.index[-1],
                   "queued_hours": len(window), "expired_count": len(step.expired_timestamps),
                   "prediction_status": "available" if available else "unavailable",
                   "status_reason": reason or ("" if available else "nonfinite_prediction"),
                   "units": "ug/m3", "target_feature": "pm2.5_atm",
                   "timestamp_status": "provisional", "correction_status": "uncorrected",
                   "simulation": True}
