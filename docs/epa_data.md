# EPA data loading

Updated 2026-11-13 for Group 21.

Christina maintains the [source inventory](../epa_inventory/epa_source_inventory.md) and [data manifest](../data/epa/data_manifest.md). The inventory documents eleven entries: eight original sources and three derived San Francisco hourly subsets. The repository supplies eight ZIPs under `data/epa/`: five original 2022 daily files and three SF hourly subsets for 2021–2023.

## Run the loader

After pulling the latest repository and installing `requirements.txt`, run from the project root:

```bash
python code/main.py
```

No manual extraction, private OneDrive session or nationwide hourly download is required. The optional command `python code/sync_epa.py` validates the packaged ZIP/internal CSV filename pairs without downloading, copying or extracting files. If a packaged file is missing, pull the latest repository instead of fetching a national archive as a substitute.

The loader reads filename pairs from section 1 of `epa_inventory/epa_source_inventory.md`, selects the daily archives and hourly names ending in `_sf.csv`, and resolves them under `data/epa/`. The three national hourly entries document provenance and are excluded from default loading to prevent counting their SF observations twice.

## Daily and hourly tables

In a script under `code/`:

```python
from pathlib import Path
from airquality import read_epa_file_names, read_epa_daily_zip, read_epa_hourly_zip

folder = Path("data/epa")
files = read_epa_file_names()
daily = read_epa_daily_zip(folder / files["daily_88101_2022.csv"])
hourly = read_epa_hourly_zip(folder / files["hourly_88101_2022_sf.csv"])
```

Both readers filter in chunks and default to California `06`, San Francisco County `075`. Codes preserve leading zeros. Selected measurements and coordinates become numeric. Empty geographic selections return an empty table rather than invented observations.

The daily reader retains source columns and local-standard dates in `Date` or `Date Local`. Different sample durations, pollutant standards, event treatments and speciation parameters remain separate. The hourly reader preserves all source columns and adds timezone-aware `utc` from `Date GMT` and `Time GMT`. It preserves observation times, instrument POC and method fields without averaging or resampling.

The supplied SF hourly rows are 8,484 for 2021, 8,626 for 2022 and 7,842 for 2023. They identify site `06-075-0005`, parameter `88101`, POC `3`. Their timestamp range and populated time fields do not imply uninterrupted hourly coverage. The national sources also contain off-hour observations; the general hourly reader preserves those timestamps when reading a national file explicitly.

Daily county AQI has 364 SF records and daily 88101 has 725. The supplied daily 88502, SPEC and 86101 files have no SF County records in this snapshot. County AQI can be defined by pollutants other than PM2.5; it is not automatically a daily PM2.5 sub-index.

## Hourly and daily preprocessing

`code/airquality/preprocessing.py` provides `prepare_epa_hourly`, `prepare_hourly_comparison`, `daily_concentrations`, `compare_daily_pm25` and `hourly_overlap_summary`. The default `python code/main.py` runs this path after loading all eight ZIPs.

Hourly comparisons select EPA site `06-075-0005`, parameter `88101`, POC `3` and one explicitly identified PurpleAir sensor and PM2.5 feature. UTC timestamps pair observations. Raw hourly values and short-term spikes remain available in `purpleair_raw` and `epa_raw`. Finite nonnegative observations form the initial validity policy, and EPA observations carrying a qualifier are conservatively flagged and excluded from valid concentration summaries. Off-hour records and duplicate timestamps require an explicit selection/alignment rule. The supplied SF data uses exact hourly boundaries.

The default demonstration uses `pm2.5_atm` and the closest sensor, currently `147831`. Change these using `python code/main.py --feature pm2.5_cf_1 --sensor-id 147831`, or pass them directly to `prepare_hourly_comparison`. This selection is illustrative while measurement equivalence, calibration and PurpleAir's clock origin are being evaluated.

Daily summaries use fixed UTC-08 local-standard days throughout the year, matching the SF source fields. The default requires 24 finite nonnegative valid hourly observations, and outputs valid-hour counts even when a mean is unavailable. Missing entire days remain visible. A caller can set `min_valid_hours` explicitly. Christina's `calculate_window_average` computes each accepted concentration mean and `convert_pm25_to_aqi` converts it, with the 2024 breakpoint version in the result metadata. See [AQI conventions](aqi_conventions.md).

`compare_daily_pm25` requires selection of a duration and pollutant standard, with site, POC and event type. It preserves distinct source summaries and rejects unresolved duplicate dates. The example selects `24-HR BLK AVG`, `PM25 24-hour 2012` and a blank event type. Negative or nonfinite daily reference means remain in a raw-reference column with a validity flag. Historical reported AQI is retained with its calculation basis marked unverified. Comparisons report concentration differences alongside labelled derived AQI.

The current-file overlap is 13,229 shared timestamps. Applying the initial EPA validity rules leaves 12,441 EPA hours, and the default nearest-sensor pairing has 12,430 valid hourly pairs. The daily example has 361 selected 2022 EPA reference dates and 350 valid PurpleAir/reference daily pairs. Details of the independent clock diagnostic are in [the PurpleAir time notes](purpleair_data.md#4-time-assumptions-and-current-overlap-check).

BAAQMD/CARB pages supply reference context in Christina's manifest. Additional BAAQMD observations can be integrated when a specific dataset is supplied. Preserve the underlying monitor identity when using related EPA and BAAQMD records.

## Local archives

Earlier national hourly downloads remain locally under `data/archive/epa_nationwide/`. The older extracted hourly CSV remains under `data/archive/epa_hourly/`, and the old download manifest remains under `data/archive/epa_2022_duplicate_uploads/`. These are ignored by Git and are not needed by the default program. The original national ZIPs and the supplied SF subsets have distinct roles.
