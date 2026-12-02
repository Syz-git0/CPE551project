# PurpleAirSF Data Notes

Shengyong Zhang · 2026-11-10 · Week 1

These notes describe our local PurpleAirSF-1H files, features and time assumptions. The files have no timestamps, so the UTC start time still needs confirmation from the dataset authors.

## 1. Data source

We use the hourly version of PurpleAirSF, called `PurpleAirSF-1H`. The paper authors processed historical PurpleAir API data from San Francisco sensors.

The dataset is described by Zuo, Li, Baldo and Hacid in [*Unleashing Realistic Air Quality Forecasting: Introducing the Ready-to-Use PurpleAirSF Dataset*](https://arxiv.org/abs/2306.13948), ACM SIGSPATIAL '23 (DOI: 10.1145/3589132.3625575). Download links and the feature order are in the [PurpleAirSF repository](https://github.com/JingweiZuo/PurpleAirSF).

The earlier check dated 2026-11-10 recorded no LICENSE file in the repository. We use the data for this course project and cite the paper, but reuse permissions still need confirmation. A 2026-11-24 source and restriction check is recorded in [the data package](data_package.md).

## 2. Local files

The repository stores the PurpleAir files in `data/PurpleAirSF-1H/`. The loader reads observations from the array named `data` inside `data.npz`, sensor IDs from `IDs.json` and coordinates from `sensor_loc.csv`. It opens the compressed file directly, so no manual extraction is needed. File sizes and contents are listed in [Appendix A](#appendix-a-local-files).

The compressed `data.npz` is 80,673,658 bytes, about 80.7 MB. It is a lossless copy of the original 232,088,320-byte `data.npy`. A local comparison confirmed that every value, including NaNs, is unchanged. The array still uses `float64` and has 112 sensors, 13,633 hourly positions and 19 features: 29,011,024 values in total. The original `.npy` size consists of a 128-byte header plus `112 × 13633 × 19 × 8` bytes of data.

Only `data.npz` is included in Git. The loader still accepts a local `data.npy` if `data.npz` is absent, and prefers `data.npz` when both exist. The original sensor map, `map.html`, is also excluded from Git. It depends on online Leaflet, jQuery and Bootstrap resources and is not used by the loaders. `IDs.json` and `sensor_loc.csv` are unchanged.

The IDs in `IDs.json` and the coordinate table match in count, content and order, with no duplicates. Latitude ranges from 37.7078 to 37.8017, and longitude from -122.5061 to -122.3848, within San Francisco.

The earlier comparison with Table 4 of the paper recorded the same 112 stations, 19 features and 29,011,024 values for the hourly version.

## 3. Feature order

The 19 features use the third axis of the `data` array in `data.npz`, with indices starting at 0. Compression preserves the original feature order from `data.npy`. That order follows the repository README, and the unit notes come from Table 3 of the paper. Earlier checks also compared the first eight features with their value ranges.

The features cover humidity, temperature, pressure, particle counts and several PM measurements. Humidity and temperature are measured inside the sensor housing. Units for light scattering, haze and visibility still need checking, so the code uses `source-defined` for those three features. The full index, name and unit reference is in [Appendix B](#appendix-b-feature-reference).

The Week 3 forecasting target and illustrative EPA comparison use uncorrected
`pm2.5_atm`. This preserves the inherited measurement definition; it does not
establish calibration or interchangeability with `pm2.5_cf_1` or `pm2.5_alt`.

## 4. Time assumptions and current overlap check

The source files have no timestamps. The code assumes hourly steps from **2021-10-01 00:00 UTC** through **2023-04-22 00:00 UTC**, giving 13,633 positions. The dataset authors have not confirmed this origin or continuity.

On 2026-11-13, the overlap was recomputed from the three official `data/epa/hourly_88101_2021_sf.zip` through `hourly_88101_2023_sf.zip` files, using their GMT date/time columns. They contain 24,952 source rows at site `06-075-0005`, parameter `88101`, POC `3`. Exactly **13,229 source timestamps** intersect the assumed PurpleAir timeline, from 2021-10-01 00:00 through 2023-04-22 00:00 UTC. This independently reproduces the timestamp count previously obtained from the archived extracted CSV.

The initial preprocessing policy accepts finite nonnegative unqualified EPA concentrations. It yields **12,441 valid EPA hours** on the assumed PurpleAir timeline. Source negative measurements remain in raw-value columns and receive an invalid flag. With the default illustrative PurpleAir feature `pm2.5_atm` and closest sensor `147831`, **12,430 hours** have valid readings from both streams. The feature and sensor can be selected using `--feature` and `--sensor-id` when running `python code/main.py`.

A clock diagnostic used the hourly median of the twelve nearest PurpleAir sensors, with diagnostic concentrations restricted to 0–500 ug/m3, and compared EPA shifts from -8 to +8 hours. Positive shifts pair PurpleAir at time t with EPA at t plus the stated hours. Correlation was **0.7343 at zero shift**, **0.7270 at -1 hour**, and **0.7223 at +1 hour**. Zero shift was the maximum among the tested shifts. This supports retaining the assumed UTC origin provisionally. Correlation alone cannot establish the actual start, exclude missing source hours, or confirm the authors' time-label convention.

The current preprocessing functions keep hourly observations and also produce local-standard-day summaries. SF daily windows use the fixed UTC-08 offset present in the supplied source date/time pairs. The default completeness rule requires 24 valid hourly concentrations. For 2022, selecting site `06-075-0005`, POC `3`, duration `24-HR BLK AVG`, standard `PM25 24-hour 2012` and blank event type gives **361 reference dates**. Under the default illustrative sensor/feature and quality rules, **350 dates** have a complete PurpleAir mean and a valid EPA reference concentration. The project's derived AQI is labelled with Christina's 2024 breakpoint version. The reference file's AQI calculation basis still needs confirmation for historical AQI comparisons.

The assumed series ends before the paper's reported 2023-05-15 endpoint. Exact dates, continuity, PM2.5 feature selection and calibration remain open checks. Results from the current workflow retain `provisional_timestamps=True` in their DataFrame attributes.

## 5. Data quality

About 0.42% of the local array is NaN. The earlier paper notes recorded 1.566% missing data. We still need to check whether other missing-value codes explain the difference.

Outliers remain: minimum humidity -233, minimum temperature -238.56, maximum pressure 1609, and maximum `0.3_um_count` 63,052. The loaders preserve these values for later preprocessing. The earlier paper notes describe replacing values with absolute z-scores above 3 with the maximum normal value, but the local outliers still need checking before we treat the data as clean.

Earlier notes recorded README figure captions showing 232 stations for 1H and 112 for 6H. We use the local file's count of 112, which agrees with Table 4 of the paper.

## 6. Next steps

We still need to confirm the start time, time zone, continuity and hour labels with the authors or another original source. The current target is explicitly uncorrected `pm2.5_atm`; calibration and measurement equivalence still need verification.

## Appendix A. Local files

| File | Size in bytes | Contents | Included in Git |
|---|---:|---|---|
| `data.npz` | 80,673,658 | Compressed `float64` array named `data`, shape `(112, 13633, 19)` | Yes |
| `IDs.json` | 821 | 112 integer sensor IDs | Yes |
| `sensor_loc.csv` | 3,280 | 112 rows with `sensor_index`, `latitude` and `longitude` | Yes |
| `data.npy` | 232,088,320 | Original uncompressed array, accepted as a local fallback | No |
| `map.html` | 26,938 | Optional sensor map requiring internet; not used by the loaders | No |

## Appendix B. Feature reference

| Index | Feature | Meaning or unit |
|---|---|---|
| 0 | `humidity` | Relative humidity inside the sensor housing, % |
| 1 | `temperature` | Temperature inside the sensor housing, degrees F |
| 2 | `pressure` | Pressure, millibar |
| 3 | `pm2.5_alt` | PM2.5 using the alt algorithm, ug/m3 |
| 4 | `scattering_coefficient` | Fine particulate light scattering; unit marked `source-defined` in code |
| 5 | `deciviews` | Haze index; unit marked `source-defined` in code |
| 6 | `visual_range` | Visibility distance; unit marked `source-defined` in code |
| 7 | `0.3_um_count` | Particles larger than 0.3 um per 100 ml |
| 8 | `0.5_um_count` | Particles larger than 0.5 um per 100 ml |
| 9 | `1.0_um_count` | Particles larger than 1.0 um per 100 ml |
| 10 | `2.5_um_count` | Particles larger than 2.5 um per 100 ml |
| 11 | `5.0_um_count` | Particles larger than 5.0 um per 100 ml |
| 12 | `10.0_um_count` | Particles larger than 10.0 um per 100 ml |
| 13 | `pm1.0_cf_1` | ug/m3 |
| 14 | `pm1.0_atm` | ug/m3 |
| 15 | `pm2.5_atm` | ug/m3 |
| 16 | `pm2.5_cf_1` | ug/m3 |
| 17 | `pm10.0_atm` | ug/m3 |
| 18 | `pm10.0_cf_1` | ug/m3 |
