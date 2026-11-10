# Data Format

Shengyong Zhang · Group 21 · 2026-11-10 · v1

Both PurpleAir and EPA data use `AirQualityDataset`. This document explains how to load and use the data. The attribute reference is in [Appendix A](#appendix-a-dataset-attributes).

## Data layout

`values` is a three-dimensional array with shape `(sensors, hours, features)`, written as `(N, L, F)`.

Sensor IDs and coordinates follow the first axis, timestamps follow the second, and feature names follow the third. Each feature has a unit label, and `source` identifies the dataset. Keeping these in the same order lets other modules find the right sensor, time and feature without reading the original files again.

## Time, missing values and units

Both loaders create hourly timestamps. EPA uses `Date GMT` and `Time GMT`, not `Date Local`.

The PurpleAir files have no timestamps. We currently assume hourly steps from **2021-10-01 00:00 UTC** to **2023-04-22 00:00 UTC**. An earlier comparison with EPA supports this choice, but the dataset authors have not confirmed it. See the [time assumptions](purpleair_data.md#4-time-assumptions) for details and limits.

Missing values use `numpy.nan`. The loaders do not interpolate, smooth or remove outliers. EPA records at the same site and hour, including different POC instruments, are averaged. Hours without records become `NaN`. PurpleAir outliers, such as humidity of -233, are left for the Week 2 `preprocessing.py` module.

Units keep their original labels. PurpleAir uses `ug/m3` for PM, `degF` for temperature, `percent` for humidity and `millibar` for pressure. EPA uses `Micrograms/cubic meter (LC)`. Features with units still to be confirmed use `source-defined`; see the [feature reference](purpleair_data.md#appendix-b-feature-reference).

PurpleAir `pm2.5_alt`, `pm2.5_atm` and `pm2.5_cf_1` use different measurement definitions from EPA. We still need to choose a feature for comparison or correction and explain that choice.

## Loading data

Use `AirQualityDataset.from_purpleair(folder)` to read PurpleAir data. The repository provides `data.npz`, `IDs.json` and `sensor_loc.csv` in `data/PurpleAirSF-1H/`. The loader reads the array named `data` directly from `data.npz`, so no manual extraction is needed.

The compressed file is a lossless copy of the original `data.npy`, with the same values, NaNs, feature order and shape. The loader also accepts a local `data.npy` when `data.npz` is absent. If both files are present, it uses `data.npz`. The original `data.npy` and the optional `map.html` are excluded from Git.

For EPA, use `AirQualityDataset.from_epa_hourly_csv(path)`. It reads an hourly CSV and accepts only parameter `88101` and the EPA unit described above.

The local EPA file, `data/epa_sf_hourly_88101_2021-2023.csv`, has 24,952 rows filtered to San Francisco site `06-075-0005`. The loader itself does not filter by city, so check the coverage when using another file.

After activating the project environment and installing the dependencies in `requirements.txt`, run `python code/airquality/dataset.py` from the project root to load both local datasets and print a summary. Run `python -m pytest` from the same folder to check the tests.

Once loaded, `shape` gives the array dimensions, `series(sensor_id, feature)` returns one time series, `metadata()` gives the ID and coordinate table, and `missing_fraction()` gives the NaN fraction. `feature_index()` and `sensor_index()` return positions and raise `KeyError` for unknown names or IDs.

## Input checks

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
