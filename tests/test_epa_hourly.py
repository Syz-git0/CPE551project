"""Test epa hourly."""

import pandas as pd
import pytest

from airquality import SchemaError, read_epa_hourly_zip


def hourly_row(**overrides) -> dict:
    """Build an hourly EPA row with configurable metadata."""
    row = {
        "State Code": "06", "County Code": "075", "Site Num": "0005",
        "Parameter Code": "88101", "POC": "3", "Latitude": "37.77",
        "Longitude": "-122.40", "Date GMT": "2022-01-01", "Time GMT": "00:26",
        "Date Local": "2021-12-31", "Time Local": "16:26",
        "Sample Measurement": "5.5", "Units of Measure": "Micrograms/cubic meter (LC)",
        "Method Code": "170", "Qualifier": None,
    }
    row.update(overrides)
    return row


def write_hourly_zip(path, rows) -> None:
    """Package hourly fixture rows as a zipped CSV."""
    pd.DataFrame(rows).to_csv(
        path, index=False, compression={"method": "zip", "archive_name": "hourly.csv"},
    )


def test_hourly_loader_preserves_utc_minutes_and_instruments(tmp_path):
    """Retain source UTC minutes and distinct instrument identifiers."""
    path = tmp_path / "hourly.zip"
    write_hourly_zip(path, [
        hourly_row(**{"County Code": "001"}), hourly_row(),
        hourly_row(**{"State Code": "12"}),
        hourly_row(**{"POC": "4", "Time GMT": "00:00", "Sample Measurement": "7"}),
    ])
    frame = read_epa_hourly_zip(path, chunksize=1)
    assert len(frame) == 2
    assert frame["Site Num"].tolist() == ["0005", "0005"]
    assert frame["POC"].tolist() == ["3", "4"]
    assert frame["Sample Measurement"].tolist() == [5.5, 7.0]
    assert frame["utc"].tolist() == [
        pd.Timestamp("2022-01-01 00:26", tz="UTC"),
        pd.Timestamp("2022-01-01 00:00", tz="UTC"),
    ]
    assert frame["Date Local"].iloc[0] == "2021-12-31"
    assert frame["Method Code"].tolist() == ["170", "170"]
    assert not list(tmp_path.glob("*.csv"))


def test_hourly_loader_returns_empty_county_without_inventing_times(tmp_path):
    """Return an empty selection when a county has no matching records."""
    path = tmp_path / "hourly.zip"
    write_hourly_zip(path, [hourly_row(**{"County Code": "001"})])
    frame = read_epa_hourly_zip(path)
    assert frame.empty
    assert str(frame["utc"].dt.tz) == "UTC"
    assert pd.api.types.is_numeric_dtype(frame["Sample Measurement"])


def test_hourly_filters_can_be_disabled(tmp_path):
    """Read all regions when hourly geographic filters are disabled."""
    path = tmp_path / "hourly.zip"
    write_hourly_zip(path, [hourly_row(), hourly_row(**{"County Code": "001"}),
                            hourly_row(**{"State Code": "12"})])
    assert len(read_epa_hourly_zip(path, county_code=None)) == 2
    assert len(read_epa_hourly_zip(path, state_code=None, county_code=None)) == 3


@pytest.mark.parametrize("column,value", [
    ("Date GMT", "2022-02-30"), ("Time GMT", None),
    ("Sample Measurement", "bad"), ("Latitude", "bad"),
])
def test_invalid_hourly_times_and_numbers_are_rejected(tmp_path, column, value):
    """Reject invalid source timestamps and numeric measurements."""
    path = tmp_path / "hourly.zip"
    write_hourly_zip(path, [hourly_row(**{column: value})])
    with pytest.raises(SchemaError, match="cannot parse"):
        read_epa_hourly_zip(path)


@pytest.mark.parametrize("column,value,message", [
    ("Parameter Code", "86101", "parameter 88101"),
    ("Units of Measure", "Parts per billion", "hourly units"),
])
def test_hourly_parameters_and_units_are_checked(tmp_path, column, value, message):
    """Require compatible EPA parameters and concentration units."""
    path = tmp_path / "hourly.zip"
    write_hourly_zip(path, [hourly_row(**{column: value})])
    with pytest.raises(SchemaError, match=message):
        read_epa_hourly_zip(path)


def test_hourly_required_columns_are_checked_before_loading(tmp_path):
    """Detect missing hourly schema fields before processing observations."""
    path = tmp_path / "hourly.zip"
    row = hourly_row()
    del row["Time GMT"]
    write_hourly_zip(path, [row])
    with pytest.raises(SchemaError, match="Time GMT"):
        read_epa_hourly_zip(path)


@pytest.mark.parametrize("year,rows", [(2021, 8484), (2022, 8626), (2023, 7842)])
def test_supplied_sf_hourly_archives(year, rows):
    """Read the three supplied San Francisco hourly subsets."""
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / "data/epa" / f"hourly_88101_{year}_sf.zip"
    if not path.exists():
        pytest.skip("supplied SF hourly ZIP missing")
    frame = read_epa_hourly_zip(path)
    assert len(frame) == rows
    assert set(frame["State Code"]) == {"06"}
    assert set(frame["County Code"]) == {"075"}
    assert set(frame["Site Num"]) == {"0005"}
    assert str(frame["utc"].dt.tz) == "UTC"
    assert frame["utc"].min() == pd.Timestamp(f"{year}-01-01 08:00", tz="UTC")
    assert frame["utc"].max() == pd.Timestamp(f"{year+1}-01-01 07:00", tz="UTC")
