# PurpleAirSF Data Notes

Shengyong Zhang · 2026-11-10 · Week 1

These notes describe our local PurpleAirSF-1H files, features and time assumptions. The files have no timestamps, so the UTC start time still needs confirmation from the dataset authors.

## 1. Data source

We use the hourly version of PurpleAirSF, called `PurpleAirSF-1H`. The paper authors processed historical PurpleAir API data from San Francisco sensors.

The dataset is described by Zuo, Li, Baldo and Hacid in [*Unleashing Realistic Air Quality Forecasting: Introducing the Ready-to-Use PurpleAirSF Dataset*](https://arxiv.org/abs/2306.13948), ACM SIGSPATIAL '23 (DOI: 10.1145/3589132.3625575). Download links and the feature order are in the [PurpleAirSF repository](https://github.com/JingweiZuo/PurpleAirSF).

The earlier check dated 2026-11-10 recorded no LICENSE file in the repository. We use the data for this course project and cite the paper, but reuse permissions still need confirmation. The online license status was not rechecked during this edit.

## 2. Local files

The repository stores the PurpleAir files in `data/PurpleAirSF-1H/`. The loader reads observations from the array named `data` inside `data.npz`, sensor IDs from `IDs.json` and coordinates from `sensor_loc.csv`. It opens the compressed file directly, so no manual extraction is needed. File sizes and contents are listed in [Appendix A](#appendix-a-local-files).

The compressed `data.npz` is 80,673,658 bytes, about 80.7 MB. It is a lossless copy of the original 232,088,320-byte `data.npy`. A local comparison confirmed that every value, including NaNs, is unchanged. The array still uses `float64` and has 112 sensors, 13,633 hourly positions and 19 features: 29,011,024 values in total. The original `.npy` size consists of a 128-byte header plus `112 × 13633 × 19 × 8` bytes of data.

Only `data.npz` is included in Git. The loader still accepts a local `data.npy` if `data.npz` is absent, and prefers `data.npz` when both exist. The original sensor map, `map.html`, is also excluded from Git. It depends on online Leaflet, jQuery and Bootstrap resources and is not used by the loaders. `IDs.json` and `sensor_loc.csv` are unchanged.

The IDs in `IDs.json` and the coordinate table match in count, content and order, with no duplicates. Latitude ranges from 37.7078 to 37.8017, and longitude from -122.5061 to -122.3848, within San Francisco.

The earlier comparison with Table 4 of the paper recorded the same 112 stations, 19 features and 29,011,024 values for the hourly version.

## 3. Feature order

The 19 features use the third axis of the `data` array in `data.npz`, with indices starting at 0. Compression preserves the original feature order from `data.npy`. That order follows the repository README, and the unit notes come from Table 3 of the paper. Earlier checks also compared the first eight features with their value ranges.

The features cover humidity, temperature, pressure, particle counts and several PM measurements. Humidity and temperature are measured inside the sensor housing. Units for light scattering, haze and visibility still need checking, so the code uses `source-defined` for those three features. The full index, name and unit reference is in [Appendix B](#appendix-b-feature-reference).

We still need to choose which PM2.5 feature, alt, atm or cf_1, to compare with EPA and record the reason for that choice.

## 4. Time assumptions

The source files have no timestamps. The code currently assumes the first record is **2021-10-01 00:00 UTC**, followed by hourly steps. With 13,633 records, the last timestamp is **2023-04-22 00:00 UTC**.

This assumption comes from an earlier correlation analysis against EPA site `06-075-0005`. The method and results below are retained from that analysis; it was not rerun during this edit.

The analysis used `epa_sf_hourly_88101_2021-2023.csv`, now stored locally under `data/archive/epa_hourly/` and excluded from Git, with EPA timestamps from `Date GMT` and `Time GMT`. It selected the 12 nearest PurpleAir sensors, about 0.5 to 2 km from the EPA site, removed `pm2.5_atm` values outside 0 to 500, and calculated the hourly median across those sensors. This feature is at index 15. The default program uses the five 2022 daily ZIPs instead and does not depend on this historical archive.

The series was split into 30-day blocks. For each block, the analysis tried offsets from -100 to +800 hours relative to 2021-10-01 00:00 and calculated Pearson correlation with EPA.

The recorded best offset was 0 or -1 hour in all 19 blocks. Overall correlation was about 0.74 at zero offset, 0.73 at offsets of one hour in either direction, and 0.3 at offsets of seven to eight hours. The last block, indices 12960–13632, peaked at zero offset with a correlation of about 0.56. Correlations across blocks ranged from about 0.55 to 0.91.

These results support using a continuous hourly UTC timeline for now. They do not prove every timestamp is correct or reliably distinguish zero from -1 hour. The exact start, continuity and meaning of the hour labels still need confirmation from the authors or original time records.

Under the current assumption, the first and last records are 568 days apart. The local series ends before the paper's reported end date of 2023-05-15. Using the paper's recorded 591 days at one record per hour gives a difference of 551 records. The earlier analysis suggested the difference was at the end, but correlation alone cannot rule out gaps or other timing issues.

The historical overlap count of **13,229 hours**, between **2021-10-01 and 2023-04-22 UTC**, was calculated using the old EPA hourly subset, now archived at `data/archive/epa_hourly/epa_sf_hourly_88101_2021-2023.csv`. It depends on the assumed PurpleAir timestamps and is retained only as a record of that earlier hourly analysis. It does not describe overlap with the current five EPA 2022 daily ZIPs in `data/EPA2022/`.

Overlap with the current daily datasets has not yet been calculated. That check requires aggregating PurpleAir to matching local calendar days and defining rules for missing observations and multiple EPA records per day. The historical hourly count must not be reused as the current daily overlap count.

## 5. Data quality

About 0.42% of the local array is NaN. The earlier paper notes recorded 1.566% missing data. We still need to check whether other missing-value codes explain the difference.

Outliers remain: minimum humidity -233, minimum temperature -238.56, maximum pressure 1609, and maximum `0.3_um_count` 63,052. The loaders preserve these values for later preprocessing. The earlier paper notes describe replacing values with absolute z-scores above 3 with the maximum normal value, but the local outliers still need checking before we treat the data as clean.

Earlier notes recorded README figure captions showing 232 stations for 1H and 112 for 6H. We use the local file's count of 112, which agrees with Table 4 of the paper.

## 6. Next steps

We still need to confirm the start time, time zone, continuity and hour labels with the authors or another original source. We also need to choose the PM2.5 feature for prediction and EPA comparison.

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
