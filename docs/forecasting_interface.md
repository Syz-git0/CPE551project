# Forecasting interface

Shengyong Zhang · Group 21 · Updated 2026-11-24

The reviewed DataFrame adapter supports HistGradientBoosting with
`model_name="tree"`. Ridge and RandomForest use the separate
[study workflow](reproduction.md). Chronos and Graph remain optional backends.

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
