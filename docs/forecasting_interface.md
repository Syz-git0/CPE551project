# Forecasting Interface — Reviewed

Shengyong Zhang · Group 21 · Updated 2026-11-23

Christina reviewed the interface plan and confirmed strict persistence at the
forecast origin. The public DataFrame adapter now implements the tree backend.
Chronos-2 and Graph WaveNet remain local experiments in the ignored `modeltest/`
folder; requesting those public backends raises `NotImplementedError`.

## Public signatures

```python
def fit_forecaster(train_features, train_targets, *, model_name,
                   validation_features=None, validation_targets=None,
                   horizons=(1, 6), random_state=42) -> FittedForecaster: ...

def predict_forecasts(model, features, forecast_origins, *,
                     horizons=(1, 6)) -> pd.DataFrame: ...

def predict_persistence(observations, forecast_origins, *,
                        horizons=(1, 6), max_age_hours=0) -> pd.DataFrame: ...
```

`model_name="tree"` fits separate one-hour/six-hour HistGradientBoosting models.
`forecast_origins` is a unique `pd.MultiIndex` named `sensor_id`,
`forecast_origin`. Validation must follow training; automatic random validation
splits are disabled. Full run instructions are in [forecasting.md](forecasting.md).

## Shared tables

- **Features:** numeric DataFrame indexed by `sensor_id`, UTC `forecast_origin`;
  `forecast_origins` selects requested sensor/time pairs. Features must use
  history only through their origin; the caller is responsible for feature causality.
- **Targets, separate:** `sensor_id`, `forecast_origin`, `target_time`,
  `horizon_hours`, `observed`. Fit preprocessing on training data only.
- **Observations:** DataFrame indexed by `sensor_id`, UTC `utc`, with
  `concentration` in µg/m³.
- **Prediction outputs:** sensor/origin keys, `target_time`, `horizon_hours`,
  `model_prediction` or `baseline_prediction`, `units`, `timestamp_status`,
  `prediction_status` and `status_reason`.

## Missing data and reporting

`prepare_forecast_inputs` requires PM2.5 in `ug/m3`, humidity in `percent`,
temperature in `degF` and pressure in `millibar`. Incompatible units raise
`SchemaError`; this adapter does not convert them automatically.

Require complete requested averaging windows. Flag unavailable windows; do not
shorten them or fill gaps. Models may handle NaN features explicitly.

Confirmed persistence default: require a valid reading at the origin
(`max_age_hours=0`); otherwise return NaN with an unavailable status.
A positive limit permits the latest valid earlier reading within that age.
Return `baseline_source_time` and `baseline_age_hours`; use the same reading
for both horizons. The shared demonstration keeps the confirmed zero-age default.

`evaluate_forecasts(model_predictions, persistence_predictions, targets)` returns
aligned records and scores. All methods use common valid cases; outputs include
`excluded_count`, `excluded_reason_counts` and per-row reasons.

Hourly predictions remain PM2.5 concentrations. AQI conversion requires a valid
daily average. Keep dependent results labelled `provisional` and the final test
set untouched during model comparison.
