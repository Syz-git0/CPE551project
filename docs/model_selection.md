# Forecast model selection

Shengyong Zhang · Group 21 · 2026-11-24

The default study returns to the Log #1 local-model plan: compare RandomForest
with a rolling persistence baseline, add Ridge for an interpretable linear
comparison, and retain the existing HistGradientBoosting as an extra comparison.
All learned models share causal local/neighbor history, train on pooled
sensor-hour rows and evaluate sensor `147831` at one and six hours.

| Method | Role |
|---|---|
| Persistence | Repeat the valid current reading at both horizons. |
| Ridge | Training-only imputation and scaling; regularized linear regression. |
| RandomForest | Bootstrap ensemble of bounded regression trees. |
| HistGradientBoosting | Existing nonlinear boosting comparison. |

`airquality.models` supplies Ridge and RandomForest through the study
interface. `airquality.forecasting` keeps the existing reviewed tree-specific
DataFrame API. The [reproduction guide](reproduction.md) records initial model
settings, shared masks, chronological splits and the freeze/test gate.

Validation (September–October) selected RandomForest by mean MAE across horizons.
The selection was frozen and November–December was evaluated once; on that holdout
RandomForest did not beat persistence overall (see week3_results.md).
That holdout has already been seen for the old model set. Ridge and RandomForest
were introduced after those results were known, so a revised test comparison is
not an untouched confirmatory test.

Chronos and Graph WaveNet remain optional experimental backends, with separate
neural dependencies and tests. Their earlier scores and plots are preserved in
[the historical appendix](week3_legacy_results.md). The default flow requires no
pretrained checkpoint. Results retain the provisional PurpleAir time axis and
uncorrected sensor concentration units; they are not hourly AQI forecasts.
