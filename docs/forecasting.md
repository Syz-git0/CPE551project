# Public forecasting workflow

Shengyong Zhang · Group 21 · 2026-11-24

This example uses the reviewed tree DataFrame API and strict persistence.
Install the root `requirements.txt`, then run from the project root:

```bash
python code/forecast_demo.py
python -m pytest -q
```

The demo trains on January–August 2022 and evaluates September–October only.
Every sensor uses the same UTC boundaries. Targets crossing a split boundary
are removed. Outputs go to `outputs/forecasting_validation/`; `--output` selects
another folder. Rerunning the demo replaces files there.

## Inputs and prediction

`prepare_forecast_inputs` builds features, separate targets and observations
for the gradient boosting demo. Features use current PM2.5,
1/3/6/24-hour lags, complete 6/24-hour rolling statistics, humidity, temperature,
pressure, coordinates and five-neighbor history. Neighbor features include
lags 0/1/6 h, mean, valid count and local difference. Missing hours/windows stay
NaN. The caller must keep any custom features causal.

`fit_forecaster(..., model_name="tree")` fits one HistGradientBoosting model per
horizon and stores its feature schema and training counts. It handles partial
NaN inputs directly. Validation is scored after training, without refitting.
`predict_forecasts` reads no targets; missing or all-missing rows are unavailable.
`predict_persistence` requires a finite, nonnegative reading at issuance and
returns its source time and age. Full schemas are in the
[interface](forecasting_interface.md).

## Evaluation and outputs

Both horizons use the same six-hour-bounded schedule: 1,458 validation origins,
with six boundary origins reported separately. Scoring uses common valid targets
and predictions for each sensor/horizon. Negative model predictions are scored
without clipping; invalid targets or persistence readings are excluded. Missing
model rows exclude that case for all methods. No common cases gives an
unavailable score.

`candidate_count = paired_count + excluded_count`. Saved files contain separate
model/baseline predictions, aligned `records.csv`, MAE/RMSE in `scores.csv`,
`excluded.csv`, `boundary_exclusions.csv` and `configuration.json`. Per-row
reasons and `excluded_reason_counts` explain exclusions; reason counts may overlap.
The timing decorator records elapsed time and success/failure, preserving errors.

For sensor `147831`, tree validation MAE/RMSE is 1.1289/1.7461 at one hour and
3.0078/4.2622 at six hours. One-hour error is higher than persistence. Readings
are uncorrected `pm2.5_atm`, with `provisional` dates. Hourly predictions need a
valid daily average before AQI conversion.

The notebook also trains a random forest on Christina's shared feature table and scores it alongside her rolling average. See the [shared feature results](forecasting_interface.md#week-2-shared-features-and-baseline).

## Week 3 comparison

`main.ipynb` also compares Ridge, RandomForest and HistGradientBoosting locally
and checks queue forecasts against batch results. The default workflow validates
only; `include_test=True` enables the frozen test and next-day stage. See
[reproduction](reproduction.md), [results](week3_results.md) and
[data provenance](data_package.md).
