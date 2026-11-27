"""Portable demonstration adapter for the agreed numeric feature tables.

Group 21, Shengyong Zhang. This adapter can be replaced by Christina's feature
producer while keeping the public forecasting interface unchanged. Source
observations are preserved; usable model features apply basic validity masks.
"""

import numpy as np
import pandas as pd

from .dataset import AirQualityDataset, SchemaError
from .forecast_schema import FEATURE_KEYS, metadata, validate_features, validate_rows

EXPERIMENT_SPLITS = {
    "train": ("2022-01-01", "2022-09-01"),
    "validation": ("2022-09-01", "2022-11-01"),
    "test": ("2022-11-01", "2023-01-01"),
}


def _utc_boundary(value):
    time = pd.Timestamp(value)
    return time.tz_localize("UTC") if time.tzinfo is None else time.tz_convert("UTC")


def prepare_forecast_inputs(dataset: AirQualityDataset, *, end=None,
                            neighbor_count: int = 5) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return features, separate hourly targets and raw persistence observations.

    Hours absent from the dataset are reintroduced as NaN before lags or rolling
    statistics. Windows require all six/24 valid readings. end is exclusive and
    lets the validation demo avoid constructing test-period labels entirely.
    """
    times = dataset.timestamps
    if len(times) == 0 or not times.equals(times.floor("h")):
        raise SchemaError("Forecast input preparation requires nonempty UTC hourly observations")
    selected = times < _utc_boundary(end) if end is not None else np.ones(len(times), dtype=bool)
    selected_times = times[selected]
    if len(selected_times) == 0:
        raise ValueError("No observations before the requested end")
    times = pd.date_range(selected_times.min(), selected_times.max(), freq="h", name="forecast_origin")
    sensors = dataset.sensor_ids
    raw = pd.DataFrame(dataset.values[:, selected, dataset.feature_index("pm2.5_atm")].T,
                       index=selected_times, columns=sensors).reindex(times)
    pm25 = raw.where(np.isfinite(raw) & raw.ge(0))
    arrays, names = [pm25.to_numpy()], ["pm25_current"]
    for hours in (1, 3, 6, 24):
        arrays.append(pm25.shift(hours).to_numpy())
        names.append(f"pm25_lag_{hours}h")
    for window in (6, 24):
        rolling = pm25.rolling(window, min_periods=window)
        arrays.extend([rolling.mean().to_numpy(), rolling.std(ddof=0).to_numpy()])
        names.extend([f"pm25_mean_{window}h", f"pm25_std_{window}h"])
    for name in ("humidity", "temperature", "pressure"):
        if name not in dataset.feature_names:
            continue
        values = pd.DataFrame(dataset.values[:, selected, dataset.feature_index(name)].T,
                              index=selected_times, columns=sensors).reindex(times)
        valid = np.isfinite(values)
        if name == "humidity":
            valid &= values.ge(0) & values.le(100)
        elif name == "temperature":
            valid &= values.ge(-459.67)
        else:
            valid &= values.gt(0)
        arrays.append(values.where(valid).to_numpy())
        names.append(name)
    coordinates = np.column_stack([dataset.latitudes, dataset.longitudes])
    for column, name in enumerate(("latitude", "longitude")):
        arrays.append(np.broadcast_to(coordinates[:, column], pm25.shape))
        names.append(name)
    if isinstance(neighbor_count, bool) or not isinstance(neighbor_count, int) or neighbor_count < 0:
        raise ValueError("neighbor_count must be a nonnegative integer")
    if neighbor_count and len(sensors) > 1:
        latitude, longitude = np.radians(coordinates).T
        distance = (np.sin((latitude[:, None] - latitude) / 2) ** 2
                    + np.cos(latitude[:, None]) * np.cos(latitude)
                    * np.sin((longitude[:, None] - longitude) / 2) ** 2)
        np.fill_diagonal(distance, np.inf)
        neighbors = np.argsort(distance, axis=1, kind="stable")[:, :min(neighbor_count, len(sensors) - 1)]
        for hours in (0, 1, 6):
            nearby = pm25.shift(hours).to_numpy()[:, neighbors]
            for rank in range(neighbors.shape[1]):
                arrays.append(nearby[:, :, rank])
                names.append(f"neighbor_{rank + 1}_lag_{hours}h")
        nearby = pm25.to_numpy()[:, neighbors]
        count = np.isfinite(nearby).sum(axis=-1)
        average = np.divide(np.nansum(nearby, axis=-1), count,
                            out=np.full(pm25.shape, np.nan), where=count > 0)
        arrays.extend([average, count, pm25.to_numpy() - average])
        names.extend(["neighbor_mean", "neighbor_valid_count", "local_minus_neighbor"])
    index = pd.MultiIndex.from_product([times, sensors], names=["forecast_origin", "sensor_id"]).reorder_levels(FEATURE_KEYS)
    features = pd.DataFrame(np.stack(arrays, axis=-1).reshape(len(index), -1).astype(np.float32),
                            index=index, columns=names)
    features.attrs.update(units="ug/m3", target_feature="pm2.5_atm", correction_status="uncorrected",
                          timestamp_status="provisional", window_policy="complete valid hourly windows")
    observations = pd.DataFrame({"concentration": raw.to_numpy().reshape(-1)},
                                index=index.set_names(["sensor_id", "utc"]))
    observations.attrs.update(metadata(features))
    targets = []
    for horizon in (1, 6):
        frame = index.to_frame(index=False)
        frame["target_time"] = frame.forecast_origin + pd.Timedelta(hours=horizon)
        frame["horizon_hours"] = horizon
        frame["observed"] = pm25.shift(-horizon).to_numpy().reshape(-1)
        targets.append(frame)
    targets = pd.concat(targets, ignore_index=True)
    targets.attrs.update(metadata(features))
    return features, targets, observations


def chronological_split(features: pd.DataFrame, targets: pd.DataFrame, *,
                         start, end) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Select origins and targets inside [start, end), purging crossing labels."""
    validate_features(features)
    validate_rows(targets, value_column="observed")
    start, end = _utc_boundary(start), _utc_boundary(end)
    if pd.isna(start) or pd.isna(end) or start >= end:
        raise ValueError("Split boundaries require start < end")
    times = features.index.get_level_values("forecast_origin")
    selected_features = features.loc[(times >= start) & (times < end)].copy()
    eligible_origin = targets.forecast_origin.ge(start) & targets.forecast_origin.lt(end)
    eligible = eligible_origin & targets.target_time.ge(start) & targets.target_time.lt(end)
    selected_targets = targets.loc[eligible].copy()
    selected_targets.attrs["boundary_excluded_count"] = int((eligible_origin & ~eligible).sum())
    return selected_features, selected_targets
