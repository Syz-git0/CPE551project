"""Load PurpleAir and small hourly EPA subsets into AirQualityDataset.

Input: NumPy, JSON and CSV files under data/.
Output: readings, sensor details, UTC times and units. See docs/data_format.md.
Dependencies: numpy and pandas.

Missing values stay as NaN. Outliers are left for preprocessing.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

# Assumed start based on the earlier EPA comparison; awaiting author confirmation.
PURPLEAIR_START_UTC = pd.Timestamp("2021-10-01 00:00:00", tz="UTC")

# Keep this order aligned with the third axis of data.npy.
PURPLEAIR_FEATURES = [
    "humidity",
    "temperature",
    "pressure",
    "pm2.5_alt",
    "scattering_coefficient",
    "deciviews",
    "visual_range",
    "0.3_um_count",
    "0.5_um_count",
    "1.0_um_count",
    "2.5_um_count",
    "5.0_um_count",
    "10.0_um_count",
    "pm1.0_cf_1",
    "pm1.0_atm",
    "pm2.5_atm",
    "pm2.5_cf_1",
    "pm10.0_atm",
    "pm10.0_cf_1",
]

PURPLEAIR_UNITS = {
    "humidity": "percent",
    "temperature": "degF",
    "pressure": "millibar",
    "pm2.5_alt": "ug/m3",
    "scattering_coefficient": "source-defined",
    "deciviews": "source-defined",
    "visual_range": "source-defined",
    "0.3_um_count": "particles/100ml",
    "0.5_um_count": "particles/100ml",
    "1.0_um_count": "particles/100ml",
    "2.5_um_count": "particles/100ml",
    "5.0_um_count": "particles/100ml",
    "10.0_um_count": "particles/100ml",
    "pm1.0_cf_1": "ug/m3",
    "pm1.0_atm": "ug/m3",
    "pm2.5_atm": "ug/m3",
    "pm2.5_cf_1": "ug/m3",
    "pm10.0_atm": "ug/m3",
    "pm10.0_cf_1": "ug/m3",
}

EPA_FEATURE = "pm2.5_epa_lc"
EPA_UNIT_TEXT = "Micrograms/cubic meter (LC)"
EPA_PARAMETER_CODE = "88101"
EPA_REQUIRED_COLUMNS = [
    "State Code",
    "County Code",
    "Site Num",
    "Parameter Code",
    "Latitude",
    "Longitude",
    "Date GMT",
    "Time GMT",
    "Sample Measurement",
    "Units of Measure",
]


class SchemaError(ValueError):
    """Input files or data do not match the expected format."""


class AirQualityDataset:
    """Store readings with shape (sensors, hours, features).

    sensor_ids, latitudes and longitudes follow the same sensor order.
    timestamps uses UTC. feature_names and units describe each feature.
    source identifies the dataset.
    """

    def __init__(
        self, values, sensor_ids, latitudes, longitudes, timestamps,
        feature_names, units, source: str,
    ):
        values = np.asarray(values, dtype=np.float64)
        if values.ndim != 3:
            raise SchemaError(f"values must be 3-D (N, L, F); got ndim={values.ndim}")
        sensor_count, hour_count, feature_count = values.shape

        sensor_ids = [str(sensor_id) for sensor_id in sensor_ids]
        if len(sensor_ids) != sensor_count:
            raise SchemaError(f"{len(sensor_ids)} sensor ids but values has N={sensor_count}")
        if len(set(sensor_ids)) != sensor_count:
            raise SchemaError("sensor ids must be unique")

        latitudes = np.asarray(latitudes, dtype=np.float64)
        longitudes = np.asarray(longitudes, dtype=np.float64)
        if latitudes.shape != (sensor_count,) or longitudes.shape != (sensor_count,):
            raise SchemaError("latitudes/longitudes must each have one value per sensor")
        if not np.isfinite(latitudes).all() or not np.isfinite(longitudes).all():
            raise SchemaError("latitude/longitude must be finite")
        if np.any(np.abs(latitudes) > 90) or np.any(np.abs(longitudes) > 180):
            raise SchemaError("latitude/longitude out of range")

        timestamps = pd.DatetimeIndex(timestamps)
        if timestamps.tz is None or str(timestamps.tz) != "UTC":
            raise SchemaError("timestamps must be timezone-aware UTC")
        if len(timestamps) != hour_count:
            raise SchemaError(f"{len(timestamps)} timestamps but values has L={hour_count}")
        if timestamps.hasnans or not timestamps.is_monotonic_increasing or timestamps.has_duplicates:
            raise SchemaError("timestamps must be strictly increasing")

        feature_names = list(feature_names)
        if len(feature_names) != feature_count:
            raise SchemaError(f"{len(feature_names)} feature names but values has F={feature_count}")
        if len(set(feature_names)) != feature_count:
            raise SchemaError("feature names must be unique")
        missing_units = [name for name in feature_names if name not in units]
        if missing_units:
            raise SchemaError(f"no unit given for features: {missing_units}")

        self.values = values
        self.sensor_ids = sensor_ids
        self.latitudes = latitudes
        self.longitudes = longitudes
        self.timestamps = timestamps
        self.feature_names = feature_names
        self.units = {name: units[name] for name in feature_names}
        self.source = str(source)

    @property
    def shape(self) -> tuple[int, int, int]:
        """Return the number of sensors, hours and features."""
        return self.values.shape

    def feature_index(self, name: str) -> int:
        """Find a feature position, or raise KeyError if the name is missing."""
        try:
            return self.feature_names.index(name)
        except ValueError:
            raise KeyError(f"unknown feature {name!r}; have {self.feature_names}") from None

    def sensor_index(self, sensor_id: str | int) -> int:
        """Find a sensor position, or raise KeyError if the ID is missing."""
        try:
            return self.sensor_ids.index(str(sensor_id))
        except ValueError:
            raise KeyError(f"unknown sensor id {sensor_id!r}") from None

    def series(self, sensor_id: str | int, feature: str) -> pd.Series:
        """Return one sensor feature as a series indexed by time."""
        sensor_position = self.sensor_index(sensor_id)
        feature_position = self.feature_index(feature)
        values = self.values[sensor_position, :, feature_position]
        return pd.Series(values, index=self.timestamps, name=f"{sensor_id}:{feature}")

    def missing_fraction(self) -> float:
        """Return the fraction of readings that are NaN."""
        return float(np.isnan(self.values).mean())

    def metadata(self) -> pd.DataFrame:
        """Return one row per sensor with its ID and coordinates."""
        return pd.DataFrame({
            "sensor_id": self.sensor_ids,
            "latitude": self.latitudes,
            "longitude": self.longitudes,
        })

    def __repr__(self) -> str:
        sensor_count, hour_count, feature_count = self.shape
        coverage = f"{self.timestamps[0]} .. {self.timestamps[-1]}" if hour_count else "no timestamps"
        return (
            f"AirQualityDataset(source={self.source!r}, sensors={sensor_count}, "
            f"hours={hour_count}, features={feature_count}, "
            f"{coverage})"
        )

    def __str__(self) -> str:
        """Describe source, dimensions, UTC coverage and missing readings."""
        sensor_count, hour_count, feature_count = self.shape
        coverage = f"{self.timestamps[0]} to {self.timestamps[-1]}" if hour_count else "empty"
        missing = int(np.isnan(self.values).sum())
        return (
            f"{self.source}: {sensor_count} sensors, {hour_count} timestamps, "
            f"{feature_count} features\nUTC coverage: {coverage}\n"
            f"Missing readings: {missing}/{self.values.size}"
        )

    def __add__(self, other: object) -> AirQualityDataset:
        """Join time coverage for the same source, sensors and measurements.

        Align sensor/feature order by name. Keep identical overlapping hours once;
        reject conflicting values, including a missing versus populated reading.
        Return independent arrays with the sorted union of observed timestamps.
        """
        if not isinstance(other, AirQualityDataset):
            return NotImplemented
        if self.source != other.source:
            raise SchemaError("Dataset addition requires the same source")
        if set(self.sensor_ids) != set(other.sensor_ids):
            raise SchemaError("Dataset addition requires the same sensor IDs")
        if set(self.feature_names) != set(other.feature_names) or self.units != other.units:
            raise SchemaError("Dataset addition requires matching features and units")
        sensor_order = [other.sensor_index(sensor_id) for sensor_id in self.sensor_ids]
        feature_order = [other.feature_index(name) for name in self.feature_names]
        if (not np.array_equal(self.latitudes, other.latitudes[sensor_order])
                or not np.array_equal(self.longitudes, other.longitudes[sensor_order])):
            raise SchemaError("Dataset addition requires matching sensor coordinates")
        right_values = other.values[sensor_order][:, :, feature_order]
        overlap = self.timestamps.intersection(other.timestamps)
        if len(overlap):
            left_overlap = self.values[:, self.timestamps.get_indexer(overlap), :]
            right_overlap = right_values[:, other.timestamps.get_indexer(overlap), :]
            if not np.array_equal(left_overlap, right_overlap, equal_nan=True):
                raise SchemaError("Conflicting readings at overlapping timestamps")
        timestamps = self.timestamps.union(other.timestamps).sort_values()
        values = np.full((self.shape[0], len(timestamps), self.shape[2]), np.nan)
        values[:, timestamps.get_indexer(self.timestamps), :] = self.values
        values[:, timestamps.get_indexer(other.timestamps), :] = right_values
        return AirQualityDataset(
            values, self.sensor_ids, self.latitudes.copy(), self.longitudes.copy(),
            timestamps, self.feature_names, self.units, self.source,
        )

    @classmethod
    def from_purpleair(cls, folder: str | Path) -> AirQualityDataset:
        """Read PurpleAir readings, sensor IDs and coordinates from a folder.

        The files have no timestamps, so we assume hourly steps from PURPLEAIR_START_UTC.
        See docs/purpleair_data.md for the time assumption and its limits.
        """
        folder = Path(folder)
        for filename in ("IDs.json", "sensor_loc.csv"):
            if not (folder / filename).is_file():
                raise SchemaError(f"missing file {filename} in {folder}")

        # data.npz (lossless compressed copy, array stored under the key "data") is
        # preferred; data.npy is accepted too. Both hold the same values.
        data_path = next(
            (folder / name for name in ("data.npz", "data.npy") if (folder / name).is_file()),
            None,
        )
        if data_path is None:
            raise SchemaError(f"missing file data.npz or data.npy in {folder}")
        if data_path.suffix == ".npz":
            with np.load(data_path) as archive:
                if "data" not in archive.files:
                    raise SchemaError(f"{data_path.name} must contain an array named 'data'")
                values = archive["data"]
        else:
            values = np.load(data_path)
        if values.ndim != 3:
            raise SchemaError(f"{data_path.name} must be 3-D; got shape {values.shape}")
        if values.shape[2] != len(PURPLEAIR_FEATURES):
            raise SchemaError(f"{data_path.name} has F={values.shape[2]}, expected {len(PURPLEAIR_FEATURES)}")

        with open(folder / "IDs.json", encoding="utf-8") as file:
            sensor_ids = json.load(file)
        if not isinstance(sensor_ids, list):
            raise SchemaError("IDs.json must contain a list of sensor ids")

        locations = pd.read_csv(folder / "sensor_loc.csv")
        required_columns = {"sensor_index", "latitude", "longitude"}
        if not required_columns.issubset(locations.columns):
            raise SchemaError(
                f"sensor_loc.csv needs columns {sorted(required_columns)}; "
                f"has {list(locations.columns)}"
            )

        # All three files must use the same sensor order to match readings to coordinates.
        sensor_ids = [str(int(sensor_id)) for sensor_id in sensor_ids]
        location_ids = [str(int(sensor_id)) for sensor_id in locations["sensor_index"]]
        if location_ids != sensor_ids:
            raise SchemaError("sensor_loc.csv ids do not match IDs.json (same ids, same order required)")
        if values.shape[0] != len(sensor_ids):
            raise SchemaError(f"{data_path.name} has N={values.shape[0]} sensors but IDs.json has {len(sensor_ids)}")

        timestamps = pd.date_range(PURPLEAIR_START_UTC, periods=values.shape[1], freq="h")
        return cls(
            values=values,
            sensor_ids=sensor_ids,
            latitudes=locations["latitude"].to_numpy(),
            longitudes=locations["longitude"].to_numpy(),
            timestamps=timestamps,
            feature_names=PURPLEAIR_FEATURES,
            units=PURPLEAIR_UNITS,
            source="PurpleAirSF-1H",
        )

    @classmethod
    def from_epa_hourly_csv(cls, path: str | Path) -> AirQualityDataset:
        """Read a small hourly EPA PM2.5 table for parameter 88101.

        Site IDs combine state, county and site codes. Times use Date GMT and Time GMT.
        Average records at the same site and hour. Missing hours stay as NaN.
        Use read_epa_hourly_zip to filter national ZIPs before preprocessing.
        Use read_epa_daily_zip for the separate daily files.
        """
        # Check the header before loading a potentially large file.
        header = pd.read_csv(path, dtype=str, nrows=0)
        missing_columns = [name for name in EPA_REQUIRED_COLUMNS if name not in header.columns]
        if missing_columns:
            raise SchemaError(f"EPA file is missing columns: {missing_columns}")
        # Read codes as strings to keep leading zeros.
        frame = pd.read_csv(path, dtype=str)
        if frame.empty:
            raise SchemaError("EPA file has no rows")
        if set(frame["Parameter Code"]) != {EPA_PARAMETER_CODE}:
            raise SchemaError(
                f"EPA file must contain only parameter {EPA_PARAMETER_CODE}; "
                f"found {sorted(set(frame['Parameter Code']))}"
            )
        if set(frame["Units of Measure"]) != {EPA_UNIT_TEXT}:
            raise SchemaError(
                f"EPA units must be {EPA_UNIT_TEXT!r}; "
                f"found {sorted(set(frame['Units of Measure']))}"
            )

        try:
            frame["utc"] = pd.to_datetime(frame["Date GMT"] + " " + frame["Time GMT"], utc=True)
            frame["value"] = frame["Sample Measurement"].astype(float)
            frame["lat"] = frame["Latitude"].astype(float)
            frame["lon"] = frame["Longitude"].astype(float)
        except (ValueError, TypeError) as error:
            raise SchemaError(f"cannot parse EPA timestamps or numbers: {error}") from error
        frame["site"] = frame["State Code"] + "-" + frame["County Code"] + "-" + frame["Site Num"]

        sensor_ids = sorted(frame["site"].unique())
        timestamps = pd.date_range(frame["utc"].min(), frame["utc"].max(), freq="h")
        values = np.full((len(sensor_ids), len(timestamps), 1), np.nan)
        latitudes = []
        longitudes = []

        for sensor_position, sensor_id in enumerate(sensor_ids):
            site_data = frame[frame["site"] == sensor_id]
            hourly_values = site_data.groupby("utc")["value"].mean()
            hourly_values = hourly_values.reindex(timestamps)
            values[sensor_position, :, 0] = hourly_values.to_numpy()
            latitudes.append(site_data["lat"].iloc[0])
            longitudes.append(site_data["lon"].iloc[0])

        return cls(
            values=values,
            sensor_ids=sensor_ids,
            latitudes=latitudes,
            longitudes=longitudes,
            timestamps=timestamps,
            feature_names=[EPA_FEATURE],
            units={EPA_FEATURE: EPA_UNIT_TEXT},
            source="EPA-88101-hourly",
        )


if __name__ == "__main__":
    data_folder = Path(__file__).resolve().parents[2] / "data"
    purpleair = AirQualityDataset.from_purpleair(data_folder / "PurpleAirSF-1H")
    print(purpleair)
    print("Run python code/main.py to also load the eight EPA daily and hourly ZIPs.")
