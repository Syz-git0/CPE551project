"""Test epa daily."""

from pathlib import Path

import pandas as pd
import pytest

from airquality import AirQualityDataset, SchemaError, read_epa_daily_zip, read_epa_file_names

DATA_FOLDER = Path(__file__).resolve().parents[1] / "data" / "epa"


def daily_row(**overrides) -> dict:
    """Build a daily EPA row with the requested field overrides."""
    row = {
        "State Code": "06", "County Code": "075", "Site Num": "0005",
        "Parameter Code": "88101", "POC": "3", "Latitude": "37.77",
        "Longitude": "-122.40", "Date Local": "2022-01-01",
        "Arithmetic Mean": "5.5", "AQI": "23",
        "Units of Measure": "Micrograms/cubic meter (LC)",
        "Sample Duration": "24 HOUR", "Pollutant Standard": "PM25 24-hour 2012",
        "Event Type": "No Events",
    }
    row.update(overrides)
    return row


def write_daily_zip(path: Path, rows: list[dict]) -> None:
    """Package daily fixture rows as a CSV inside a ZIP."""
    pd.DataFrame(rows).to_csv(
        path, index=False,
        compression={"method": "zip", "archive_name": path.stem + ".csv"},
    )


def test_daily_loader_filters_across_chunks_and_keeps_instruments(tmp_path):
    """Filter multiple input chunks while retaining separate instrument records."""
    path = tmp_path / "daily.zip"
    write_daily_zip(path, [
        daily_row(**{"County Code": "001"}),
        daily_row(),
        daily_row(**{"State Code": "12"}),
        daily_row(**{"POC": "4", "Arithmetic Mean": "7.0"}),
    ])
    frame = read_epa_daily_zip(path, chunksize=1)
    assert len(frame) == 2
    assert frame["Site Num"].tolist() == ["0005", "0005"]
    assert frame["State Code"].tolist() == ["06", "06"]
    assert frame["POC"].tolist() == ["3", "4"]
    assert frame["Arithmetic Mean"].tolist() == [5.5, 7.0]
    assert frame["Date Local"].dt.tz is None
    assert frame["Date Local"].iloc[0] == pd.Timestamp("2022-01-01")
    assert not list(tmp_path.glob("*.csv"))


def test_county_aqi_uses_its_own_columns(tmp_path):
    """Read county AQI using the county summary schema."""
    path = tmp_path / "aqi.zip"
    write_daily_zip(path, [{
        "State Code": "06", "County Code": "075", "county Name": "San Francisco",
        "Date": "2022-01-01", "AQI": "23", "Category": "Good",
        "Defining Parameter": "PM2.5", "Defining Site": "06-075-0005",
    }])
    frame = read_epa_daily_zip(path)
    assert frame["AQI"].iloc[0] == 23
    assert frame["Date"].iloc[0] == pd.Timestamp("2022-01-01")
    assert frame["county Name"].iloc[0] == "San Francisco"
    assert frame["Defining Site"].iloc[0] == "06-075-0005"


def test_speciation_keeps_parameters_units_and_missing_aqi(tmp_path):
    """Keep distinct chemical measurements and permit absent source AQI."""
    path = tmp_path / "spec.zip"
    write_daily_zip(path, [
        daily_row(**{"Parameter Code": "63102", "Units of Measure": "Inverse 100 Megameters", "AQI": None}),
        daily_row(**{"Parameter Code": "88301", "Units of Measure": "Nanograms/cubic meter (LC)", "AQI": None}),
    ])
    frame = read_epa_daily_zip(path)
    assert frame["Parameter Code"].tolist() == ["63102", "88301"]
    assert frame["Units of Measure"].nunique() == 2
    assert frame["AQI"].isna().all()


def test_no_county_records_returns_typed_empty_table(tmp_path):
    """Preserve the expected schema when the selected county has no rows."""
    path = tmp_path / "daily.zip"
    write_daily_zip(path, [daily_row(**{"County Code": "001"})])
    frame = read_epa_daily_zip(path)
    assert frame.empty
    assert "Pollutant Standard" in frame.columns
    assert pd.api.types.is_datetime64_any_dtype(frame["Date Local"])
    assert pd.api.types.is_numeric_dtype(frame["Arithmetic Mean"])


def test_geographic_filters_can_be_disabled(tmp_path):
    """Read records across regions when geographic filtering is disabled."""
    path = tmp_path / "daily.zip"
    write_daily_zip(path, [daily_row(), daily_row(**{"County Code": "001"}),
                           daily_row(**{"State Code": "12"})])
    assert len(read_epa_daily_zip(path, county_code=None)) == 2
    assert len(read_epa_daily_zip(path, state_code=None, county_code=None)) == 3


def test_missing_daily_columns_are_rejected(tmp_path):
    """Reject daily input that omits required fields."""
    path = tmp_path / "daily.zip"
    row = daily_row()
    del row["Arithmetic Mean"]
    write_daily_zip(path, [row])
    with pytest.raises(SchemaError, match="Arithmetic Mean"):
        read_epa_daily_zip(path)


@pytest.mark.parametrize("column,value", [
    ("Date Local", "2022-02-30"), ("Date Local", None),
    ("Arithmetic Mean", "bad"), ("AQI", "bad"),
])
def test_invalid_daily_dates_and_numbers_are_rejected(tmp_path, column, value):
    """Reject malformed local dates and numeric daily measurements."""
    path = tmp_path / "daily.zip"
    write_daily_zip(path, [daily_row(**{column: value})])
    with pytest.raises(SchemaError, match="cannot parse"):
        read_epa_daily_zip(path)


def test_hourly_loader_rejects_daily_zip(tmp_path):
    """Reject a daily archive passed to the hourly reader."""
    path = tmp_path / "daily.zip"
    write_daily_zip(path, [daily_row()])
    with pytest.raises(SchemaError, match="missing columns"):
        AirQualityDataset.from_epa_hourly_csv(path)


@pytest.mark.parametrize("filename,expected_rows", [
    ("daily_aqi_by_county_2022.zip", 364), ("daily_88101_2022.zip", 725),
    ("daily_88502_2022.zip", 0), ("daily_SPEC_2022.zip", 0),
    ("daily_86101_2022.zip", 0),
])
def test_real_daily_files(filename, expected_rows):
    """Read the packaged daily archives using their actual schemas."""
    archive_name = read_epa_file_names()[filename.replace(".zip", ".csv")]
    path = DATA_FOLDER / archive_name
    if not path.exists():
        pytest.skip("EPA daily ZIP missing")
    frame = read_epa_daily_zip(path)
    assert len(frame) == expected_rows
    if not frame.empty:
        date_column = "Date" if "Date" in frame.columns else "Date Local"
        assert set(frame[date_column].dt.year) == {2022}
        assert set(frame["State Code"]) == {"06"}
        assert set(frame["County Code"]) == {"075"}
