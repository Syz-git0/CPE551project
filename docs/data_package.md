# Reproducible real-data package

Group 21 · Shengyong Zhang · 2026-11-24

The grader can run this project using the committed source inputs. No private
download token, live API request, manual ZIP extraction or ignored historical
archive is required for the data pipeline. `data/source_manifest.json` records
the exact file sizes and SHA-256 digests of all eleven packaged input files.
Run `python code/run_study.py check-data` before reproducing a result. This check fails
when the snapshot changes; it never silently updates the expected hashes.

## PurpleAirSF

Source: PurpleAir. The processed hourly dataset comes from the authors'
[PurpleAirSF repository](https://github.com/JingweiZuo/PurpleAirSF) and its
[download folder](https://drive.google.com/drive/folders/1K-o1KhbM0fGARt40v2zrOO1jcqqATh-d?usp=sharing).
The associated paper is Zuo et al.,
[*Unleashing Realistic Air Quality Forecasting*](https://arxiv.org/abs/2306.13948).

The package contains all 112 supplied sensors, all 13,633 hourly positions and
all 19 channels. `data.npz` stores the original float64 array under key `data`;
`IDs.json` and `sensor_loc.csv` specify the sensor axis and coordinates. There
is no additional geographic, temporal or concentration-based extraction from
this supplied array. Lossless compression is reproducible with
`np.savez_compressed("data.npz", data=np.load("data.npy"))`; the earlier array
comparison included matching NaNs. The loader accepts the original NPY as a
fallback. Hashes refer to the supplied NPZ bytes; recompression need not produce
an identical ZIP container even when its array is identical.

The assumed hourly UTC range is 2021-10-01 00:00 through 2023-04-22 00:00,
inclusive. Original timestamps are absent. The origin, continuity and hour-label
convention remain unconfirmed, so calendar splits, daily means, EPA alignment
and forecast/event results are all provisional. File names and dimensions
identify the supplied array; source figure captions disagree about station
counts. See [the detailed channel/unit record](purpleair_data.md).

The source repository displayed no dataset LICENSE in the check on 2026-11-24.
Availability for download does not establish unrestricted redistribution.
PurpleAir's current [research guide](https://www.purpleair.com/research/quick-guide)
requires attribution and describes restrictions on resale and depositing data
or derived datasets in public repositories. Whether those current terms apply
to this older third-party processed snapshot remains unconfirmed. The course
snapshot is retained for grader reproduction; this project does not grant a
new data license or establish permission for public redistribution.

## EPA AirData

The official source is [EPA AirData pre-generated files](https://aqs.epa.gov/aqsweb/airdata/download_files.html).
The five daily ZIPs are the supplied nationwide 2022 source files. Their
original download names are `daily_aqi_by_county_2022.zip`,
`daily_88101_2022.zip`, `daily_88502_2022.zip`, `daily_SPEC_2022.zip` and
`daily_86101_2022.zip`. Each is downloadable by appending that name to
`https://aqs.epa.gov/aqsweb/airdata/`. Preserve EPA attribution and source quality
notices; public availability is not a guarantee of measurement accuracy.
Current upstream files may be revised. Reproduction of this snapshot uses the
committed hashes rather than assuming that a new download is identical.

The three hourly ZIPs are Christina's San Francisco subsets of official
`hourly_88101_2021.zip`, `hourly_88101_2022.zip` and `hourly_88101_2023.zip`.
The extraction selects `State Code == "06" AND County Code == "075"`, retains
every matching row and all 24 original columns, and writes one CSV/ZIP per
year. It does not average, resample, interpolate or remove quality flags.
Reproduce it with the packaged
[extraction notebook](../data/epa/EPA_SF_Hourly_Extraction.ipynb) and the original
nationwide hourly files. The supplied subsets are sufficient for normal runs.
Exact archive/member names and extraction sizes remain in Christina's
[manifest](../data/epa/data_manifest.md) and
[inventory](../epa_inventory/epa_source_inventory.md).

The hourly subsets contain 8,484, 8,626 and 7,842 rows for 2021, 2022 and 2023.
Their actual UTC ranges extend from 2021-01-01 08:00 to 2024-01-01 07:00 over
the three files. EPA local-standard-hour labels retain the UTC-08 relationship
documented in the source date/time columns. Daily reference labels remain local
dates. The comparison selects site `06-075-0005`, parameter `88101`, POC `3`;
the daily stream additionally selects `24-HR BLK AVG`, `PM25 24-hour 2012`, and
blank event treatment. These are one monitor stream, not county-wide exposure.

## Processing and exported results

The NumPy, JSON, CSV and ZIP readers preserve original observations. Cleaning
accepts finite, nonnegative PM concentrations and excludes qualified EPA
readings; raw readings and validity flags remain in the alignment output.
Humidity must be 0–100 percent, temperature at least -459.67 degF, and pressure
positive in millibar. These are basic checks, not a trained outlier filter.
Finite positive spikes remain. Different PM channels, units, corrections,
averaging intervals and timestamps are not silently substituted.

Run `python code/main.py --output outputs/prepared_data` to save the complete
hourly alignment, daily means and daily reference comparison. Each CSV has a
JSON sidecar with its row count, columns, checksum, units, window rules and
provisional timestamp attributes. Missing values remain blank numeric cells.
The default snapshot produces 13,229 shared timestamps, 12,430 eligible hourly
pairs and 350 complete daily comparison pairs among 361 reference dates.

Forecast fitting uses all sensors during January–August 2022. Validation and
final reporting use sensor `147831` in September–October and November–December,
respectively. The common hourly schedule removes the last six origins of each
split, retaining 1,458 candidate origins per horizon in validation and test.
These are deterministic time/target restrictions, not event-based selection.
The 48-hour replay is only a queue integration demonstration; final scores use
the full eligible holdout schedule. All observed event episodes are built
before forecast availability filtering. Full daily future windows must lie
inside a split. See [reproduction instructions](reproduction.md).
