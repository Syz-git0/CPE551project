"""Validate forecast tables and metadata."""

from numbers import Integral

import numpy as np
import pandas as pd

from .dataset import SchemaError

FORECAST_KEYS = ["sensor_id", "forecast_origin", "target_time", "horizon_hours"]
FEATURE_KEYS = ["sensor_id", "forecast_origin"]


def validate_horizons(horizons) -> tuple[int, ...]:
    """Require one-hour or six-hour horizons."""
    try:
        values = tuple(horizons)
    except TypeError as error:
        raise TypeError("horizons must be an iterable of integers") from error
    if (not values or any(isinstance(value, bool) or not isinstance(value, Integral)
                          or value not in (1, 6) for value in values)
            or len(set(values)) != len(values)):
        raise ValueError("horizons must contain unique values from (1, 6)")
    return tuple(int(value) for value in values)


def validate_times(values, name: str) -> pd.DatetimeIndex:
    """Require UTC timestamps aligned to whole hours."""
    times = pd.DatetimeIndex(values)
    if str(times.tz) != "UTC" or times.hasnans or not times.equals(times.floor("h")):
        raise SchemaError(f"{name} must contain valid timezone-aware UTC hours")
    return times


def validate_index(index, *, time_name: str = "forecast_origin") -> pd.MultiIndex:
    """Check the sensor and timestamp keys for valid, unique pairs."""
    if not isinstance(index, pd.MultiIndex) or list(index.names) != ["sensor_id", time_name]:
        raise SchemaError(f"Expected a MultiIndex named sensor_id and {time_name}")
    if index.has_duplicates:
        raise SchemaError("Duplicate sensor/time keys")
    if any(not isinstance(value, str) or not value for value in index.get_level_values("sensor_id").unique()):
        raise SchemaError("sensor_id values must be nonempty strings")
    validate_times(index.get_level_values(time_name), time_name)
    return index


def validate_features(features: pd.DataFrame) -> pd.DataFrame:
    """Validate feature columns and the sensor and forecast-origin index."""
    if not isinstance(features, pd.DataFrame):
        raise TypeError("features must be a pandas DataFrame")
    validate_index(features.index)
    if not features.columns.is_unique or len(features.columns) == 0:
        raise SchemaError("Feature columns must be nonempty and unique")
    forbidden = {"observed", "target_time", "model_prediction", "baseline_prediction", "split"}
    if forbidden.intersection(features.columns):
        raise SchemaError("Targets, predictions and split labels must remain separate from features")
    for name in features.columns:
        if not isinstance(name, str) or features[name].dtype.kind not in "biuf":
            raise SchemaError("Feature names must be strings and feature values must be real numeric data")
    if np.isinf(features.to_numpy(dtype=float, na_value=np.nan)).any():
        raise SchemaError("Features may contain NaN but not infinity")
    if features.attrs.get("units", "ug/m3") != "ug/m3":
        raise SchemaError("Forecast features must describe a ug/m3 concentration target")
    return features


def validate_rows(frame: pd.DataFrame, *, value_column: str) -> pd.DataFrame:
    """Check keys and target-time offsets."""
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("Forecast tables must be pandas DataFrames")
    required = [*FORECAST_KEYS, value_column]
    if not frame.columns.is_unique or not set(required).issubset(frame.columns):
        raise SchemaError(f"Forecast table requires unique columns including {required}")
    if frame.duplicated(FORECAST_KEYS).any():
        raise SchemaError("Duplicate forecast keys")
    if any(not isinstance(value, str) or not value for value in frame.sensor_id.unique()):
        raise SchemaError("sensor_id values must be nonempty strings")
    origins = validate_times(frame.forecast_origin, "forecast_origin")
    targets = validate_times(frame.target_time, "target_time")
    horizon = frame.horizon_hours
    if horizon.dtype.kind not in "iu" or not horizon.isin([1, 6]).all():
        raise SchemaError("horizon_hours must contain integers 1 or 6")
    if not targets.equals(origins + pd.to_timedelta(horizon.to_numpy(), unit="h")):
        raise SchemaError("target_time must equal forecast_origin plus horizon_hours")
    if frame[value_column].dtype.kind not in "iuf":
        raise SchemaError(f"{value_column} must contain real numeric values")
    return frame


def metadata(frame: pd.DataFrame) -> dict:
    """Return measurement metadata."""
    return {"units": "ug/m3", "target_feature": frame.attrs.get("target_feature", "pm2.5_atm"),
            "correction_status": frame.attrs.get("correction_status", "uncorrected"),
            "timestamp_status": frame.attrs.get("timestamp_status", "provisional")}
