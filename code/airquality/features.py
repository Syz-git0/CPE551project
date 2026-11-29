"""Causal target-lag and distance-weighted neighbor features.

Author: Christina Bennett
Group: 21, CPE551

Features use observations available at or before each forecast origin.
Future observations appear only in the separate target-label table.

Neighbor defaults are configurable project settings, not optimized values.
Missing concentrations remain missing; they are never replaced with zero.
"""

import argparse
import json
from numbers import Integral
from pathlib import Path

import numpy as np
import pandas as pd

from .dataset import AirQualityDataset
from .particulates import PurpleAirPM25


def _validate_hours(values, name, allow_zero):
    """Validate distinct integer lag or horizon values."""
    values = tuple(values)
    if not values:
        raise ValueError(f"{name} must not be empty.")

    minimum = 0 if allow_zero else 1
    for value in values:
        if isinstance(value, bool) or not isinstance(value, Integral):
            raise TypeError(f"{name} must contain integers.")
        if value < minimum:
            raise ValueError(f"{name} values must be at least {minimum}.")

    if len(set(values)) != len(values):
        raise ValueError(f"{name} must not contain duplicates.")

    return tuple(int(value) for value in values)


def build_feature_tables(
    dataset,
    sensor_id,
    *,
    feature="pm2.5_atm",
    forecast_origins=None,
    lag_hours=(0, 1, 2, 3, 6, 12, 24),
    horizons=(1, 6),
    max_distance_km=5.0,
    max_neighbors=5,
    min_neighbors=1,
):
    """Return numeric features and separately identified future targets.

    Neighbors:
        Exclude the target sensor and invalid coordinates. Select the nearest
        eligible sensors within max_distance_km. Selection uses coordinates,
        not future concentrations or prediction performance.

    Weighting:
        Use inverse distance, with a 0.001 km denominator floor to handle
        colocated sensors. Renormalize over available valid neighbors at
        each requested time. Require at least min_neighbors observations.

    Missingness:
        Preserve unavailable lags and insufficient-neighbor aggregates as NaN.
        Completeness indicators identify usable histories without dropping rows.

    Returns:
        features: Numeric DataFrame indexed by sensor_id and forecast_origin.
        targets: Separate sensor/origin/horizon rows with observed target values.
    """
    if not isinstance(dataset, AirQualityDataset):
        raise TypeError("dataset must be an AirQualityDataset instance.")

    lag_hours = _validate_hours(lag_hours, "lag_hours", True)
    horizons = _validate_hours(horizons, "horizons", False)

    for name, value in (
        ("max_neighbors", max_neighbors),
        ("min_neighbors", min_neighbors),
    ):
        if isinstance(value, bool) or not isinstance(value, Integral):
            raise TypeError(f"{name} must be an integer.")
        if value < 1:
            raise ValueError(f"{name} must be positive.")

    if min_neighbors > max_neighbors:
        raise ValueError("min_neighbors cannot exceed max_neighbors.")

    if (
        isinstance(max_distance_km, bool)
        or not isinstance(max_distance_km, (int, float))
        or not np.isfinite(max_distance_km)
        or max_distance_km <= 0
    ):
        raise ValueError("max_distance_km must be finite and positive.")

    target_position = dataset.sensor_index(sensor_id)
    feature_position = dataset.feature_index(feature)

    measurement = PurpleAirPM25(feature, dataset.units[feature])
    measurement.require_pm25_mass()
    if measurement.units != "ug/m3":
        raise ValueError("The selected PurpleAir feature must use ug/m3.")

    times = pd.DatetimeIndex(dataset.timestamps)
    if (
        str(times.tz) != "UTC"
        or times.isna().any()
        or times.has_duplicates
        or not times.is_monotonic_increasing
        or not times.equals(times.floor("h"))
    ):
        raise ValueError("Dataset times must be unique ordered UTC hours.")

    origins = (
        times.copy()
        if forecast_origins is None
        else pd.DatetimeIndex(forecast_origins)
    )
    if (
        len(origins) == 0
        or str(origins.tz) != "UTC"
        or origins.isna().any()
        or origins.has_duplicates
        or not origins.is_monotonic_increasing
        or not origins.equals(origins.floor("h"))
    ):
        raise ValueError("Forecast origins must be unique ordered UTC hours.")

    latitudes = np.asarray(dataset.latitudes, dtype=float)
    longitudes = np.asarray(dataset.longitudes, dtype=float)
    coordinates_valid = (
        np.isfinite(latitudes)
        & np.isfinite(longitudes)
        & (np.abs(latitudes) <= 90)
        & (np.abs(longitudes) <= 180)
    )
    if not coordinates_valid[target_position]:
        raise ValueError("The target sensor requires valid coordinates.")

    # Haversine great-circle distances in kilometers.
    latitude_radians = np.radians(latitudes)
    longitude_radians = np.radians(longitudes)
    latitude_difference = (
        latitude_radians - latitude_radians[target_position]
    )
    longitude_difference = (
        longitude_radians - longitude_radians[target_position]
    )
    haversine = (
        np.sin(latitude_difference / 2) ** 2
        + np.cos(latitude_radians[target_position])
        * np.cos(latitude_radians)
        * np.sin(longitude_difference / 2) ** 2
    )
    distances = (
        2 * 6371.0088
        * np.arcsin(np.sqrt(np.clip(haversine, 0, 1)))
    )

    eligible_neighbors = coordinates_valid & (distances <= max_distance_km)
    eligible_neighbors[target_position] = False
    positions = np.flatnonzero(eligible_neighbors)
    positions = positions[
        np.argsort(distances[positions], kind="stable")
    ][:int(max_neighbors)]

    # Match the pipeline's finite, nonnegative concentration policy.
    raw = dataset.values[:, :, feature_position]
    valid_values = np.where(
        np.isfinite(raw) & (raw >= 0), raw, np.nan
    )
    target_series = pd.Series(
        valid_values[target_position], index=times
    )
    neighbor_table = pd.DataFrame(
        valid_values[positions].T,
        index=times,
        columns=[dataset.sensor_ids[position] for position in positions],
    )
    base_weights = 1.0 / np.maximum(distances[positions], 0.001)

    feature_columns = {}
    target_columns = []
    neighbor_columns = []

    for lag in lag_hours:
        # Reindex exact elapsed times. Never shift past a missing hour.
        requested_times = origins - pd.Timedelta(hours=lag)

        target_column = f"target_pm25_lag_{lag}h"
        neighbor_column = f"neighbor_pm25_lag_{lag}h"

        feature_columns[target_column] = (
            target_series.reindex(requested_times).to_numpy()
        )

        neighbor_values = neighbor_table.reindex(
            requested_times
        ).to_numpy()
        available = np.isfinite(neighbor_values)
        available_count = available.sum(axis=1)

        weights = np.where(available, base_weights, 0.0)
        denominator = weights.sum(axis=1)
        numerator = np.nansum(neighbor_values * weights, axis=1)

        neighbor_average = np.full(len(origins), np.nan)
        enough_neighbors = (
            (available_count >= min_neighbors) & (denominator > 0)
        )
        np.divide(
            numerator,
            denominator,
            out=neighbor_average,
            where=enough_neighbors,
        )

        feature_columns[neighbor_column] = neighbor_average
        feature_columns[f"neighbor_available_count_lag_{lag}h"] = (
            available_count.astype(float)
        )
        target_columns.append(target_column)
        neighbor_columns.append(neighbor_column)

    index = pd.MultiIndex.from_arrays(
        [
            [str(sensor_id)] * len(origins),
            origins,
        ],
        names=["sensor_id", "forecast_origin"],
    )
    features = pd.DataFrame(feature_columns, index=index, dtype=float)
    features["neighbor_eligible_count"] = float(len(positions))
    features["target_history_complete"] = (
        features[target_columns].notna().all(axis=1).astype(float)
    )
    features["neighbor_history_complete"] = (
        features[neighbor_columns].notna().all(axis=1).astype(float)
    )

    # Labels are constructed separately and never inserted into features.
    target_parts = []
    for horizon in horizons:
        target_times = origins + pd.Timedelta(hours=horizon)
        observed = target_series.reindex(target_times).to_numpy()

        target_parts.append(pd.DataFrame({
            "sensor_id": str(sensor_id),
            "forecast_origin": origins,
            "target_time": target_times,
            "horizon_hours": horizon,
            "observed": observed,
            "units": "ug/m3",
            "target_feature": feature,
            "timestamp_status": "provisional",
        }))

    targets = pd.concat(target_parts, ignore_index=True)
    targets = targets.sort_values(
        ["forecast_origin", "horizon_hours"],
        kind="stable",
    ).reset_index(drop=True)

    features.attrs.update({
        "source": dataset.source,
        "target_sensor_id": str(sensor_id),
        "target_feature": feature,
        "units": "ug/m3",
        "lag_hours": list(lag_hours),
        "horizons": list(horizons),
        "max_distance_km": float(max_distance_km),
        "max_neighbors": int(max_neighbors),
        "min_neighbors": int(min_neighbors),
        "weighting": "inverse distance; 0.001 km denominator floor",
        "timestamp_status": "provisional",
        "geographic_rule": "valid coordinates within configured target radius",
        "neighbors": [
            {
                "sensor_id": dataset.sensor_ids[position],
                "latitude": float(latitudes[position]),
                "longitude": float(longitudes[position]),
                "distance_km": float(distances[position]),
            }
            for position in positions
        ],
    })

    features = _add_weather_features(
        features, dataset, str(sensor_id), origins
    )
    return features, targets


def _add_weather_features(features, dataset, sensor_id, origins):
    """Add origin-time environmental readings and explicit availability.

    Preserve source units. Missing, invalid, or unsupported measurements
    remain NaN. No interpolation, future readings, or fabricated values
    are used.
    """
    result = features.copy(deep=True)
    expected_units = {
        "humidity": "percent",
        "temperature": "degF",
        "pressure": "millibar",
    }
    coverage = {}
    availability_columns = []

    for name, expected_unit in expected_units.items():
        values = np.full(len(origins), np.nan)
        source_unit = dataset.units.get(name)
        status = "not_in_dataset"

        if name in dataset.feature_names:
            status = "unsupported_units"

            if source_unit == expected_unit:
                status = "supported"
                raw = dataset.series(sensor_id, name)
                valid = pd.Series(
                    np.isfinite(raw.to_numpy(dtype=float)),
                    index=raw.index,
                )

                # Apply the basic checks used by existing preprocessing.
                if name == "humidity":
                    valid &= raw.between(0, 100)
                elif name == "temperature":
                    valid &= raw.ge(-459.67)
                else:
                    valid &= raw.gt(0)

                # Match the exact forecast origin without filling gaps.
                values = (
                    raw.where(valid)
                    .reindex(origins)
                    .to_numpy(dtype=float)
                )

        available = np.isfinite(values)
        result[name] = values

        flag = f"{name}_available"
        result[flag] = available.astype(float)
        availability_columns.append(flag)

        coverage[name] = {
            "status": status,
            "source_units": source_unit,
            "expected_units": expected_unit,
            "requested_origins": len(origins),
            "available_origins": int(available.sum()),
            "missing_or_invalid_origins": int((~available).sum()),
            "coverage_fraction": float(available.mean()),
        }

    result["weather_available_count"] = (
        result[availability_columns].sum(axis=1)
    )
    result["weather_complete"] = (
        result["weather_available_count"].eq(3).astype(float)
    )

    result.attrs["weather_coverage"] = coverage
    result.attrs["weather_time_policy"] = (
        "exact forecast origin; no interpolation or future values"
    )
    result.attrs["unsupported_weather_fields"] = [
        "wind_speed",
        "wind_direction",
        "precipitation",
    ]
    return result


def main():
    """Build and export feature/target tables from actual packaged data."""
    parser = argparse.ArgumentParser(
        description="Build causal PM2.5 lag and spatial features."
    )
    parser.add_argument("--sensor-id", required=True)
    parser.add_argument("--max-distance-km", type=float, default=5.0)
    parser.add_argument("--max-neighbors", type=int, default=5)
    parser.add_argument("--min-neighbors", type=int, default=1)
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parents[2]
    dataset = AirQualityDataset.from_purpleair(
        project_root / "data" / "PurpleAirSF-1H"
    )

    features, targets = build_feature_tables(
        dataset,
        args.sensor_id,
        max_distance_km=args.max_distance_km,
        max_neighbors=args.max_neighbors,
        min_neighbors=args.min_neighbors,
    )

    output_folder = project_root / "outputs" / "features"
    output_folder.mkdir(parents=True, exist_ok=True)
    features.to_csv(output_folder / "features.csv")
    targets.to_csv(output_folder / "targets.csv", index=False)
    (output_folder / "feature_metadata.json").write_text(
        json.dumps(features.attrs, indent=2),
        encoding="utf-8",
    )

    print("Feature table:", features.shape)
    print("Separate target table:", targets.shape)
    print("Horizons:", sorted(targets["horizon_hours"].unique().tolist()))
    print("Selected neighbors:", len(features.attrs["neighbors"]))
    print("Weather coverage at forecast origins:")
    print(
        pd.DataFrame.from_dict(
            features.attrs["weather_coverage"],
            orient="index",
        ).to_string()
    )
    print(
        "Unsupported weather fields:",
        ", ".join(features.attrs["unsupported_weather_fields"]),
    )
    print(features.head().to_string())
    print(targets.head().to_string(index=False))
    print("Output folder:", output_folder)
    print("PurpleAir timestamps remain provisional.")


if __name__ == "__main__":
    main()