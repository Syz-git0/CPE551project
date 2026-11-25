# Forecasting Interface: Shared Review Draft 

Original draft: Shengyong Zhang  
Review and proposed additions: Christina Bennett  
Group 21

This document preserves Shengyong's proposed forecasting interface and contains Christina Bennett's additional
review details for shared integration. Proposed additions remain subject to
agreement before implementation.


Shared DataFrame structure and evaluation principles are agreed. The function
signatures and persistence policy below are proposed for review, not implemented
public APIs. Candidates: HistGradientBoosting, Chronos-2 and Graph WaveNet.

## Proposed signatures

```python
def fit_forecaster(train_features, train_targets, *, model_name,
                   validation_features=None, validation_targets=None,
                   horizons=(1, 6), random_state=42) -> object: ...

def predict_forecasts(model, features, forecast_origins, *,
                     horizons=(1, 6)) -> pd.DataFrame: ...

def predict_persistence(observations, forecast_origins, *,
                        horizons=(1, 6), max_age_hours=0) -> pd.DataFrame: ...
```

`fit_forecaster` returns a fitted model adapter; Chronos-2 loads frozen weights.
Graph training requires validation tables. Internal history/graph adapters
handle model-specific inputs.

## Shared tables

- **Features:** numeric DataFrame indexed by `sensor_id`, UTC `forecast_origin`;
  include available history for sequence models. `forecast_origins` selects
  requested sensor/time pairs. Each prediction uses history only through its origin.
- **Targets, separate:** `sensor_id`, `forecast_origin`, `target_time`,
  `horizon_hours`, `observed`. Fit preprocessing on training data only.
- **Observations:** DataFrame indexed by `sensor_id`, UTC `utc`, with
  `concentration` in µg/m³.
- **Prediction outputs:** sensor/origin keys, `target_time`, `horizon_hours`,
  `model_prediction` or `baseline_prediction`, `units`, `timestamp_status`,
  `prediction_status` and `status_reason`.

## Missing data and reporting

Require complete requested averaging windows. Flag unavailable windows; do not
shorten them or fill gaps. Models may handle NaN features explicitly.

Proposed persistence default: require a valid reading at the origin
(`max_age_hours=0`); otherwise return NaN with an unavailable status.
A positive limit permits the latest valid earlier reading within that age.
Return `baseline_source_time` and `baseline_age_hours`; use the same reading
for both horizons. **Please confirm the default or preferred age limit.**

## Review additions: lagged observations and neighbor availability

The following details are proposed for integration. They describe the intended
shared interface, rather than claiming these columns already exist.

### Target sensor and lagged observations

Each feature row represents one target `sensor_id` and UTC `forecast_origin`.

The selected PM2.5 feature, concentration units, and configured history length
must be documented. Keep different PurpleAir PM2.5 features distinguishable.

Use explicitly named numeric lag columns, such as:

- `target_pm25_lag_0h`: concentration at the forecast origin.
- `target_pm25_lag_1h`: concentration exactly one hour before the origin.
- `target_pm25_lag_6h`: concentration exactly six hours before the origin.

These names illustrate the convention, not a mandatory or exhaustive lag list.
Record the actual lag hours used by each model configuration.

Lags refer to elapsed time, not simply the preceding available rows. A missing
hour must not cause an older observation to be relabelled as a more recent lag.

Missing or invalid concentrations remain unavailable. Record any model-specific
handling explicitly. Requested concentration averages still require complete
windows under the existing averaging policy.

Sequence-model adapters may construct ordered histories from these observations.
All input history must end at or before the forecast origin.

### Neighbor selection and availability

Document the eligible neighbor sensor IDs, coordinate source, distance method,
selection rule, and any distance weights.

For each configured neighbor-history hour, retain:

- The number of eligible neighbors.
- The number with valid observations at that hour.
- An availability indicator for each individually represented neighbor.
- Any aggregated neighbor concentration and the rule used to calculate it.

An unavailable concentration must not be represented as zero. Counts and
availability indicators are numeric features; sensor identities and selection
settings can remain in accompanying metadata.

If an aggregate is used, specify its minimum valid-neighbor requirement.
Return an unavailable aggregate when that requirement is not met. Any data-based
selection or weighting must use training information only.

### Persistence policy: Christina's requested default

Retain the proposed `max_age_hours=0` default.

Require a valid concentration for the target sensor at the forecast origin.
Otherwise, retain the requested output row with an unavailable prediction,
`NaN`, and an explanatory `status_reason`.

Do not substitute another sensor or an earlier reading under this default.
When available, use the origin concentration for both forecast horizons.

Retain `baseline_source_time` and `baseline_age_hours` so the observation used
for persistence is identifiable. Unavailable predictions have no selected
source reading.

### Output alignment and evaluation

Return one row per requested sensor, forecast origin, and forecast horizon.

`target_time` equals `forecast_origin` plus `horizon_hours`. Predictions and
observed targets must refer to the same PM2.5 measurement definition and µg/m³.

Compare model and persistence errors on matching keys where both predictions
and the observed target are valid. Report the number of evaluated cases and
unavailable or excluded cases. A missing prediction is not zero error.

Retain provisional timestamp labels wherever results depend on the unverified
PurpleAir timeline. Keep target observations separate from input features.

Hourly predictions remain PM2.5 concentrations. AQI conversion requires a valid
daily average. Keep dependent results labelled `provisional` and the final test
set untouched during model comparison.
