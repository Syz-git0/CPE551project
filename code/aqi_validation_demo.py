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
from airquality.reference_agreement import export_reference_agreement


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
    agreement_folder = (
        Path(__file__).resolve().parents[1] / "daily_reference_results"
    )
    export_reference_agreement(validator, agreement_folder)
    print("\nParticulate classes consumed by the pipeline:")
    print(validator.particulate_audit.to_string(index=False))

    particulate_output = (
        Path(__file__).resolve().parents[1]
        / "outputs" / "aqi_validation"
    )
    particulate_output.mkdir(parents=True, exist_ok=True)
    validator.particulate_audit.to_csv(
        particulate_output / "particulate_class_usage.csv",
        index=False,
    )

    # Display the actual preprocessing outputs consumed by the validator.
    required_columns = [
        "purpleair_valid_hours",
        "purpleair_daily_mean",
        "purpleair_aqi_2024",
        "epa_valid_hours",
        "epa_daily_mean",
        "epa_aqi_2024",
    ]

    missing_columns = set(required_columns).difference(daily.columns)
    if missing_columns:
        raise ValueError(
            f"Daily preprocessing output is missing: {sorted(missing_columns)}"
        )

    if daily.attrs.get("aqi_version") != validator.aqi_version:
        raise ValueError("Preprocessing and validator AQI versions differ.")

    print("\nActual concentration/AQI integration results:")
    print(f"Sensor: {validator.sensor_id}")
    print(f"PurpleAir feature: {validator.feature}")
    print("Daily period: fixed UTC-08 local-standard day")
    print(f"Required valid hours: {validator.min_valid_hours}")
    print(f"AQI version: {validator.aqi_version}")
    print("PurpleAir timestamp status: provisional")

    for source in ("purpleair", "epa"):
        mean_column = f"{source}_daily_mean"
        aqi_column = f"{source}_aqi_2024"
        count_column = f"{source}_valid_hours"
        eligible = daily[mean_column].notna()

        if not eligible.any():
            raise ValueError(
                f"No eligible {source} daily averages are available "
                "under the selected completeness policy."
            )

        if not daily.loc[eligible, count_column].eq(24).all():
            raise ValueError(
                f"{source} contains a daily mean without 24 valid hours."
            )

        if daily.loc[eligible, aqi_column].isna().any():
            raise ValueError(
                f"{source} contains an eligible mean without a derived AQI."
            )

        print(f"\n{source}: {int(eligible.sum())} eligible daily averages")
        print(
            daily.loc[
                eligible, [count_column, mean_column, aqi_column]
            ].head().to_string()
        )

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

    # Finalize daily comparisons using one common AQI breakpoint convention.
    import numpy as np
    from airquality.aqi import (
        AQI_BREAKPOINT_VERSION,
        convert_pm25_to_aqi,
    )

    records = comparison.copy(deep=True)

    # The existing validator selects the reference site, instrument,
    # parameter, sample duration, pollutant standard, and event treatment.
    if validator.sample_duration not in {"24-HR BLK AVG", "24 HOUR"}:
        raise ValueError("Daily comparisons require a 24-hour reference period.")

    if validator.min_valid_hours != 24:
        raise ValueError("These comparisons require 24 valid target hours.")

    if daily.attrs.get("aqi_version") != AQI_BREAKPOINT_VERSION:
        raise ValueError("Daily preprocessing uses a different AQI version.")

    dates = pd.DatetimeIndex(records.index)
    if (
        dates.tz is not None
        or dates.has_duplicates
        or dates.isna().any()
        or not dates.equals(dates.normalize())
    ):
        raise ValueError("Comparison dates must be unique local calendar dates.")

    target_mean = pd.to_numeric(
        records["purpleair_daily_mean"], errors="coerce"
    )
    reference_mean = pd.to_numeric(
        records["epa_reference_mean"], errors="coerce"
    )

    target_valid = (
        np.isfinite(target_mean)
        & target_mean.ge(0)
        & records["purpleair_valid_hours"].eq(24)
    )
    reference_valid = (
        np.isfinite(reference_mean) & reference_mean.ge(0)
    )

    # Recalculate both sub-indices using the same project function/version.
    # Do not assume the source-reported AQI used a particular breakpoint set.
        # Convert only eligible daily concentration averages using map().
    # Preserve each date so missing days cannot shift the comparisons.
    records["purpleair_aqi_2024"] = pd.Series(
        list(
            map(
                convert_pm25_to_aqi,
                target_mean.loc[target_valid].tolist(),
            )
        ),
        index=records.index[target_valid],
        dtype="Int64",
    ).reindex(records.index)

    records["epa_reference_aqi_2024"] = pd.Series(
        list(
            map(
                convert_pm25_to_aqi,
                reference_mean.loc[reference_valid].tolist(),
            )
        ),
        index=records.index[reference_valid],
        dtype="Int64",
    ).reindex(records.index)

    print(
        f"\nmap() converted {int(target_valid.sum())} eligible PurpleAir "
        f"daily averages and {int(reference_valid.sum())} eligible EPA "
        "daily reference averages into PM2.5 AQI sub-indices."
    )

    records["comparison_valid"] = target_valid & reference_valid
    records["comparison_status"] = np.where(
        records["comparison_valid"],
        "eligible_provisional",
        "unavailable",
    )
    records["status_reason"] = np.select(
        [
            ~target_valid,
            ~reference_valid,
        ],
        [
            "Target day lacks 24 valid concentrations",
            "No valid compatible daily reference concentration",
        ],
        default="Matched under the provisional PurpleAir timeline",
    )

    # Record the exact daily period and original source unit labels.
    records["period_start_utc"] = (
        dates.tz_localize("UTC")
        - pd.Timedelta(hours=validator.local_standard_offset_hours)
    )
    records["period_end_utc_exclusive"] = (
        records["period_start_utc"] + pd.Timedelta(hours=24)
    )
    records["purpleair_source_units"] = dataset.units[feature]
    records["epa_source_units"] = "Micrograms/cubic meter (LC)"
    records["comparison_concentration_units"] = "ug/m3"
    records["aqi_version"] = AQI_BREAKPOINT_VERSION
    records["reference_aqi_basis"] = (
        "Recalculated from EPA daily concentration using project breakpoints"
    )
    records["epa_reported_aqi_basis"] = "Not independently established"
    records["comparison_scope"] = (
        "Provisional, uncorrected PurpleAir sensor versus EPA reference station"
    )

    # Differences use matched daily concentrations and common-version AQI.
    records["concentration_difference"] = (
        target_mean - reference_mean
    ).where(records["comparison_valid"])
    records["pm25_aqi_difference_2024"] = (
        records["purpleair_aqi_2024"]
        - records["epa_reference_aqi_2024"]
    ).where(records["comparison_valid"])

    # Load county AQI separately. It is context, not the PM2.5 reference.
    county = read_epa_daily_zip(
        data_folder / "epa" / file_names["daily_aqi_by_county_2022.csv"]
    ).copy()

    county = county.loc[
        pd.to_numeric(county["State Code"], errors="coerce").eq(6)
        & pd.to_numeric(county["County Code"], errors="coerce").eq(75)
    ].copy()

    county_dates = pd.to_datetime(county["Date"], errors="raise")
    if (
        county_dates.dt.tz is not None
        or county_dates.isna().any()
        or county_dates.duplicated().any()
        or not county_dates.equals(county_dates.dt.normalize())
    ):
        raise ValueError("County context requires unique local calendar dates.")

    county.index = pd.DatetimeIndex(county_dates, name="local_date")
    county_context = county[
        ["AQI", "Category", "Defining Parameter", "Defining Site"]
    ].rename(columns={
        "AQI": "county_aqi",
        "Category": "county_aqi_category",
        "Defining Parameter": "county_defining_parameter",
        "Defining Site": "county_defining_site",
    })
    county_context["county_aqi_role"] = "context_only"

    records = records.join(county_context, how="left")
    records["county_context_available"] = records["county_aqi"].notna()

    eligible_records = records.loc[records["comparison_valid"]].copy()
    if eligible_records.empty:
        raise ValueError("No eligible daily comparison records were produced.")

    output_folder = (
        Path(__file__).resolve().parents[1] / "outputs" / "aqi_validation"
    )
    output_folder.mkdir(parents=True, exist_ok=True)

    records.to_csv(
        output_folder / "all_daily_comparisons.csv",
        index_label="local_date",
    )
    eligible_records.to_csv(
        output_folder / "valid_daily_comparisons.csv",
        index_label="local_date",
    )
    county_context.to_csv(
        output_folder / "county_aqi_context.csv",
        index_label="local_date",
    )

    print("\nDaily comparison records exported:")
    print(f"Eligible provisional comparisons: {len(eligible_records)}")
    print(f"Unavailable comparison days: {len(records) - len(eligible_records)}")
    print(f"County context dates: {len(county_context)}")
    print(f"Output folder: {output_folder}")
    print(
        eligible_records[
            [
                "sensor_id",
                "reference_site_id",
                "reference_poc",
                "purpleair_daily_mean",
                "epa_reference_mean",
                "purpleair_aqi_2024",
                "epa_reference_aqi_2024",
                "county_aqi",
                "county_aqi_role",
            ]
        ].head().to_string()
    )
def run_cli():
    """Run validation and report invalid inputs without a raw traceback."""
    import sys

    try:
        main()
    except (TypeError, ValueError) as error:
        # Report the actual problem and return a failure exit status.
        print(
            f"AQI validation error ({type(error).__name__}): {error}",
            file=sys.stderr,
        )
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())