# Data Format

Shengyong Zhang · Group 21 · 2026-11-13 · v3

PurpleAir uses `AirQualityDataset`. The eight EPA ZIPs in Christina's [source inventory](../epa_inventory/epa_source_inventory.md) are read as DataFrames using `read_epa_daily_zip()` or `read_epa_hourly_zip()`. The small-table EPA loader remains available for the earlier extracted hourly subset. The `AirQualityDataset` attribute reference is in [Appendix A](#appendix-a-dataset-attributes).

The repository supplies eight ZIPs under `data/epa/`: five original daily files and three SF hourly subsets. The inventory also documents the three nationwide hourly sources, which are excluded from default loading. The optional `python code/sync_epa.py` validates supplied filenames without downloading files. Both ZIP readers filter in chunks and default to California `06` and San Francisco County `075`. See [EPA loading examples](epa_data.md).

## Data layout

`values` is a three-dimensional array with shape `(sensors, hours, features)`, written as `(N, L, F)`.

Sensor IDs and coordinates follow the first axis, timestamps follow the second, and feature names follow the third. Each feature has a unit label, and `source` identifies the dataset. Keeping these in the same order lets other modules find the right sensor, time and feature without reading the original files again.

## Time, missing values and units

The PurpleAir loader creates hourly UTC timestamps. The EPA hourly ZIP reader adds `utc` from `Date GMT` and `Time GMT`, preserving the exact observation time, including minutes other than `:00`. The daily reader keeps `Date` or `Date Local` without a time zone, retaining its local-standard-date meaning. Neither ZIP reader resamples, averages instruments or aligns records with PurpleAir.

The PurpleAir files have no timestamps. We currently assume hourly steps from **2021-10-01 00:00 UTC** to **2023-04-22 00:00 UTC**. An earlier comparison with EPA supports this choice, but the dataset authors have not confirmed it. See the [time assumptions](purpleair_data.md#4-time-assumptions-and-current-overlap-check) for details and limits.

Missing values stay missing. The loaders do not interpolate, smooth or remove outliers. The EPA ZIP readers retain POC, parameter, standard and method fields so preprocessing can decide which records are comparable. Only the small-table `AirQualityDataset.from_epa_hourly_csv()` method averages records at identical site timestamps and fills missing hourly positions with `NaN`. PurpleAir outliers, such as humidity of -233, are left for the Week 2 `preprocessing.py` module.

Units keep their original labels. PurpleAir uses `ug/m3` for PM, `degF` for temperature, `percent` for humidity and `millibar` for pressure. EPA uses `Micrograms/cubic meter (LC)`. Features with units still to be confirmed use `source-defined`; see the [feature reference](purpleair_data.md#appendix-b-feature-reference).

PurpleAir `pm2.5_alt`, `pm2.5_atm` and `pm2.5_cf_1` use different measurement definitions from EPA. We still need to choose a feature for comparison or correction and explain that choice.

## Loading data

Use `AirQualityDataset.from_purpleair(folder)` to read PurpleAir data. The repository provides `data.npz`, `IDs.json` and `sensor_loc.csv` in `data/PurpleAirSF-1H/`. The loader reads the array named `data` directly from `data.npz`, so no manual extraction is needed.

The compressed file is a lossless copy of the original `data.npy`, with the same values, NaNs, feature order and shape. The loader also accepts a local `data.npy` when `data.npz` is absent. If both files are present, it uses `data.npz`. The original `data.npy` and the optional `map.html` are excluded from Git.

For current national EPA files, use `read_epa_hourly_zip(path)` or `read_epa_daily_zip(path)`. For the earlier small extracted hourly subset, use `AirQualityDataset.from_epa_hourly_csv(path)`. The small-table method accepts only parameter `88101` and the EPA unit described above. It reads the complete table into memory, so use the chunked reader for national ZIPs. Daily files have a different schema.

The earlier EPA file, `data/archive/epa_hourly/epa_sf_hourly_88101_2021-2023.csv`, has 24,952 rows filtered to San Francisco site `06-075-0005`. It remains a local archive excluded from Git, with its historical source manifest in the same directory. The current inventory documents eight original sources and three SF subsets; the repository supplies five daily ZIPs and the three SF hourly ZIPs. The default program reads the ZIPs directly and does not depend on the extracted subset.

After activating the project environment and installing the dependencies in `requirements.txt`, run `python code/main.py` from the project root to load PurpleAir and summarize all eight EPA ZIPs. Run `python -m pytest` from the same folder to check the tests. Two historical integration tests use the extracted local archive when present and skip when absent; synthetic hourly tests still run.

Once loaded, `shape` gives the array dimensions, `series(sensor_id, feature)` returns one time series, `metadata()` gives the ID and coordinate table, and `missing_fraction()` gives the NaN fraction. `feature_index()` and `sensor_index()` return positions and raise `KeyError` for unknown names or IDs.

## Input checks

For compatible time segments, `left + right` returns a new sorted dataset after checking source, sensors, coordinates, features, units and overlapping values. It aligns sensor/feature order by name and rejects conflicting duplicates. `str(dataset)` reports dimensions, UTC coverage and missing counts. See [addition and replay](replay.md) for the complete contract and [setup](setup.md) for installation and notebook execution.

`SchemaError` extends `ValueError`. It reports mismatched dimensions or counts, duplicate or misaligned IDs, coordinates outside their valid range, missing units, and timestamps that are not UTC or are out of order. The constructor checks time order; the loaders create the hourly spacing.

The PurpleAir loader checks for `IDs.json`, `sensor_loc.csv` and either `data.npz` or `data.npy`. When using `data.npz`, it requires an array named `data`. It also checks required columns and the expected 19 features. The EPA loader checks required columns, empty tables, parameter codes, units, and whether numbers and times can be parsed. File reading and JSON parsing errors may also come directly from the underlying libraries.

## Appendix A. Dataset attributes

| Attribute | Type or shape | Contents |
|---|---|---|
| `values` | `float64` array, `(N, L, F)` | Readings, with `NaN` for missing values |
| `sensor_ids` | `list[str]`, length N | Unique IDs, such as `"74927"` for PurpleAir or `"06-075-0005"` for EPA |
| `latitudes`, `longitudes` | Float arrays, `(N,)` | Coordinates from the source files, in degrees |
| `timestamps` | `pandas.DatetimeIndex`, length L | UTC timestamps in increasing order, with no duplicates |
| `feature_names` | `list[str]`, length F | Feature names in the same order as the third array axis |
| `units` | `dict[str, str]` | One unit string per feature |
| `source` | `str` | `PurpleAirSF-1H` or `EPA-88101-hourly` |

## Preprocessing outputs

The default command also runs the first hourly and daily PM2.5 comparison path in `airquality.preprocessing`. `prepare_hourly_comparison` returns a UTC-indexed table with raw values, validity flags, accepted concentrations and a paired-valid indicator for one sensor/feature and one EPA site/POC. `daily_concentrations` produces local-date-indexed means, valid-hour counts and derived AQI using Christina's functions. `compare_daily_pm25` selects a single daily reference stream and returns matched concentrations, differences and source AQI. Results carry the provisional timestamp status, selection details, daily completeness rule and AQI version in DataFrame attributes. See `docs/epa_data.md` for the default policies and parameter choices.
