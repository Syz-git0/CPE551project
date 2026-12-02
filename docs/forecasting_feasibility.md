# Forecasting Feasibility

Shengyong Zhang · Group 21 · Checked locally on 2026-11-20

This record uses the packaged PurpleAir array and the current loader and
preprocessing code. It checks whether the required fields and target coverage
exist. It does not report trained-model performance. The evaluation target,
time boundaries and proposed feature interface are in [evaluation.md](evaluation.md).

## Available data and time coverage

`AirQualityDataset.from_purpleair("data/PurpleAirSF-1H")` loads 112 sensors,
13,633 hourly positions and 19 features. The assumed UTC range is
`2021-10-01 00:00` through `2023-04-22 00:00`, inclusive. The array has no
original timestamp column. Its origin, continuity and hour-label convention
still need source confirmation, so dates and comparisons remain provisional.

The default demonstration sensor `147831` contains `humidity`, `temperature`
and `pressure`, as well as `pm2.5_atm`, `pm2.5_cf_1` and `pm2.5_alt`. Therefore,
the earlier task-list statement that the current data has no weather fields
was inaccurate. There are sensor environmental measurements, but no packaged
external weather observations or weather forecasts in the current inventory.
Humidity and temperature are documented as measurements inside the sensor
housing. They must not be described as independently measured ambient weather.

For sensor `147831`, each checked environmental field and the two checked
PM2.5 channels have 13,621 accepted values over 13,633 positions and 8,757 over
the 8,760 positions in UTC year 2022. The exact fields, units and ranges are
in Appendix A. These counts do not establish completeness for other sensors.

The current `prepare_hourly_comparison` already preserves environmental raw
columns, validity flags and masked values. Its initial checks require finite
humidity between 0 and 100, temperature at or above -459.67 degF, and positive
pressure. These are basic validity checks, not a complete outlier-screening
policy. The loader preserves outliers. Any stricter learned filtering must be
fitted on training data, then applied unchanged to validation and test.

## Environmental features

Historical humidity, temperature and pressure can be evaluated as candidate
features at or before the forecast origin. They occupy the same array time
axis as PM measurements and are available through `dataset.series()`.
Additional lag and rolling features are possible once their quality and
window completeness rules are specified.

Future measured humidity or temperature is unavailable when a forecast is
issued and cannot be used as a feature. The current package supplies no
external wind, rainfall or forecast-weather feed. An experiment requiring
those inputs needs an added source, units, location matching, timestamps,
availability-at-issuance checks and coverage verification first. The initial
model can proceed with pollutant history; environmental feature benefits
must be measured on validation data rather than assumed.

## Concentration correction

The array contains `pm2.5_cf_1` and humidity, so a correction method requiring
those two fields is a candidate for investigation. Their presence alone does
not establish that any particular published formula applies to this processed
dataset. Before applying a formula, verify its source, required PM channel,
humidity definition, units, averaging interval and valid range.

No concentration correction is implemented by this Week 1 work. The initial
forecast target remains uncorrected `pm2.5_atm`. A future correction must
preserve raw observations, name its method/version and expose missing or
unsupported inputs. Do not substitute `pm2.5_atm` for a required `pm2.5_cf_1`
input merely because both use `ug/m3`.

An empirical fit against EPA would additionally need compatible station/sensor
selection and verified time alignment. Any fitted coefficients must come only
from training-period pairs. Current EPA pairing remains provisional and a
nearby station is a different measurement location. Neither a corrected
forecast target nor higher correlation alone demonstrates improved physical
accuracy or forecast skill. Corrected and uncorrected results require separate,
clearly identified comparisons.

## One-hour and six-hour targets

Hourly data supports exact timestamp lookup at origin plus one or six hours.
For the default sensor and uncorrected `pm2.5_atm`, Appendix B gives preliminary
counts requiring valid origin and target concentrations and both times inside
the same split. Additional lag history, environmental checks and model output
availability may reduce these counts. They are not final evaluation sample sizes.

The six-hour target is an hourly concentration six hours later. It does not
require the separate PurpleAirSF-6H dataset. The two horizons must have separate
scores and event results, following [the evaluation protocol](evaluation.md).

## Next-day mean target

**Week 3 update:** Implemented in `airquality.study` and the notebook. The
issuance schedule below is used explicitly, with complete-day labels,
previous-day mean persistence and validation-selected tree iterations. See
[reproduction](reproduction.md) and [results](week3_results.md). The remaining
paragraphs describe the original feasibility check.

Next-day mean prediction is feasible as a later extension under the current
provisional timeline. Using the existing fixed UTC-08 local-standard-day
policy and requiring 24 distinct valid hourly concentrations, the default
sensor has 560 complete days among 569 dates touched by the full array. The
edge dates are partial. Within local-standard year 2022 there are 363 complete
days out of 365. These are complete observed labels, not counts of valid
forecast-origin/target pairs.

A concrete proposed schedule is issuance at 23:00 local standard time on day D,
after that hour's observation becomes available, predicting the mean of the
24 hourly slots on day D+1. The target window is `[00:00 D+1, 00:00 D+2)`
in fixed UTC-08, corresponding to `[08:00 D+1, 08:00 D+2)` UTC. Its start
is one hour after issuance and its last hourly slot is 24 hours after issuance.
This proposed schedule needs agreement before implementation.

Require all 24 target observations; missing or invalid hours make the label
unavailable. Keep hour counts and reject incomplete edge dates. Both the origin
and entire target window must satisfy the chronological split rule. Do not use
tomorrow's measured PM or environmental values as input features. Training,
forecast generation and baseline comparison for this extension are not part of
the current Week 1 implementation.

## Reproducing the coverage check

Run this from the project root after installing the project requirements.
The masks match the initial preprocessing policy. For other sensors, change
the sensor ID and rerun rather than reusing these counts.

```bash
PYTHONPATH=code .venv/bin/python -B - <<'PY'
import numpy as np
import pandas as pd
from airquality import AirQualityDataset

dataset = AirQualityDataset.from_purpleair("data/PurpleAirSF-1H")
print(dataset.shape, dataset.timestamps.min(), dataset.timestamps.max())
for name in ("humidity", "temperature", "pressure", "pm2.5_atm", "pm2.5_cf_1"):
    values = dataset.series("147831", name)
    valid = np.isfinite(values)
    if name == "humidity":
        valid &= values.between(0, 100)
    elif name == "temperature":
        valid &= values.ge(-459.67)
    elif name == "pressure":
        valid &= values.gt(0)
    else:
        valid &= values.ge(0)
    print(name, dataset.units[name], int(valid.sum()),
          int(valid.loc["2022"].sum()), values.min(), values.max())

values = dataset.series("147831", "pm2.5_atm")
valid = np.isfinite(values) & values.ge(0)
for start, end in (("2022-01-01", "2022-09-01"),
                   ("2022-09-01", "2022-11-01"),
                   ("2022-11-01", "2023-01-01")):
    start, end = pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
    times = values.index[(values.index >= start) & (values.index < end)]
    print("split", start, end, len(times), int(valid.reindex(times).sum()))
    if start == pd.Timestamp("2022-01-01", tz="UTC"):
        print("event threshold", values.reindex(times).where(valid.reindex(times))
              .quantile(0.9, interpolation="linear"))
    for horizon in (1, 6):
        targets = times + pd.Timedelta(hours=horizon)
        paired = (valid.reindex(times).to_numpy()
                  & valid.reindex(targets, fill_value=False).to_numpy()
                  & (targets < end))
        print(horizon, int(paired.sum()))

local_times = values.index.tz_convert("Etc/GMT+8").tz_localize(None)
local = pd.Series(values.where(valid).to_numpy(), index=local_times)
counts = local.resample("D").count()
print("all dates", len(counts), "complete", int(counts.eq(24).sum()))
print("2022 dates", len(counts.loc["2022"]),
      "complete", int(counts.loc["2022"].eq(24).sum()))
PY
```

## Appendix A. Default sensor coverage

All rows have 13,621 accepted hours in the full array and 8,757 accepted hours
in UTC year 2022 under the masks above. Ranges describe finite raw values.

| Field | Source unit | Minimum | Maximum |
|---|---|---:|---:|
| `humidity` | `percent` | 10.567 | 96.733 |
| `temperature` | `degF` | 42.3 | 109.345 |
| `pressure` | `millibar` | 981.182 | 1026.274 |
| `pm2.5_atm` | `ug/m3` | 0 | 281.649 |
| `pm2.5_cf_1` | `ug/m3` | 0 | 418.8005 |

## Appendix B. Preliminary hourly coverage

| Split | Hourly positions | Valid observations | Valid origin/target, 1 h | Valid origin/target, 6 h |
|---|---:|---:|---:|---:|
| Training | 5,832 | 5,829 | 5,826 | 5,820 |
| Validation | 1,464 | 1,464 | 1,463 | 1,458 |
| Test | 1,464 | 1,464 | 1,463 | 1,458 |
