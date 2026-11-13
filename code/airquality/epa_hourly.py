"""Read and filter national EPA hourly ZIPs in chunks, without extracting CSVs."""

from pathlib import Path

import pandas as pd

from .dataset import EPA_PARAMETER_CODE, EPA_REQUIRED_COLUMNS, EPA_UNIT_TEXT, SchemaError


def read_epa_hourly_zip(
    path: str | Path, *, state_code: str | None = "06",
    county_code: str | None = "075", chunksize: int = 100_000,
) -> pd.DataFrame:
    """Return selected PM2.5 records with an added timezone-aware utc column.

    Default to San Francisco County. Keep codes, POC and measurement-method
    information, including separate records from different instruments.
    Preserve original observation times, including readings at minute :26.
    No resampling, averaging or alignment to PurpleAir happens here.
    """
    path = Path(path)
    if path.suffix.lower() != ".zip":
        raise SchemaError("EPA hourly input must be a ZIP file")
    if not isinstance(chunksize, int) or isinstance(chunksize, bool) or chunksize <= 0:
        raise ValueError("chunksize must be a positive integer")

    header = pd.read_csv(path, compression="zip", dtype=str, nrows=0)
    missing_columns = [name for name in EPA_REQUIRED_COLUMNS + ["POC"] if name not in header.columns]
    if missing_columns:
        raise SchemaError(f"EPA hourly file is missing columns: {missing_columns}")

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

    if not frame.empty:
        if set(frame["Parameter Code"]) != {EPA_PARAMETER_CODE}:
            raise SchemaError(f"EPA hourly file must contain only parameter {EPA_PARAMETER_CODE}")
        if set(frame["Units of Measure"]) != {EPA_UNIT_TEXT}:
            raise SchemaError(f"EPA hourly units must be {EPA_UNIT_TEXT!r}")
    try:
        frame["utc"] = pd.to_datetime(
            frame["Date GMT"] + " " + frame["Time GMT"],
            format="%Y-%m-%d %H:%M", utc=True,
        )
        if frame["utc"].isna().any():
            raise ValueError("hourly records need a UTC timestamp")
        for name in ("Sample Measurement", "Latitude", "Longitude"):
            frame[name] = pd.to_numeric(frame[name], errors="raise")
    except (ValueError, TypeError) as error:
        raise SchemaError(f"cannot parse EPA hourly times or numbers: {error}") from error
    return frame
