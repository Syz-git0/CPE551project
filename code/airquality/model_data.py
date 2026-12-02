"""Shared model data, splits and scoring."""

from dataclasses import dataclass
from functools import wraps
import logging
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from .dataset import AirQualityDataset, SchemaError
from .evaluation import mean_absolute_error, root_mean_squared_error

PROJECT_ROOT = Path(__file__).resolve().parents[2]

HORIZONS = (1, 6)
SPLITS = {
    "train": ("2022-01-01", "2022-09-01"),
    "validation": ("2022-09-01", "2022-11-01"),
    "test": ("2022-11-01", "2023-01-01"),
}
TIMINGS = []


def timed(function):
    """Log elapsed time, preserving results and errors."""
    @wraps(function)
    def wrapper(*args, **kwargs):
        """Record elapsed time and call status, including failed model calls."""
        start = perf_counter()
        status = "failed"
        try:
            result = function(*args, **kwargs)
            status = "success"
            return result
        finally:
            record = {"function": function.__name__, "status": status,
                      "seconds": perf_counter() - start}
            TIMINGS.append(record)
            logging.info("%s", record)
    return wrapper


@dataclass
class ForecastData:
    """Arrays ordered by time, sensor, then channel."""
    times: pd.DatetimeIndex
    sensor_ids: list[str]
    pm25: np.ndarray
    environment: np.ndarray
    coordinates: np.ndarray

    def __post_init__(self):
        """Check the time axis, sensor identifiers and array dimensions."""
        if len(self.times) == 0 or len(self.sensor_ids) == 0:
            raise ValueError("Forecast data must contain times and sensors")
        if str(self.times.tz) != "UTC" or self.times.hasnans:
            raise ValueError("Forecast timestamps must be valid UTC hours")
        if not self.times.equals(self.times.floor("h")):
            raise ValueError("Forecast timestamps must be on hourly boundaries")
        if not self.times.equals(pd.date_range(self.times[0], periods=len(self.times), freq="h")):
            raise ValueError("Use a complete hourly grid, retaining missing values as NaN")
        if len(set(self.sensor_ids)) != len(self.sensor_ids):
            raise ValueError("Sensor IDs must be unique")
        shape = (len(self.times), len(self.sensor_ids))
        if self.pm25.shape != shape or self.environment.shape != (*shape, 3):
            raise ValueError("Observation arrays do not match the time/sensor axes")
        if self.coordinates.shape != (shape[1], 2) or not np.isfinite(self.coordinates).all():
            raise ValueError("Each sensor needs finite latitude and longitude")

    def sensor_position(self, sensor_id: str) -> int:
        """Find one sensor on the shared array axis, rejecting unknown IDs."""
        return self.sensor_ids.index(str(sensor_id))


def load_data(folder: Path | None = None, *, dataset: AirQualityDataset | None = None) -> ForecastData:
    """Load packaged observations and apply validity checks."""
    if dataset is None:
        dataset = AirQualityDataset.from_purpleair(folder or PROJECT_ROOT / "data/PurpleAirSF-1H")
    expected_units = {"pm2.5_atm": "ug/m3", "humidity": "percent", "temperature": "degF", "pressure": "millibar"}
    for name, unit in expected_units.items():
        if dataset.units.get(name) != unit:
            raise SchemaError(f"{name} requires {unit}")
    if not len(dataset.timestamps) or not dataset.timestamps.equals(dataset.timestamps.floor("h")):
        raise SchemaError("Model data requires nonempty hourly observations")
    pm25 = dataset.values[:, :, dataset.feature_index("pm2.5_atm")].T.copy()
    pm25[~np.isfinite(pm25) | (pm25 < 0)] = np.nan
    environment = []
    for name in ("humidity", "temperature", "pressure"):
        values = dataset.values[:, :, dataset.feature_index(name)].T.copy()
        valid = np.isfinite(values)
        if name == "humidity":
            valid &= (values >= 0) & (values <= 100)
        elif name == "temperature":
            valid &= values >= -459.67
        else:
            valid &= values > 0
        environment.append(np.where(valid, values, np.nan))
    times = pd.date_range(dataset.timestamps[0], dataset.timestamps[-1], freq="h")
    def align(values):
        """Reindex readings to the hourly grid, leaving missing hours empty."""
        return pd.DataFrame(values, index=dataset.timestamps).reindex(times).to_numpy()
    return ForecastData(
        times, dataset.sensor_ids, align(pm25),
        np.stack([align(values) for values in environment], axis=-1),
        np.column_stack([dataset.latitudes, dataset.longitudes]),
    )


def positions(data: ForecastData, split: str, *, horizon: int = 6,
              context: int = 25, limit: int | None = None, stride: int = 1) -> np.ndarray:
    """Select in-split origins with enough history."""
    if split not in SPLITS or horizon < 1 or context < 1 or stride < 1:
        raise ValueError("Invalid split, horizon, context or stride")
    if limit is not None and limit < 1:
        raise ValueError("Origin limit must be positive")
    start, end = [pd.Timestamp(value, tz="UTC") for value in SPLITS[split]]
    index = np.arange(len(data.times))
    eligible = ((data.times >= start) & (data.times + pd.Timedelta(hours=horizon) < end)
                & (index >= context - 1) & (index + horizon < len(index)))
    selected = index[eligible][::stride]
    if limit is not None and len(selected) > limit:
        selected = selected[np.linspace(0, len(selected) - 1, limit, dtype=int)]
    if len(selected) == 0:
        raise ValueError(f"No eligible {split} origins")
    return selected


def nearest_neighbors(data: ForecastData, count: int = 5) -> np.ndarray:
    """Find nearby sensors; break ties by order."""
    if count < 1 or len(data.sensor_ids) < 2:
        raise ValueError("Neighbor features require at least two sensors")
    radians = np.radians(data.coordinates)
    latitude, longitude = radians[:, 0], radians[:, 1]
    distance = (np.sin((latitude[:, None] - latitude) / 2) ** 2
                + np.cos(latitude[:, None]) * np.cos(latitude)
                * np.sin((longitude[:, None] - longitude) / 2) ** 2)
    np.fill_diagonal(distance, np.inf)
    return np.argsort(distance, axis=1, kind="stable")[:, :min(count, len(latitude) - 1)]


def validate_prediction_origins(data: ForecastData, origins, *, context: int = 1) -> np.ndarray:
    """Require unique, in-range integer origins."""
    origins = np.asarray(origins)
    if (origins.ndim != 1 or origins.dtype.kind not in "iu" or not len(origins)
            or (origins < context - 1).any() or (origins >= len(data.times)).any()
            or len(np.unique(origins)) != len(origins)):
        raise ValueError("Prediction origins require unique in-range integers and sufficient history")
    return origins


def lagged(values: np.ndarray, hours: int) -> np.ndarray:
    """Shift hourly values without wrapping."""
    result = np.full_like(values, np.nan)
    if hours == 0:
        result[:] = values
    elif hours < len(values):
        result[hours:] = values[:-hours]
    return result


def tree_features(data: ForecastData, *, use_neighbors: bool = True,
                  neighbor_count: int = 5) -> tuple[np.ndarray, list[str]]:
    """Build causal features shaped (hours, sensors, features)."""
    values = [data.pm25]
    names = ["pm25_current"]
    for hours in (1, 3, 6, 24):
        values.append(lagged(data.pm25, hours))
        names.append(f"pm25_lag_{hours}h")
    frame = pd.DataFrame(data.pm25)
    for window in (6, 24):
        rolling = frame.rolling(window, min_periods=window)
        values.extend([rolling.mean().to_numpy(), rolling.std(ddof=0).to_numpy()])
        names.extend([f"pm25_mean_{window}h", f"pm25_std_{window}h"])
    for channel, name in enumerate(("humidity", "temperature", "pressure")):
        values.append(data.environment[:, :, channel])
        names.append(name)
    for channel, name in enumerate(("latitude", "longitude")):
        values.append(np.broadcast_to(data.coordinates[:, channel], data.pm25.shape))
        names.append(name)
    if use_neighbors:
        neighbors = nearest_neighbors(data, neighbor_count)
        for hours in (0, 1, 6):
            nearby = lagged(data.pm25, hours)[:, neighbors]
            for rank in range(neighbors.shape[1]):
                values.append(nearby[:, :, rank])
                names.append(f"neighbor_{rank + 1}_lag_{hours}h")
        nearby = data.pm25[:, neighbors]
        valid_count = np.isfinite(nearby).sum(axis=-1)
        neighbor_mean = np.divide(
            np.nansum(nearby, axis=-1), valid_count,
            out=np.full(data.pm25.shape, np.nan), where=valid_count > 0,
        )
        values.extend([neighbor_mean, valid_count, data.pm25 - neighbor_mean])
        names.extend(["neighbor_mean", "neighbor_valid_count", "local_minus_neighbor"])
    return np.stack(values, axis=-1).astype(np.float32), names


def prediction_records(data: ForecastData, origins: np.ndarray, predictions: np.ndarray,
                       model_name: str, *, split: str, sensor_id: str = "147831") -> pd.DataFrame:
    """Record each origin/horizon, including unavailable predictions."""
    if predictions.shape != (len(origins), len(HORIZONS)):
        raise ValueError("Predictions must have shape (origins, 2), for horizons 1 and 6")
    sensor = data.sensor_position(sensor_id)
    parts = []
    for column, horizon in enumerate(HORIZONS):
        observed = data.pm25[origins + horizon, sensor]
        baseline = data.pm25[origins, sensor]
        forecast = predictions[:, column]
        valid = np.isfinite(observed) & np.isfinite(baseline) & np.isfinite(forecast)
        reason = np.where(~np.isfinite(observed), "missing_observed",
                          np.where(~np.isfinite(baseline), "missing_origin",
                                   np.where(~np.isfinite(forecast), "missing_prediction", "")))
        parts.append(pd.DataFrame({
            "sensor_id": sensor_id, "forecast_origin": data.times[origins],
            "target_time": data.times[origins + horizon], "horizon_hours": horizon,
            "target_feature": "pm2.5_atm", "units": "ug/m3", "observed": observed,
            "baseline_prediction": baseline, "model_prediction": forecast,
            "model_name": model_name, "baseline_name": "persistence", "split": split,
            "timestamp_status": "provisional", "correction_status": "uncorrected",
            "evaluation_status": np.where(valid, "eligible", "unavailable"),
            "status_reason": reason,
        }))
    return pd.concat(parts, ignore_index=True)


def summarize(records: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Score models and persistence on common cases."""
    keys = ["sensor_id", "forecast_origin", "target_time", "horizon_hours", "split"]
    for name in ("sensor_id", "split", "target_feature", "units", "correction_status"):
        if records[name].nunique(dropna=False) != 1:
            raise ValueError(f"Summarize one {name} at a time")
    if not np.isfinite(threshold):
        raise ValueError("A finite training event threshold is required")
    if records.units.iloc[0] != "ug/m3":
        raise ValueError("Forecast comparison requires ug/m3")
    if records.duplicated([*keys, "model_name"]).any():
        raise ValueError("Duplicate model prediction keys")
    wide = records.pivot(index=keys, columns="model_name", values="model_prediction")
    metadata = records.drop_duplicates(keys).set_index(keys)
    for _, group in records.groupby(keys):
        if (group["observed"].nunique(dropna=False) != 1
                or group["baseline_prediction"].nunique(dropna=False) != 1):
            raise ValueError("Models must share observations and baseline values")
    rows = []
    for horizon in HORIZONS:
        selected = wide.index.get_level_values("horizon_hours") == horizon
        predictions = wide.loc[selected]
        observed = metadata.loc[predictions.index, "observed"].to_numpy()
        baseline = metadata.loc[predictions.index, "baseline_prediction"].to_numpy()
        common = (np.isfinite(observed) & (observed >= 0) & np.isfinite(baseline) & (baseline >= 0)
                  & np.isfinite(predictions.to_numpy()).all(axis=1))
        methods = [("persistence", baseline)] + [
            (name, predictions[name].to_numpy()) for name in predictions.columns
        ]
        for name, forecast in methods:
            actual, predicted = observed[common], forecast[common]
            high_actual, high_predicted = actual > threshold, predicted > threshold
            true_positive = int((high_actual & high_predicted).sum())
            false_positive = int((~high_actual & high_predicted).sum())
            false_negative = int((high_actual & ~high_predicted).sum())
            rows.append({
                "model_name": name, "horizon_hours": horizon,
                "candidate_count": len(observed), "paired_count": int(common.sum()),
                "excluded_count": int((~common).sum()),
                "valid_observed_count": int(np.isfinite(observed).sum()),
                "prediction_available_count": int(np.isfinite(forecast).sum()),
                "mae": mean_absolute_error(actual, predicted) if len(actual) else np.nan,
                "rmse": root_mean_squared_error(actual, predicted) if len(actual) else np.nan,
                "event_threshold": threshold, "true_positive": true_positive,
                "false_positive": false_positive, "false_negative": false_negative,
                "true_negative": int((~high_actual & ~high_predicted).sum()),
                "precision": true_positive / (true_positive + false_positive)
                if true_positive + false_positive else np.nan,
                "recall": true_positive / (true_positive + false_negative)
                if true_positive + false_negative else np.nan,
            })
    return pd.DataFrame(rows)


def next_day_inputs(data: ForecastData) -> tuple[np.ndarray, pd.DataFrame]:
    """Build causal daily features and complete 24-hour labels."""
    hourly, names = tree_features(data)
    # 07:00 UTC equals 23:00 on the preceding fixed UTC-08 day.
    origins = np.flatnonzero(data.times.hour == 7)
    rows = []
    for origin in origins:
        current = data.times[origin]
        future = data.pm25[origin + 1:origin + 25]
        count = np.isfinite(future).sum(axis=0)
        complete = (count == 24) & (len(future) == 24)
        sums = np.nansum(future, axis=0)
        means = np.where(complete, sums / 24, np.nan)
        baseline = hourly[origin, :, names.index("pm25_mean_24h")].astype(float)
        # Keep baseline precision identical to the observed hourly source.
        previous = data.pm25[max(0, origin - 23):origin + 1]
        previous_count = np.isfinite(previous).sum(axis=0)
        baseline = np.where((previous_count == 24) & (len(previous) == 24),
                            np.nansum(previous, axis=0) / 24, np.nan)
        for sensor, sensor_id in enumerate(data.sensor_ids):
            rows.append({"sensor_id": sensor_id, "forecast_origin": current,
                         "target_window_start_utc": current + pd.Timedelta(hours=1),
                         "target_window_end_utc": current + pd.Timedelta(hours=25),
                         "observed": means[sensor], "valid_hours": int(count[sensor]),
                         "expected_hours": 24, "baseline_prediction": baseline[sensor],
                         "baseline_valid_hours": int(previous_count[sensor]),
                         "day_timezone": "Etc/GMT+8", "units": "ug/m3",
                         "target_feature": "pm2.5_atm", "target_type": "next_day_mean",
                         "timestamp_status": "provisional", "correction_status": "uncorrected"})
    frame = pd.DataFrame(rows)
    frame.attrs["feature_names"] = names
    return hourly[origins], frame
