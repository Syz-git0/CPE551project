# Forecasting interface

Shengyong Zhang · Group 21 · Updated 2026-11-24

The DataFrame API fits gradient boosting (`model_name="tree"`) or a random
forest (`model_name="random_forest"`). The pooled Week 3 models use the
[study workflow](reproduction.md).

## Public API

```python
def fit_forecaster(train_features, train_targets, *, model_name,
                   validation_features=None, validation_targets=None,
                   horizons=(1, 6), random_state=42) -> FittedForecaster: ...

def predict_forecasts(model, features, forecast_origins, *,
                     horizons=(1, 6)) -> pd.DataFrame: ...

def predict_persistence(observations, forecast_origins, *,
                        horizons=(1, 6), max_age_hours=0) -> pd.DataFrame: ...
```

Features use a unique MultiIndex named `sensor_id`, `forecast_origin` in UTC.
`forecast_origins` selects requested pairs. Targets stay separate and contain
`sensor_id`, `forecast_origin`, `target_time`, `horizon_hours`, `observed`.
Observations use a `sensor_id`, `utc` index and a `concentration` column in ug/m3.
The caller supplies causal features and chronological splits; validation must
follow all training origins and targets. Random validation splits are disabled.

Predictions retain sensor/origin keys, target time, horizon, `model_prediction`
or `baseline_prediction`, units, timestamp status, prediction status and reason.
Missing/incomplete averaging windows remain unavailable. Partial NaN features
are supported; missing or all-missing feature rows cannot be predicted.

`prepare_forecast_inputs` requires PM2.5 in `ug/m3`, humidity in `percent`,
temperature in `degF` and pressure in `millibar`. Incompatible units raise
`SchemaError`; this adapter does not convert them automatically.

Christina confirmed strict persistence: `max_age_hours=0` requires a valid
reading exactly at issuance. A positive limit permits bounded reuse of an earlier
reading. Both horizons use that reading, with `baseline_source_time` and
`baseline_age_hours` retained.

`evaluate_forecasts(model_predictions, persistence_predictions, targets)` returns
aligned records and scores on common valid cases, including `excluded_count`,
`excluded_reason_counts` and per-row reasons. Hourly outputs remain PM2.5;
AQI conversion requires a valid daily mean. Dates remain `provisional`.
See [forecasting.md](forecasting.md) for the runnable example.

## Week 2 shared features and baseline

Christina's `features.build_feature_tables` builds one sensor's feature table
and a separate target table. Its default neighbor lags use inverse-distance
weights within 5 km. It also records which weather readings are available.
The notebook passes the observation history and forecast origins to
`baseline.predict_rolling_average` for the six-hour rolling baseline.

In the notebook, we call `build_feature_tables` for sensor `147831` with
January–August 2022 training origins. Both targets stay inside the training
period. We pass all 32 shared feature columns and the separate labels to
`fit_forecaster(..., model_name="random_forest")`. Each horizon has its own
median imputer and 100-tree forest fitted on training pairs. The maximum depth
is 16, each leaf requires at least 20 samples and each tree uses a 25% bootstrap
sample. For validation, we call `predict_forecasts` on Christina's
September–October feature table and score it with her rolling baseline and
strict persistence.

The table shows validation errors in µg/m³. All three methods used the same
1,458 observations per horizon. The notebook saves the scores and paired rows
in `outputs/feature_baseline_notebook/shared_forest_validation_{scores,records}.csv`.

| Method | 1 h MAE | 1 h RMSE | 6 h MAE | 6 h RMSE |
|---|---:|---:|---:|---:|
| Random forest (shared features) | 1.0993 | 1.7467 | 2.9799 | 4.3571 |
| Six-hour rolling average | 2.0111 | 2.9382 | 3.3198 | 4.6970 |
| Persistence | 1.0960 | 1.7213 | 3.0837 | 4.4450 |

The published Week 3 forest pools sensors and uses `model_data.tree_features`. Its final scores are reported separately in [Week 3 results](week3_results.md).
