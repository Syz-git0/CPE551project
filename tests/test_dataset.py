"""Check data loading, sensor mapping and invalid input."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from airquality.dataset import (
    PURPLEAIR_FEATURES,
    PURPLEAIR_START_UTC,
    AirQualityDataset,
    SchemaError,
)

DATA_FOLDER = Path(__file__).resolve().parents[1] / "data"
PURPLEAIR_FOLDER = DATA_FOLDER / "PurpleAirSF-1H"
EPA_FILE = DATA_FOLDER / "archive" / "epa_hourly" / "epa_sf_hourly_88101_2021-2023.csv"
needs_pa = pytest.mark.skipif(
    not ((PURPLEAIR_FOLDER / "data.npz").exists() or (PURPLEAIR_FOLDER / "data.npy").exists()),
    reason="PurpleAir data missing",
)
needs_epa = pytest.mark.skipif(not EPA_FILE.exists(), reason="optional historical EPA archive missing")


def tiny_dataset(**overrides) -> AirQualityDataset:
    """Create a small dataset, with optional field overrides for invalid input tests."""
    arguments = {
        "values": np.arange(12, dtype=float).reshape(2, 3, 2),
        "sensor_ids": ["a", "b"],
        "latitudes": [37.7, 37.8],
        "longitudes": [-122.4, -122.5],
        "timestamps": pd.date_range("2021-10-01", periods=3, freq="h", tz="UTC"),
        "feature_names": ["f1", "f2"],
        "units": {"f1": "u", "f2": "u"},
        "source": "test",
    }
    arguments.update(overrides)
    return AirQualityDataset(**arguments)


def write_purpleair(folder: Path, n=2, hours=4, ids=None, loc_ids=None, features=19) -> None:
    """Write small PurpleAir files for testing."""
    folder.mkdir()
    if ids is None:
        ids = list(range(100, 100 + n))
    if loc_ids is None:
        loc_ids = ids

    np.save(folder / "data.npy", np.ones((n, hours, features)))
    (folder / "IDs.json").write_text(json.dumps(ids), encoding="utf-8")
    locations = pd.DataFrame({
        "sensor_index": loc_ids,
        "latitude": 37.7,
        "longitude": -122.4,
    })
    locations.to_csv(folder / "sensor_loc.csv", index=False)


# Dataset attributes and lookup methods.
def test_construction_and_attributes():
    """Check the array dimensions, metadata and lookup methods on a small dataset."""
    dataset = tiny_dataset()
    assert dataset.shape == (2, 3, 2)
    assert dataset.sensor_ids == ["a", "b"]
    assert dataset.feature_index("f2") == 1
    assert dataset.sensor_index("b") == 1
    assert dataset.series("b", "f2").iloc[0] == dataset.values[1, 0, 1]
    assert dataset.missing_fraction() == 0.0
    assert list(dataset.metadata().columns) == ["sensor_id", "latitude", "longitude"]


def test_unknown_names_raise_keyerror():
    """Check that unknown feature and sensor names raise KeyError."""
    dataset = tiny_dataset()
    with pytest.raises(KeyError):
        dataset.feature_index("nope")
    with pytest.raises(KeyError):
        dataset.sensor_index("zzz")


@pytest.mark.parametrize("override", [
    {"values": np.zeros((2, 3))},  # Readings are not a 3-D array.
    {"sensor_ids": ["a"]},  # Wrong number of sensor IDs.
    {"sensor_ids": ["a", "a"]},  # Duplicate IDs.
    {"latitudes": [95.0, 37.0]},  # Latitude out of range.
    {"timestamps": pd.date_range("2021-10-01", periods=3, freq="h")},  # Missing time zone.
    {"timestamps": pd.date_range("2021-10-01", periods=2, freq="h", tz="UTC")},
    {"timestamps": pd.DatetimeIndex([
        "2021-10-01 01:00", "2021-10-01 00:00", "2021-10-01 02:00",
    ], tz="UTC")},  # Timestamps are out of order.
    {"feature_names": ["f1"]},  # Wrong number of features.
    {"units": {"f1": "u"}},  # Missing a feature unit.
])
def test_invalid_construction_is_rejected(override):
    """Reject readings and metadata with inconsistent shapes or identifiers."""
    with pytest.raises(SchemaError):
        tiny_dataset(**override)


# Check PurpleAir loading with small test files.
def test_purpleair_loader_maps_ids_and_timestamps(tmp_path):
    """Match sensor locations to the JSON axis and assign the expected UTC hours."""
    write_purpleair(tmp_path / "pa", n=3, hours=5)
    dataset = AirQualityDataset.from_purpleair(tmp_path / "pa")
    assert dataset.shape == (3, 5, 19)
    assert dataset.sensor_ids == ["100", "101", "102"]
    assert dataset.timestamps[0] == PURPLEAIR_START_UTC
    assert dataset.timestamps[-1] == PURPLEAIR_START_UTC + pd.Timedelta(hours=4)
    assert dataset.feature_names == PURPLEAIR_FEATURES


def test_purpleair_missing_file(tmp_path):
    """Report a missing PurpleAir metadata file."""
    write_purpleair(tmp_path / "pa")
    (tmp_path / "pa" / "IDs.json").unlink()
    with pytest.raises(SchemaError, match="IDs.json"):
        AirQualityDataset.from_purpleair(tmp_path / "pa")


def test_purpleair_id_mismatch(tmp_path):
    """Reject sensor IDs that disagree with the location table."""
    write_purpleair(tmp_path / "pa", ids=[1, 2], loc_ids=[2, 1])
    with pytest.raises(SchemaError, match="do not match"):
        AirQualityDataset.from_purpleair(tmp_path / "pa")


def test_purpleair_wrong_feature_count(tmp_path):
    """Reject arrays with an unexpected number of channels."""
    write_purpleair(tmp_path / "pa", features=18)
    with pytest.raises(SchemaError, match="F=18"):
        AirQualityDataset.from_purpleair(tmp_path / "pa")


def test_purpleair_reads_npz_same_as_npy(tmp_path):
    """Load equivalent readings from compressed and uncompressed NumPy files."""
    write_purpleair(tmp_path / "pa", n=2, hours=4)
    from_npy = AirQualityDataset.from_purpleair(tmp_path / "pa")
    data = np.load(tmp_path / "pa" / "data.npy")
    (tmp_path / "pa" / "data.npy").unlink()
    np.savez_compressed(tmp_path / "pa" / "data.npz", data=data)
    from_npz = AirQualityDataset.from_purpleair(tmp_path / "pa")
    assert np.array_equal(from_npy.values, from_npz.values, equal_nan=True)


def test_purpleair_npz_without_data_key(tmp_path):
    """Reject a compressed archive without the expected data array."""
    write_purpleair(tmp_path / "pa")
    (tmp_path / "pa" / "data.npy").unlink()
    np.savez_compressed(tmp_path / "pa" / "data.npz", other=np.ones((2, 4, 19)))
    with pytest.raises(SchemaError, match="named 'data'"):
        AirQualityDataset.from_purpleair(tmp_path / "pa")


def test_purpleair_missing_data_file(tmp_path):
    """Report the missing PurpleAir array when neither format is present."""
    write_purpleair(tmp_path / "pa")
    (tmp_path / "pa" / "data.npy").unlink()
    with pytest.raises(SchemaError, match="data.npz or data.npy"):
        AirQualityDataset.from_purpleair(tmp_path / "pa")


def test_purpleair_sensor_count_mismatch(tmp_path):
    """Reject a sensor axis that disagrees with the ID list."""
    write_purpleair(tmp_path / "pa", n=2)
    np.save(tmp_path / "pa" / "data.npy", np.ones((3, 4, 19)))
    with pytest.raises(SchemaError):
        AirQualityDataset.from_purpleair(tmp_path / "pa")


# EPA test columns follow the order returned by epa_row.
EPA_COLUMNS = [
    "State Code", "County Code", "Site Num", "Parameter Code", "Latitude",
    "Longitude", "Date GMT", "Time GMT", "Sample Measurement", "Units of Measure",
]


def write_epa(path: Path, rows: list, drop=None) -> None:
    """Write hourly EPA fixture rows with optional omitted columns."""
    frame = pd.DataFrame(rows, columns=EPA_COLUMNS)
    if drop:
        frame = frame.drop(columns=drop)
    frame.to_csv(path, index=False)


def epa_row(hour, value, param="88101", unit="Micrograms/cubic meter (LC)", site="0005") -> list:
    """Build an hourly measurement row for the requested instrument."""
    return [
        "06", "075", site, param, 37.77, -122.40,
        "2022-01-01", f"{hour:02d}:00", value, unit,
    ]


def test_epa_loader_fills_missing_hours_with_nan(tmp_path):
    """Keep gaps as NaN when aligning EPA readings to hourly slots."""
    write_epa(tmp_path / "e.csv", [epa_row(0, 5), epa_row(2, 9)])
    dataset = AirQualityDataset.from_epa_hourly_csv(tmp_path / "e.csv")
    assert dataset.sensor_ids == ["06-075-0005"]
    assert dataset.shape == (1, 3, 1)
    assert np.isnan(dataset.values[0, 1, 0])
    assert dataset.values[0, 2, 0] == 9


def test_epa_missing_column(tmp_path):
    """Require the source columns used to identify and align an EPA reading."""
    write_epa(tmp_path / "e.csv", [epa_row(0, 5)], drop=["Time GMT"])
    with pytest.raises(SchemaError, match="missing columns"):
        AirQualityDataset.from_epa_hourly_csv(tmp_path / "e.csv")


def test_epa_wrong_parameter_rejected(tmp_path):
    """Reject a parameter other than the expected EPA mass measurement."""
    write_epa(tmp_path / "e.csv", [epa_row(0, 5, param="86101")])
    with pytest.raises(SchemaError, match="parameter 88101"):
        AirQualityDataset.from_epa_hourly_csv(tmp_path / "e.csv")


def test_epa_unit_mismatch_rejected(tmp_path):
    """Reject source units inconsistent with the PM2.5 loader."""
    write_epa(tmp_path / "e.csv", [epa_row(0, 5, unit="Parts per billion")])
    with pytest.raises(SchemaError, match="units"):
        AirQualityDataset.from_epa_hourly_csv(tmp_path / "e.csv")


def test_epa_bad_number_rejected(tmp_path):
    """Report malformed concentration fields in the EPA input."""
    write_epa(tmp_path / "e.csv", [epa_row(0, "abc")])
    with pytest.raises(SchemaError, match="cannot parse"):
        AirQualityDataset.from_epa_hourly_csv(tmp_path / "e.csv")


# Check local files and the currently assumed time range.
@needs_pa
def test_real_purpleair_file():
    """Check metadata and array dimensions against the packaged PurpleAir snapshot."""
    dataset = AirQualityDataset.from_purpleair(PURPLEAIR_FOLDER)
    assert dataset.shape == (112, 13633, 19)
    assert dataset.timestamps[-1] == pd.Timestamp("2023-04-22 00:00:00", tz="UTC")
    assert dataset.latitudes.min() > 37.7 and dataset.longitudes.max() < -122.3
    assert 0 < dataset.missing_fraction() < 0.01


@needs_epa
def test_real_epa_file():
    """Load the real EPA fixture when the local source is available."""
    dataset = AirQualityDataset.from_epa_hourly_csv(EPA_FILE)
    assert dataset.sensor_ids == ["06-075-0005"]
    assert dataset.units["pm2.5_epa_lc"].startswith("Micrograms/cubic meter")
    assert dataset.timestamps.tz is not None


@needs_pa
@needs_epa
def test_real_files_overlap_in_time():
    """Check the intersection of the real EPA and PurpleAir time axes."""
    purpleair = AirQualityDataset.from_purpleair(PURPLEAIR_FOLDER)
    epa = AirQualityDataset.from_epa_hourly_csv(EPA_FILE)
    start = max(purpleair.timestamps[0], epa.timestamps[0])
    end = min(purpleair.timestamps[-1], epa.timestamps[-1])
    assert start == pd.Timestamp("2021-10-01", tz="UTC")
    assert end == pd.Timestamp("2023-04-22", tz="UTC")
