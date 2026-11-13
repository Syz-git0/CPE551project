# EPA 2022 datasets

Updated 2026-11-12 for Group 21 using the five-file list supplied by Christina Bennett.

The original ZIP files in `data/EPA2022/` are the canonical copies of the group's 2022 daily EPA datasets. They were downloaded from the [EPA AirData download page](https://aqs.epa.gov/aqsweb/airdata/download_files.html). Keep these files as ZIPs: no extraction, splitting or additional compression is needed. The descriptive attachment names in the group message map to the official filenames below.

## Read directly from ZIP

Run from the project root with the project dependencies installed:

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path("code").resolve()))
from airquality import read_epa_daily_zip

folder = Path("data/EPA2022")
sf_aqi = read_epa_daily_zip(folder / "daily_aqi_by_county_2022.zip")
sf_pm25 = read_epa_daily_zip(folder / "daily_88101_2022.zip")
print("San Francisco AQI rows:", len(sf_aqi))
print("San Francisco PM2.5 rows:", len(sf_pm25))

# Keep all California counties instead of only San Francisco.
california_pm25 = read_epa_daily_zip(
    folder / "daily_88101_2022.zip", county_code=None,
)
```

The loader in `code/airquality/epa_daily.py` reads and filters 100,000 rows at a time. It decompresses in memory and does not write CSV copies to disk. State, county, site, parameter and instrument codes stay as strings. Selected date columns become pandas datetimes without a time zone; `AQI`, `Arithmetic Mean`, `Latitude` and `Longitude` become numeric when present. Other columns retain their source values. Invalid selected dates or measurement values raise `SchemaError`; blank numeric values remain missing. No matching records returns an empty table.

Use `state_code=None, county_code=None` to keep nationwide records, or set a different county explicitly. Loading nationwide data retains the full result in memory, even though reading is chunked. Run `python code/main.py` to load PurpleAir and summarize all five EPA files for San Francisco County. No archive is needed for this command.

## Coverage and interpretation

All five files contain nationwide daily records for 2022, not prefiltered San Francisco data. The loader selects California state code `06` and county code `075` by default.

The row counts are listed in Appendix B. County AQI has 364 San Francisco records and 88101 has 725; the other three files have no San Francisco County records.

The last three files cannot supply direct San Francisco County observations in this snapshot. Any use of nearby counties requires a separate geographic selection decision. Row counts are not counts of unique observation days.

County AQI uses `Date` and the unusually capitalized column `county Name`. Pollutant files use `Date Local`, `Arithmetic Mean`, `Sample Duration`, `Parameter Code` and `Units of Measure`. These are daily summary files even when a row's `Sample Duration` says `1 HOUR`. They do not provide the original hourly time series. A site and date can have multiple rows for different instruments, standards, durations or event treatments; retain those distinctions until preprocessing defines a selection rule. Speciation includes multiple parameter codes and units, so select the desired constituent before comparing concentrations.

The current `AirQualityDataset.from_epa_hourly_csv()` requires hourly columns such as `Date GMT`, `Time GMT` and `Sample Measurement`. Use `read_epa_daily_zip()` for these daily ZIPs. Align daily data with PurpleAir only after defining a common daily aggregation and local-date convention; do not invent UTC hours from `Date Local`.

The earlier hourly CSV and its source manifest were moved to `data/archive/epa_hourly/`. This directory is a local archive excluded from Git, and the default program does not read it. The legacy hourly loader remains available for an explicit archive path. Two historical integration tests skip when the archive is absent. The five ZIPs in `data/EPA2022/` define the group's current daily EPA source files.
## Appendix A. Files

Sizes use decimal MB (1 MB = 1,000,000 bytes). Exact sizes, source URLs, SHA-256 checksums, row counts, date ranges and columns are recorded in [`manifest.json`](../data/EPA2022/manifest.json).

| Group dataset | Official ZIP filename | ZIP MB | Contained CSV MB |
|---|---|---:|---:|
| AQI by County | `daily_aqi_by_county_2022.zip` | 1.604 | 26.245 |
| PM2.5 FRM/FEM Mass (88101) | `daily_88101_2022.zip` | 9.687 | 322.211 |
| PM2.5 non FRM/FEM Mass (88502) | `daily_88502_2022.zip` | 2.236 | 74.311 |
| PM2.5 Speciation | `daily_SPEC_2022.zip` | 15.778 | 699.899 |
| PMc Mass (86101) | `daily_86101_2022.zip` | 0.635 | 18.805 |

Each ZIP contains one CSV with the same basename. The actual ZIP sizes match the approximate sizes in the group update. These are downloads from EPA, not copies of the Slack attachments; the checksums identify this local snapshot. The five ZIPs total about 29.94 MB. Git ignore rules allow these five archives and exclude extracted CSV copies.

## Appendix B. Row counts

| Dataset | Nationwide rows | San Francisco County rows |
|---|---:|---:|
| County AQI | 324,751 | 364 |
| 88101 | 863,466 | 725 |
| 88502 | 200,002 | 0 |
| SPEC | 1,946,625 | 0 |
| 86101 | 54,417 | 0 |
