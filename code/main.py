"""Load packaged data and show comparisons."""

from pathlib import Path
import argparse

import pandas as pd

from airquality import (
    AirQualityDataset, read_epa_daily_zip, read_epa_file_names, read_epa_hourly_zip, rolling_replay,
)
from airquality.preprocessing import (
    compare_daily_pm25, daily_concentrations, hourly_overlap_summary, prepare_hourly_comparison,
)


def load_project_data(data_folder: Path | None = None) -> tuple[AirQualityDataset, pd.DataFrame, pd.DataFrame]:
    """Load packaged project data."""
    if data_folder is None:
        data_folder = Path(__file__).resolve().parents[1] / "data"
    purpleair = AirQualityDataset.from_purpleair(data_folder / "PurpleAirSF-1H")
    print(purpleair)
    print("EPA records for San Francisco County (06-075):", flush=True)
    hourly_parts = []
    daily_reference = None
    for csv_name, archive_name in read_epa_file_names().items():
        path = data_folder / "epa" / archive_name
        if not path.is_file():
            raise FileNotFoundError(f"Missing {path.name}; pull the latest repository data/epa/ files")
        print(f"Reading {archive_name} ...", flush=True)
        if csv_name.startswith("hourly_"):
            frame = read_epa_hourly_zip(path)
            hourly_parts.append(frame)
            date_column = "utc"
        else:
            frame = read_epa_daily_zip(path)
            if csv_name == "daily_88101_2022.csv":
                daily_reference = frame
            date_column = "Date" if "Date" in frame.columns else "Date Local"
        if frame.empty:
            print("  No records for this county", flush=True)
        else:
            first_time = frame[date_column].min()
            last_time = frame[date_column].max()
            print(f"  {len(frame)} rows, {first_time} .. {last_time}", flush=True)
    hourly_epa = pd.concat(hourly_parts, ignore_index=True)
    return purpleair, hourly_epa, daily_reference


def main() -> None:
    """Show provisional comparisons and replay."""
    parser = argparse.ArgumentParser(description="Load and compare the supplied air quality observations")
    parser.add_argument("--feature", choices=["pm2.5_atm", "pm2.5_alt", "pm2.5_cf_1"], default="pm2.5_atm")
    parser.add_argument("--sensor-id", help="PurpleAir sensor ID, defaulting to the closest sensor")
    parser.add_argument("--output", type=Path, default=Path("outputs/prepared_data"),
                        help="Directory for cleaned CSV tables and metadata sidecars")
    args = parser.parse_args()
    purpleair, hourly_epa, daily_reference = load_project_data()
    overlap = hourly_overlap_summary(purpleair, hourly_epa, feature=args.feature)
    sensor_id = args.sensor_id or overlap["sensor_id"]
    hourly = prepare_hourly_comparison(purpleair, hourly_epa, sensor_id=sensor_id, feature=args.feature)
    daily = daily_concentrations(hourly)
    comparison = compare_daily_pm25(
        daily, daily_reference, sample_duration="24-HR BLK AVG",
        pollutant_standard="PM25 24-hour 2012",
    )
    from airquality.data_io import export_prepared_tables
    export_prepared_tables(hourly, daily, comparison, args.output)
    print(f"Saved cleaned tables and metadata to {args.output}")
    print(f"Provisional overlap with current SF ZIPs: {overlap['overlapping_epa_timestamps']} timestamps")
    print(f"EPA finite nonnegative unqualified hours in this interval: {overlap['epa_valid_hours']}")
    correlations = overlap["correlations_by_epa_shift_hours"]
    best_shift = max(correlations, key=correlations.get)
    print(f"Clock diagnostic using nearby sensor medians: r at zero shift = {correlations[0]:.4f}, best EPA shift = {best_shift} h")
    print(f"PurpleAir feature: {args.feature}, sensor: {sensor_id}, valid hourly pairs: {int(hourly['paired_valid'].sum())}")
    print(f"Daily comparison policy: UTC-08 standard days, 24 valid hours, reference 24-HR BLK AVG / PM25 24-hour 2012")
    complete_pairs = comparison[["purpleair_daily_mean", "epa_reference_mean"]].notna().all(axis=1).sum()
    print(f"Selected 2022 EPA reference dates: {len(comparison)}, complete PurpleAir/reference pairs: {complete_pairs}")
    print("Derived AQI uses Christina's 2024 breakpoint functions. PurpleAir timestamps remain provisional.")
    print("Historical replay: trailing 6-hour queue, first 8 observations")
    for step in rolling_replay(hourly.iloc[:8], window_hours=6):
        expired = ", ".join(str(time) for time in step.expired_timestamps) or "none"
        print(f"  Entered {step.timestamp}; queued {len(step.observations)}; expired {expired}")


if __name__ == "__main__":
    main()
