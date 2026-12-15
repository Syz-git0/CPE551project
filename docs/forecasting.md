# Public forecasting workflow

Shengyong Zhang · Group 21 · 2026-11-24

Christina Bennett · Group 21 · 2026-12-01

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

Christina’s build_feature_tables creates separate one-hour and six-hour targets for each UTC forecast origin. Target lags and distance-weighted nearby-sensor features use observations available at or before that origin. Missing neighbors and insufficient target history remain explicitly unavailable rather than being filled. The six-hour rolling-average baseline requires all six valid hourly readings ending at the origin; incomplete windows produce an unavailable prediction for both horizons. Training uses January–August 2022, and the shared comparison uses September–October 2022 validation origins whose targets remain within that period.


In the shared-feature comparison in main.ipynb, the random forest and six-hour rolling-average baseline use sensor 147831, the same validation origins and observed targets, and horizons of one and six hours. Each method is scored on the same 1,458 paired rows per horizon, with zero exclusions. The notebook displays the scores and four scatter plots. These results compare hourly PM2.5 concentrations, not daily AQI.

## Week 3 comparison

`main.ipynb` also compares Ridge, RandomForest and HistGradientBoosting locally
and checks queue forecasts against batch results. The default workflow validates
only; `include_test=True` enables the frozen test and next-day stage. See
[reproduction](reproduction.md), [results](week3_results.md) and
[data provenance](data_package.md).

## Interactive Sensor Map 

Interactive map created by Christina Bennett. The notebook generates the map with Folium using the selected sensor and reference locations and the eligible neighbors recorded by build_feature_tables.


To reproduce the interactive sensor map, install the root requirements.txt and run main.ipynb from the repository root through the sensor-map cell. That cell reads the packaged PurpleAir sensor coordinates, the selected EPA daily reference coordinates, and the neighbors selected by build_feature_tables. It writes code/airquality/sensor_map.html. Open that HTML file in a web browser ( an internet connection is needed for the OpenStreetMap tiles). **Dark blue** marks PurpleAir target 147831, **black** marks EPA site 06-075-0005 POC 3, and **steel blue** marks eligible nearby PurpleAir sensors. Click markers for identities and neighbor distances. The outlined circle shows the configured _5 km radius_.

## Particulate, feature, and baseline evidence


The particulate inheritance and subclass behavior are implemented in code/airquality/particulates.py and checked by tests/test_particulates.py. Geographic eligibility and inverse-distance weighting are implemented in code/airquality/features.py and checked by tests/test_spatial_lag_features.py. Forecast-origin pairing and prevention of future-data leakage are checked by tests/test_feature_causality.py. Complete rolling windows and unavailable predictions for missing hours or insufficient history are checked by tests/test_baseline_windows.py. All 60 tests in these four files passed.

Two functional loops are for lag in lag_hours in features.py’s build_feature_tables, which constructs features at each requested lag, and for lag in range(window_hours - 1, -1, -1) in baseline.py’s predict_rolling_average, which examines the hours in each baseline window. Two functional conditions are if min_neighbors > max_neighbors in build_feature_tables, which rejects an impossible neighbor requirement, and if complete[position] in predict_rolling_average, which permits a prediction only for a complete valid window.

## Mutable and immutable type evidence. 

In code/airquality/features.py, build_feature_tables creates the mutable list target_columns and changes it with target_columns.append(target_column). It also creates the mutable dictionary feature_columns and adds entries such as feature_columns[target_column] = .... The default lag_hours=(0, 1, 2, 3, 6, 12, 24) and horizons=(1, 6) are immutable tuples; max_distance_km=5.0 is a number, and feature="pm2.5_atm" is a string. In code/airquality/baseline.py, predict_rolling_average builds the mutable columns and reasons lists with .append(), while its default horizons=(1, 6) is a tuple. These are uses in functional code, not invented examples.
