# Forecast Evaluation

Shengyong Zhang · Group 21 · 2026-11-20

This document defines the evaluation rules for the inherited forecasting work.
The metrics and shared-mask comparison are implemented in `airquality.evaluation`.
The public tree/persistence workflow and the formal three-family/event study
are connected in the notebook; see [reproduction](reproduction.md).
Christina reviewed the [interface](forecasting_interface.md) and confirmed the
strict persistence default. The selected candidates are described in
[model selection](model_selection.md).

## Prediction target

The initial target is one sensor's hourly `pm2.5_atm` concentration in `ug/m3`.
The default demonstration sensor is `147831`, matching the current preprocessing
example. Keep the sensor and measurement definition explicit rather than
treating different PM2.5 channels as interchangeable.

A forecast issued after the observation at time `t` predicts the observation at
`t + 1 hour` or `t + 6 hours`. A six-hour-ahead prediction is a single hourly
target, not the average of the next six observations. Observations at `t` are
assumed available at issuance in the historical replay. Real reporting delays
are not represented by this assumption.

Global supervised models may train on all sensors' training-period data. The
selected three-model experiment reports sensor `147831`; every sensor shares
the same time boundaries. Additional sensors' future labels cannot enter
fitting. Each model returns the common prediction-table fields.

The target is the sensor concentration, not the EPA station concentration or
county AQI. EPA comparisons remain a separate validation path. Current forecasts
use uncorrected concentrations; correction experiments must identify their
method and report separate results. See [feasibility](forecasting_feasibility.md).

## Chronological splits

Use fixed UTC boundaries shared by every sensor and both horizons. The initial
2022 experiment uses training `[2022-01-01, 2022-09-01)`, validation
`[2022-09-01, 2022-11-01)` and test `[2022-11-01, 2023-01-01)`. Brackets mean
the start is included and the end is excluded. These calendar dates remain
provisional because the PurpleAir source array has no verified timestamps.

Both the forecast origin and its target must be inside the assigned split.
For training, an origin at `2022-08-31 18:00 UTC` with a six-hour horizon is
excluded: its target is exactly the validation boundary. An origin at
`2022-08-31 17:00 UTC` is eligible if its features and target are valid.
Apply the same rule at validation and test boundaries. For a future window
target, require the entire target window to be inside its split.

Build lagged and rolling features using only observations at or before the
forecast origin. Calculate labels by exact timestamp lookup, not by moving
forward a fixed row count across gaps. A feature at the start of validation
may use already observed training-period history. During test replay it may
use earlier test observations once their observation times have passed.

Fit imputers, scalers, feature selection, learned corrections and model
parameters using training data only. Use validation to choose settings, then
freeze them before the final test. Do not refit on validation in this initial
protocol. Never shuffle the complete time series or use a random train/test
split. Centered rolling windows, backward filling from future observations
and normalization using the complete dataset are excluded.

Any later change to dates, target channel, quality rules or feature selection
must be recorded before producing a new final evaluation. A changed experiment
does not inherit a previously untouched test set claim.

## Metrics and eligible observations

`mean_absolute_error(observed, predicted)` returns
`sum(abs(predicted - observed)) / n`.
`root_mean_squared_error(observed, predicted)` returns
`sqrt(sum((predicted - observed) ** 2) / n)`. Both return Python floats in the
input concentration units. Lower scores mean smaller errors, but improvement
over the baseline must be established from actual matched results.

The functions accept nonempty one-dimensional numeric lists, NumPy arrays and
numeric pandas Series. Two Series must have exactly matching indexes; other
combinations are paired by position. Callers must select compatible units,
sensor identities, targets and times before passing values. The functions reject
unequal lengths, multidimensional arrays, strings, booleans, missing values and
infinity. They neither fill missing values nor change input values. Finite
negative predictions are scored as supplied rather than clipped to zero.

For the initial comparison, accept finite nonnegative observed target
concentrations and finite predictions from both methods. Build one shared mask
for observed, baseline and model values, then score both methods on that same
set. Do not calculate each method's score after independently dropping its
missing predictions. Keep rejected records and reasons in the prediction table.

Report results separately for each sensor, target channel, correction status,
split and horizon. Each summary includes `candidate_count`,
`valid_observed_count`, `baseline_available_count`, `model_available_count`,
`paired_count`, the rejected count and both methods' MAE/RMSE. With no eligible
pairs, report an unavailable score and its reason; do not report zero error.
The initial report has no pooled cross-sensor score.

For a hand-calculated check, observations `[10, 20, 30]` and predictions
`[10, 18, 34]` have errors `[0, -2, 4]`, MAE `2`, MSE `20/3` and RMSE
approximately `2.5819888975`. The implementation scales errors before summing
or squaring to avoid intermediate overflow for large representable values.

## Reviewed feature and baseline interface

Christina's `features.py` and `baseline.py` are not present in this checkout.
The demonstration adapter and public persistence function supply compatible
tables while those modules are pending. See the reviewed
[function signatures](forecasting_interface.md).

Feature output should be a numeric pandas DataFrame with a unique MultiIndex
named `sensor_id` and `forecast_origin`. Sensor IDs are strings and origin
timestamps are timezone-aware UTC hours. Sort rows by origin and sensor. Feature
names must describe the source and lag/window, for example
`pm25_lag_1h` for the value at `origin - 1 hour` and `pm25_mean_6h` for the six
hourly slots in `(origin - 6 hours, origin]`. Document every feature's units,
availability and missing-value rule. These example names are proposed, not
existing outputs. Missing hours must not extend a window further into the past.

Keep labels and metadata in a separate target table with `sensor_id`,
`forecast_origin`, `target_time`, `horizon_hours` and `observed`. Never include
future targets, baseline predictions, model predictions or split labels as
training features. Use one target table per selected target/correction
configuration. Fit separate one-hour and six-hour tree models. Foundation and
graph models may generate six steps together, with steps one and six evaluated
separately as specified in [model selection](model_selection.md).
Missing features require either a documented training-fitted imputer or an
explicit rejected-row reason.

Baseline output should supply the same sensor/origin/target/horizon keys and
`baseline_prediction`. Model output supplies those keys and `model_prediction`.
Reject duplicate keys or unmatched target definitions when joining tables.
Persistence uses the valid reading exactly at the forecast origin for both
horizons; otherwise it is unavailable with a reason. Comparison outputs retain
common exclusions and their counts. Christina's feature producer can replace
the demonstration adapter after its exact columns are checked.

## High-concentration events

The initial event threshold is the 90th percentile of finite nonnegative
training observations for the selected sensor and target channel. Calculate it
once from unique hourly observations, using pandas `quantile(0.9,
interpolation="linear")`. Do not count the same observation again for every
forecast horizon. Freeze and save the numeric threshold, sensor, channel and
training boundaries with the results. Empty training observations make event
evaluation unavailable. An observation or prediction is high only when it is
strictly greater than the threshold.

This is a project rule for relatively high sensor readings, not a health alert
threshold or an hourly AQI classification. It avoids applying daily AQI
breakpoints directly to individual hourly concentrations. The local default
sensor's training threshold is `16.7397 ug/m3` under the split above; other
sensors or measurement channels require their own training threshold.

At each horizon, evaluate the same eligible paired target hours used by both
forecast methods. A high observed target and high prediction is a true
positive; high observed and low prediction is a false negative; low observed
and high prediction is a false positive; both low is a true negative. Report
these counts, precision `TP / (TP + FP)` and recall `TP / (TP + FN)`. A zero
denominator produces an unavailable rate with the underlying counts retained.
Missing observations or predictions are unavailable, not low values.

For episode-level evaluation, an observed event is a maximal run of consecutive
hourly valid observations above the threshold within one split. A low value or
a missing hour breaks a run. An event beginning at a split boundary or directly
after a missing observation has uncertain onset and must be marked as such.
Build episodes from the observed timeline before applying forecast availability
masks, so a missing forecast does not split a real event.

An event is assessable at a horizon only if every high hour has a valid target
and predictions from both methods. Otherwise report it as unavailable and
retain its coverage; do not count it as a miss. An assessable event is detected
by a method when at least one above-threshold prediction targets an hour in
the event. Otherwise it is missed. Report detected, missed and unavailable
episode counts separately. False alarms are counted as false-positive target
hours in the hourly table; this initial definition does not merge them into
false-alarm episodes.

For a detected event with known onset, find the earliest forecast origin among
that method's high predictions targeting the event. Lead time is the observed
onset minus that origin, in hours. Positive values mean an early warning, zero
means detection at onset and negative values mean late detection. Retain the
signed value and report the number of early detections. Do not assign lead
time to missed, unavailable or uncertain-onset events. Score each horizon
separately. These are potential warnings in a historical simulation.

## AQI example check

The existing `aqi.py` functions were run locally on 2026-11-20. The average of
`[10, 20, 30]` is `20.0`; the average of `range(1, 25)` is `12.5`. The latter
converts to PM2.5 AQI `57` with the module's 2024 breakpoints. Six and 24 copies
of `15.9` both retain mean `15.9` and convert to `64`; `15.8999` converts to
`63`. Endpoint checks gave `9.0 -> 50`, `9.1 -> 51`, `35.4 -> 100` and
`35.5 -> 101`. The existing `tests/test_aqi_precision.py` covers these examples.

These checks verify the arithmetic path. The short six-sample example does
not establish a daily AQI reporting period. AQI conversion still requires an
appropriate complete daily concentration and the documented breakpoint
version. County AQI remains separate from a sensor's PM2.5 sub-index. See
[AQI conventions](aqi_conventions.md) and the
[validator contract](aqi_validator_contract.md).

## Running the checks

From the project root, run `.venv/bin/python -B -m pytest -q
tests/test_evaluation.py tests/test_aqi_precision.py`. The metric module is a
library with no standalone command or work performed at import time. The Week 3 notebook connects it to forecast outputs, simulated events,
queue-only prediction and the independent next-day mean study.

## Appendix A. Prediction table fields

One row represents one sensor, origin, horizon and target configuration. Keep
unavailable rows with null numeric results and explicit status reasons. CSV
exports must include metadata columns because DataFrame attributes are lost.

| Field | Meaning |
|---|---|
| `sensor_id` | String sensor ID, such as `147831`. |
| `forecast_origin` | UTC issuance time, after the current observation is available. |
| `target_time` | UTC hourly target, equal to origin plus horizon. |
| `horizon_hours` | Integer `1` or `6` for the initial hourly experiment. |
| `target_feature` | Explicit measurement channel, initially `pm2.5_atm`. |
| `units` | `ug/m3` for the initial concentration target. |
| `observed` | Accepted target observation, null when invalid or missing. |
| `baseline_prediction` | Baseline result, null if unavailable. |
| `model_prediction` | Model result, null if unavailable. |
| `split` | `train`, `validation` or `test` from the fixed boundaries. |
| `timestamp_status` | `provisional` for the current PurpleAir timeline. |
| `correction_status` | `uncorrected` initially; later use a specific method/version. |
| `baseline_name`, `model_name` | Method identities linked to saved configuration. |
| `evaluation_status`, `status_reason` | Whether the row is eligible and why it is excluded otherwise. |

If next-day means are later enabled, use a separate target definition with
`target_window_start_utc` inclusive, `target_window_end_utc` exclusive,
`day_timezone`, `expected_hours` and `valid_hours`. Record both the issuance
schedule and its horizon; do not place daily windows in the hourly table
without identifying the target type.
