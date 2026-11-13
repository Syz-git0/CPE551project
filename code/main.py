"""Load the current PurpleAir data and five EPA 2022 daily ZIPs.

Run python code/main.py from the project root. No archived data is required.
"""

from pathlib import Path

from airquality import AirQualityDataset, EPA_DAILY_FILES, read_epa_daily_zip


def main() -> None:
    data_folder = Path(__file__).resolve().parents[1] / "data"
    purpleair = AirQualityDataset.from_purpleair(data_folder / "PurpleAirSF-1H")
    print(purpleair)
    print("EPA 2022 daily records for San Francisco County (06-075):")
    for label, filename in EPA_DAILY_FILES.items():
        frame = read_epa_daily_zip(data_folder / "EPA2022" / filename)
        if frame.empty:
            print(f"  {label}: no records for this county")
        else:
            date_column = "Date" if "Date" in frame.columns else "Date Local"
            first_date = frame[date_column].min().date()
            last_date = frame[date_column].max().date()
            print(f"  {label}: {len(frame)} rows, {first_date} .. {last_date}")


if __name__ == "__main__":
    main()
