"""Demonstrate AQIValidator composition using packaged project data.

Author: Christina Bennett
Group: 21, CPE551

Uses the existing loaders and the reference settings in code/main.py.
PurpleAir-dependent results remain provisional.
"""

from pathlib import Path

import pandas as pd

from airquality.dataset import AirQualityDataset
from airquality.epa_daily import read_epa_daily_zip
from airquality.epa_files import read_epa_file_names
from airquality.epa_hourly import read_epa_hourly_zip
from airquality.aqi_validator import AQIValidator
from airquality.preprocessing import hourly_overlap_summary


def main():
    """Load the required observations and exercise the validator instance."""
    data_folder = Path(__file__).resolve().parents[1] / "data"

    print("Loading PurpleAir observations...", flush=True)
    dataset = AirQualityDataset.from_purpleair(
        data_folder / "PurpleAirSF-1H"
    )

    # Use the existing filename mapping rather than inventing archive names.
    file_names = read_epa_file_names()

    print("Loading the EPA daily PM2.5 reference...", flush=True)
    reference_daily = read_epa_daily_zip(
        data_folder / "epa" / file_names["daily_88101_2022.csv"]
    )

    hourly_parts = []
    for year in (2021, 2022, 2023):
        csv_name = f"hourly_88101_{year}_sf.csv"
        archive_path = data_folder / "epa" / file_names[csv_name]
        print(f"Loading {archive_path.name}...", flush=True)
        hourly_parts.append(read_epa_hourly_zip(archive_path))

    hourly_epa = pd.concat(hourly_parts, ignore_index=True)

    # Follow main.py's default feature and nearest-sensor selection.
    feature = "pm2.5_atm"
    print("Selecting the reference-neighbor sensor...", flush=True)
    overlap = hourly_overlap_summary(
        dataset, hourly_epa, feature=feature
    )

    validator = AQIValidator(
        dataset=dataset,
        reference_daily=reference_daily,
        sensor_id=overlap["sensor_id"],
        feature=feature,
        sample_duration="24-HR BLK AVG",
        pollutant_standard="PM25 24-hour 2012",
        event_type=None,
    )

    # Verify composition: the validator contains this exact dataset object.
    assert validator.dataset is dataset
    print(validator, flush=True)
    print("Composition verified: the dataset instance is retained.", flush=True)

    daily = validator.prepare_daily(hourly_epa)
    comparison = validator.compare()

    print(f"Daily rows prepared: {len(daily)}")
    print(f"Comparison rows retained: {len(comparison)}")

    valid_pairs = comparison[
        ["purpleair_daily_mean", "epa_reference_mean"]
    ].notna().all(axis=1)

    print(f"Available PurpleAir/reference concentration pairs: {valid_pairs.sum()}")
    print(f"AQI breakpoint version: {validator.aqi_version}")
    print("Timestamp status: provisional")

    columns = [
        "sensor_id",
        "reference_site_id",
        "purpleair_daily_mean",
        "epa_reference_mean",
        "purpleair_aqi_2024",
        "epa_reported_aqi",
    ]

    if valid_pairs.any():
        print(comparison.loc[valid_pairs, columns].head().to_string())
    else:
        print(
            "No valid daily concentration pairs under the selected settings. "
            "Reference selection and coverage need inspection."
        )

    # None means missing Event Type, matching main.py's omitted argument.
    # Report the available labels so an empty selection is identifiable.
    print(
        "Available reference Event Type labels:",
        reference_daily["Event Type"].value_counts(dropna=False).to_dict(),
    )


if __name__ == "__main__":
    main()