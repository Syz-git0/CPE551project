# Public Forecasting Workflow

Shengyong Zhang · Group 21 · 2026-11-23

The formal path uses the reviewed DataFrame interface and the global neighbor
HistGradientBoosting configuration already checked locally. It requires only
the dependencies in the root `requirements.txt`; it does not import `modeltest/`
or require PyTorch, pretrained weights or private paths. Chronos-2 and Graph
WaveNet remain experimental alternatives outside this public adapter.

## Run

From the project root, using the environment described in [setup](setup.md):

```bash
python code/forecast_demo.py
python -m pytest -q
```

Alternatively, run all cells in `main.ipynb` with the Group 21 Air Quality
kernel. The notebook loads real data, demonstrates preprocessing/replay, then
trains and evaluates the public forecaster. Generated files go to the ignored
`outputs/forecasting_validation/` folder. `--output` selects another directory;
existing result filenames there are replaced when rerunning the demo.

## Inputs and API

`prepare_forecast_inputs` in `airquality.forecast_inputs` is a demonstration
adapter until Christina's feature producer is connected. It builds a numeric
DataFrame indexed by `sensor_id` and UTC `forecast_origin`, separate target
labels, and an observation table indexed by `sensor_id` and UTC `utc`.
It uses current PM2.5, 1/3/6/24-hour lags, complete 6/24-hour rolling statistics,
available environmental measurements, coordinates and five-neighbor history.
Missing grid hours and incomplete windows stay NaN; no window is shortened.

`fit_forecaster(..., model_name="tree")` fits one estimator per requested horizon
and stores the feature schema and eligible training counts. Native missing
feature handling avoids a fitted imputer. Validation is scored after fitting,
without refitting or using a random holdout. The input table's feature names
and raw measurement definition must be consistent. Arbitrary future information
inside a user-supplied numeric feature cannot be detected automatically.

`predict_forecasts(model, features, forecast_origins)` returns prediction records
without reading targets. Unknown/all-missing feature rows are returned as
unavailable. Partial NaN features are supported and their counts are reported.
`predict_persistence(observations, forecast_origins)` requires a finite
nonnegative concentration exactly at each origin. Missing/invalid readings
produce NaN and a reason. Source time and age are retained for both horizons.
An explicitly positive `max_age_hours` permits bounded historical reuse; the
reviewed default and demonstration always use zero.

## Chronology and comparison

Training is `[2022-01-01, 2022-09-01)`, validation is
`[2022-09-01, 2022-11-01)`, and the final test is reserved. Every sensor uses
the same UTC boundaries. `chronological_split` removes labels whose target
crosses a boundary. The demo constructs no labels at or after November 1.
Current/lagged observations before training can supply historical context.

The headline validation comparison uses origins whose six-hour target is
inside validation for both horizons. This leaves 1,458 origins and reports
six excluded boundary origins separately. Within that schedule,
`evaluate_forecasts` uses the intersection of valid observed targets,
persistence predictions and every requested model's prediction. Each sensor
and horizon has its own scores. Finite negative model predictions are scored
without clipping; invalid observed/persistence concentrations are excluded.

`candidate_count = paired_count + excluded_count`. Per-row reasons and a JSON
`excluded_reason_counts` field explain exclusions. Reason counts can overlap
when several inputs are unusable. Missing model records exclude that candidate
for all methods. No common pairs produces an unavailable score, not zero error.
The current packaged validation has zero missing-data exclusions; tests exercise
missing/invalid readings, model rows and targets explicitly.

## Saved files and limitations

`predictions.csv` and `persistence.csv` retain separate outputs. `records.csv`
contains aligned targets, predictions, eligibility and reasons. `scores.csv`
contains MAE/RMSE, counts and provisional metadata. `excluded.csv` preserves
excluded evaluation rows; `boundary_exclusions.csv` records the origin-schedule
purge. `configuration.json` records dates, feature names and training counts.
The timing decorator logs success/failure and elapsed time without changing
return values or suppressing the original exception.

For the packaged sensor `147831`, the formal tree path reproduces the local
C configuration: one-hour MAE/RMSE about 1.1289/1.7461 and six-hour values
3.0078/4.2622 ug/m3. These are validation results, not final test results.
No improvement over persistence is claimed for the one-hour model.

Source observations remain unchanged. Forecasts use uncorrected `pm2.5_atm`;
calibration is unsupported here. All PurpleAir-dependent records and scores
remain `provisional`. Hourly concentrations are not converted directly to AQI.
Event and model-family comparisons remain in the local experiment reports.
