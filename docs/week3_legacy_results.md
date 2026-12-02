# Historical appendix: original neural-model comparison

This report preserves the previously evaluated model set. It is historical evidence, not the current default workflow.

Group 21 · Shengyong Zhang · 2026-11-24

The data I/O, queue-to-model replay, three-family comparison, final holdout,
event assessment, next-day mean study and connected notebook are implemented.
The full suite passed **234 tests**. A fresh project kernel executed all **12
code cells in 23.2 seconds**, reusing verified fitted artifacts and saved hourly
predictions explicitly. The first-run training commands are separate and
reproducible; see [the archived run instructions](reproduction_legacy.md).

## Validation choice and final holdout

Sensor `147831`, uncorrected `pm2.5_atm`, ug/m3. All three models and persistence
use the same **1,458 valid target pairs per horizon**, with no missing-data
exclusions in either validation or test. The final six origins of each split
are excluded from the common schedule because their six-hour targets cross
the boundary. Targets at steps one and six are scored independently; these
are hourly concentrations, not six-hour means or AQI.

The formal validation rerun reproduced the previous local three-family scores.
Settings were frozen from January–August training and September–October
validation. Graph WaveNet had the lowest mean validation MAE across the two
horizons, with epoch **4** selected among ten by validation MSE. Its mean
validation MAE was 2.0177, compared with Chronos-2's 2.0439 and the tree's 2.0684.
All three families then remained in the November–December final comparison.
The [frozen selection record](results/week3/legacy_neural/selection.json) was saved before
hourly test inference; the exact trained tree/graph checkpoints and Chronos
weights were reused, with no refitting on validation or retuning after test.

Validation scores:

| Method | 1 h MAE | 1 h RMSE | 6 h MAE | 6 h RMSE |
|---|---:|---:|---:|---:|
| Persistence | 1.0960 | 1.7213 | 3.0837 | 4.4450 |
| Global tree + neighbors | 1.1289 | 1.7461 | 3.0078 | 4.2622 |
| Chronos-2 frozen p50 | 1.1149 | 1.7243 | 2.9728 | 4.3696 |
| Graph WaveNet | 1.0934 | 1.7043 | 2.9420 | 4.2683 |

Final holdout scores:

| Method | 1 h MAE | 1 h RMSE | 6 h MAE | 6 h RMSE |
|---|---:|---:|---:|---:|
| Persistence | 1.8651 | 3.1285 | 5.1945 | 7.8230 |
| Global tree + neighbors | 2.2756 | 3.7945 | 6.7908 | 10.8589 |
| Chronos-2 frozen p50 | 1.9200 | 3.1064 | 4.8859 | 7.4225 |
| Graph WaveNet | 1.9295 | 3.1218 | 5.0020 | 7.2446 |

Persistence has the lowest **one-hour MAE**. Chronos-2 has the lowest one-hour
RMSE and six-hour MAE; Graph WaveNet has the lowest six-hour RMSE. The selected
Graph WaveNet improves on persistence at six hours but has worse one-hour MAE.
The tree loses to persistence on both metrics at both horizons. The validation
choice remains Graph WaveNet; the test results were not used to replace it.
These point estimates have no uncertainty interval and do not establish broad
model superiority.

![Actual and predicted concentrations](results/week3/legacy_neural/actual_predictions.png)

![Matched MAE and RMSE](results/week3/legacy_neural/forecast_errors.png)

## Simulated event results

The training sensor's 90th percentile is **16.7397 ug/m3**, strictly exceeded.
This is a relative project threshold. It is not an hourly AQI classification or
health threshold. All methods use the same matched cases at each horizon.
False alarms are counted as target hours, not merged false-alarm episodes.

There are **38 observed high-concentration episodes** in the test timeline,
built before forecast availability filtering. All 38 are assessable at one
hour; 37 are assessable at six hours, with one unavailable for every method.
At six hours, Graph WaveNet detects 16/37 episodes, misses 21, and has 83
false-alarm hours and 121 missed high hours. Persistence also detects 16/37,
with 116 false-alarm hours and 113 missed high hours. The graph therefore
reduces false alarms while missing more high hours under this threshold.

The graph has nine early detected episodes at six hours; its median signed
lead among detected known-onset episodes is four hours. Lead is onset minus
forecast issuance, not onset minus predicted target time. Zero and negative
values remain meaningful. Unavailable/missed episodes have no lead time;
unknown onset would also prevent assigning a lead. These are potential warning
times in a historical simulation with instant observation availability, not
real-time alerts. See the complete hourly confusion and episode tables below.

![Simulated episode detection](results/week3/legacy_neural/event_results.png)

## Next-day mean extension

The implemented daily study issues at 23:00 fixed UTC-08 and predicts the next
24 hourly slots. It requires all 24 valid target hours and all 24 valid hours
for previous-day mean persistence, retaining counts and unavailable labels.
The complete future window must stay in the split. A global tree uses the
same causal historical features; validation MAE selects **100 iterations**
from 50/100, before daily test predictions are generated. It is not refitted
on validation. Each evaluation period has **60 matched complete days**.

| Split | Method | MAE | RMSE |
|---|---|---:|---:|
| Validation | Previous-day mean | 3.4726 | 5.1449 |
| Validation | Next-day tree | 2.7253 | 4.0600 |
| Final test | Previous-day mean | 4.8981 | 7.2316 |
| Final test | Next-day tree | 5.8721 | 9.4491 |

The daily tree improves on validation and loses on the holdout. The extension
is feasible and reproducible, but this configuration does not establish useful
skill over previous-day mean persistence. Missing forecast weather, limited
training coverage, uncorrected sensors and provisional dates remain limitations.

## Data, replay and runtime evidence

The eleven packaged input files pass the committed SHA-256 manifest. The full
supplied PurpleAir hourly array remains available: 112 sensors × 13,633 hours ×
19 channels. EPA hourly SF subset extraction, source URLs, use restrictions,
actual ranges and filters are recorded in [the data package](data_package.md).
The grader uses the source ZIPs directly. Cleaned outputs retain original
values, validity flags, units and timestamp assumptions in CSV/JSON sidecars.
The alignment has 12,430 valid hourly pairs; the daily reference comparison
has 350 complete pairs among 361 selected dates.

The queue-only model demonstration advances through 48 consecutive holdout
origins. All **96 predictions** match batch predictions. At each step the
model receives only the trailing 25 hourly observations for all sensors, enough
for a 24-hour lag, and no target labels. The exported audit records show the
window end equals issuance and origins increase strictly at each horizon.
Tests additionally cover missing/invalid readings, incompatible source units,
timezone errors, gap expiry, isolated window snapshots, split crossing,
training-only normalization, future-data leakage, learned graph gradients,
checkpoint round trips, matched evaluation exclusions and frozen-artifact
mutation. Decorator tests preserve results, metadata and original exceptions.
Entry-point scripts use `if __name__ == "__main__"`; library imports do not
launch experiments.

Recorded model-call time totals were **752.0 s** for validation fitting/
inference and **114.8 s** for final inference/loading, on the recorded
macOS ARM64 CPU environment with four threads. Validation graph fitting took
621.9 s; Chronos validation/test inference took
115.9/105.3 s. Process startup,
data reads, plots and first-run font caching add wall time. The independent
next-day run took 4.4 s in its measured invocation. The notebook's 23.2 s rerun
reuses the already fitted hourly artifacts; it is not a claim of full training
in 23 seconds. Exact configurations, timing records and the installed environment
are saved in [the result artifact folder](results/week3/legacy_neural/).

The PurpleAir start time, continuity, hour labels, source preprocessing,
calibration and redistribution permission remain unconfirmed. All dependent
results retain `provisional` timestamps. The existing raw-data snapshot is
preserved; current source restrictions and outstanding permission are explicitly
recorded. No public redistribution or live warning service is established by
this work.

## Appendix A. Final hourly event confusion

| Method | Horizon | TP | FN | FP | TN | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| Persistence | 1 h | 383 | 38 | 38 | 999 | 0.910 | 0.910 |
| Global tree + neighbors | 1 h | 381 | 40 | 29 | 1008 | 0.929 | 0.905 |
| Chronos-2 frozen p50 | 1 h | 389 | 32 | 29 | 1008 | 0.931 | 0.924 |
| Graph WaveNet | 1 h | 381 | 40 | 32 | 1005 | 0.923 | 0.905 |
| Persistence | 6 h | 305 | 113 | 116 | 924 | 0.724 | 0.730 |
| Global tree + neighbors | 6 h | 277 | 141 | 96 | 944 | 0.743 | 0.663 |
| Chronos-2 frozen p50 | 6 h | 292 | 126 | 74 | 966 | 0.798 | 0.699 |
| Graph WaveNet | 6 h | 297 | 121 | 83 | 957 | 0.782 | 0.711 |

## Appendix B. Final episode assessment

| Method | Horizon | Detected / assessable | Missed | Unavailable | Early episodes | Median signed lead (h) |
|---|---:|---:|---:|---:|---:|---:|
| Persistence | 1 h | 29/38 | 9 | 0 | 0 | 0 |
| Global tree + neighbors | 1 h | 28/38 | 10 | 0 | 2 | 0 |
| Chronos-2 frozen p50 | 1 h | 29/38 | 9 | 0 | 12 | 0 |
| Graph WaveNet | 1 h | 28/38 | 10 | 0 | 0 | 0 |
| Persistence | 6 h | 16/37 | 21 | 1 | 11 | 4.5 |
| Global tree + neighbors | 6 h | 17/37 | 20 | 1 | 10 | 3 |
| Chronos-2 frozen p50 | 6 h | 16/37 | 21 | 1 | 13 | 5 |
| Graph WaveNet | 6 h | 16/37 | 21 | 1 | 9 | 4 |

CSV score/summary tables and settings are committed in `docs/results/week3/legacy_neural/`.
Full prediction, exclusion, missed-hour, false-alarm, episode, queue and daily
record tables are generated under ignored `outputs/`, along with fitted weights.
The data/ and model code paths, test fixtures, notebook and commands are portable;
local experiment files in ignored `modeltest/` are not required.
