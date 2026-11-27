"""Read EPA daily ZIPs."""

from pathlib import Path

import pandas as pd

from .dataset import SchemaError

# Local names follow epa_source_inventory.md.
EPA_DAILY_FILES = {
    "County AQI": "daily_aqi_by_county_2022.zip",
    "PM2.5 FRM/FEM Mass": "daily_88101_2022.zip",
    "PM2.5 non FRM/FEM Mass": "daily_88502_2022.zip",
    "PM2.5 Speciation": "daily_SPEC_2022.zip",
    "PMc Mass": "daily_86101_2022.zip",
}


def read_epa_daily_zip(
    path: str | Path, *, state_code: str | None = "06",
    county_code: str | None = "075", chunksize: int = 100_000,
) -> pd.DataFrame:
    """Read selected county records; retain local dates and instrument fields."""
    path = Path(path)
    if path.suffix.lower() != ".zip":
        raise SchemaError("EPA daily input must be a ZIP file")
    if not isinstance(chunksize, int) or isinstance(chunksize, bool) or chunksize <= 0:
        raise ValueError("chunksize must be a positive integer")

    header = pd.read_csv(path, compression="zip", dtype=str, nrows=0)
    required_columns = ["State Code", "County Code", "AQI"]
    if "Date Local" in header.columns:
        date_column = "Date Local"
        required_columns += [
            "Date Local", "Site Num", "Parameter Code", "Latitude", "Longitude",
            "Arithmetic Mean", "Units of Measure", "Sample Duration", "POC",
            "Pollutant Standard", "Event Type",
        ]
        numeric_columns = ["Latitude", "Longitude", "Arithmetic Mean", "AQI"]
    else:
        date_column = "Date"
        required_columns += ["Date", "Category", "Defining Parameter", "Defining Site"]
        numeric_columns = ["AQI"]

    missing_columns = [name for name in required_columns if name not in header.columns]
    if missing_columns:
        raise SchemaError(f"EPA daily file is missing columns: {missing_columns}")

    selected_parts = []
    with pd.read_csv(path, compression="zip", dtype=str, chunksize=chunksize) as chunks:
        for chunk in chunks:
            if state_code is not None:
                chunk = chunk.loc[chunk["State Code"] == state_code]
            if county_code is not None:
                chunk = chunk.loc[chunk["County Code"] == county_code]
            if not chunk.empty:
                selected_parts.append(chunk.copy())

    frame = pd.concat(selected_parts, ignore_index=True) if selected_parts else header.copy()
    try:
        frame[date_column] = pd.to_datetime(frame[date_column], format="%Y-%m-%d")
        if frame[date_column].isna().any():
            raise ValueError("daily records need a date")
        for name in numeric_columns:
            frame[name] = pd.to_numeric(frame[name], errors="raise")
    except (ValueError, TypeError) as error:
        raise SchemaError(f"cannot parse EPA daily dates or numbers: {error}") from error
    return frame
