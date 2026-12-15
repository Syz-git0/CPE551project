# Public Forecasting Workflow

**Shengyong Zhang**| Group 21 | 2026-11-24|

**Christina Bennett**| Group 21 | 2026-12-01|


Our forecasting demo uses the reviewed tree DataFrame API and strict persistence. Please install the dependencies listed in the root `requirements.txt`, then run these commands from the project root:

```bash
python code/forecast_demo.py
python -m pytest -q
```

We train the demo on January through August 2022 and evaluate it on September and October 2022. Every sensor follows the same UTC split boundaries, and we remove targets that cross a boundary. The demo writes its results to `outputs/forecasting_validation/`. You can choose another folder with `--output`; running the demo again replaces the results in that folder.

## Inputs and Prediction

`prepare_forecast_inputs` builds separate feature, target, and observation tables for the gradient boosting demo. We use current PM2.5, readings lagged by 1, 3, 6, and 24 hours, complete six-hour and 24-hour rolling statistics, humidity, temperature, pressure, coordinates, and five-neighbor history. Neighbor features include 0-, 1-, and 6-hour lags, a mean, a valid-reading count, and the difference from the local reading. Missing hours and incomplete windows remain `NaN`. If we add custom features, they must also use only information available at the forecast origin.

`fit_forecaster(..., model_name="tree")` fits one HistGradientBoosting model per horizon and stores its feature schema and training counts. The model handles partially missing feature values directly. We score the validation period after training without refitting. `predict_forecasts` does not read target values, and it marks rows with missing or entirely missing features as unavailable. `predict_persistence` requires a finite, nonnegative reading at the forecast origin and reports that reading's source time and age. Our [forecasting interface](forecasting_interface.md) documents the complete table schemas.

## Evaluation and Outputs

We use the same schedule for both horizons, bounded by the six-hour target. It contains 1,458 validation origins, and we report six boundary origins separately. Scores use cases with valid targets and predictions for the same sensor and horizon. We do not clip negative model predictions. Invalid targets and persistence readings are excluded, and a missing model prediction removes that case from every method's common comparison. If no common cases remain, the score is marked unavailable.

For each group, `candidate_count = paired_count + excluded_count`. We save model and baseline predictions separately, along with aligned comparisons in `records.csv`, MAE and RMSE in `scores.csv`, and `excluded.csv`, `boundary_exclusions.csv`, and `configuration.json`. Each excluded row keeps its reason. Because one row can have several reasons, the `excluded_reason_counts` can overlap. The timing decorator records elapsed time and success or failure while preserving the underlying error.

For sensor `147831`, the tree's validation MAE and RMSE are 1.1289 and 1.7461 µg/m³ at one hour, and 3.0078 and 4.2622 µg/m³ at six hours. Its one-hour error is higher than persistence. We use uncorrected `pm2.5_atm` readings and label their dates `provisional`. These predictions describe hourly PM2.5 concentrations; converting a concentration to daily AQI requires an eligible daily average.

## Shared Features and Rolling Baseline

Christina Bennett implemented the spatial and lagged features and the six-hour rolling-average baseline used in our connected notebook. When we run the repository-root `main.ipynb`, we can see these components working with packaged PurpleAir observations and Shengyong's aligned observation stream. The notebook shows the selected neighbors, weather coverage, feature and target rows, baseline predictions, matched scores, and four comparison scatter plots.

### Feature Selections and Outputs

Our demonstration targets PurpleAir sensor `147831` and its uncorrected `pm2.5_atm` concentration in µg/m³. `build_feature_tables` returns two separate tables. The numeric feature table is indexed by `sensor_id` and UTC `forecast_origin`. The target table identifies each sensor, forecast origin, target time, and horizon. For an origin at time `t`, we pair the one-hour horizon with the observation at `t + 1 hour` and the six-hour horizon with the observation at `t + 6 hours`. Future target readings never enter the features.

By default, we request target-history lags of 0, 1, 2, 3, 6, 12, and 24 hours. We exclude the target sensor from its own neighbor set, reject invalid coordinates, and select up to five eligible sensors within 5 km. A neighbor aggregate requires at least one available neighbor. Inverse-distance weighting uses a 0.001 km denominator floor for colocated sensors, then renormalizes the weights over neighbors with valid readings at the requested time. The arguments `max_distance_km`, `max_neighbors`, `min_neighbors`, `lag_hours`, `horizons`, and `forecast_origins` let us control these selections.

At every origin, we use readings available at that time or earlier. If an hour is missing, target history is insufficient, or too few neighbors have valid readings, the affected feature stays unavailable. Neighbor counts and history-completeness indicators make those gaps visible. We match supported humidity, temperature, and pressure readings at the origin and retain availability flags and coverage metadata. Wind speed, wind direction, and precipitation are unsupported fields in this feature workflow, so we do not invent values for them.

To run the standalone feature demonstration on Mac, please activate the project environment and enter this command from the repository root:

```bash
PYTHONPATH=code python -m airquality.features --sensor-id 147831
```

You will see the feature and target table shapes, horizons, selected neighbors, weather coverage, and example rows. The command also generates feature, target, and metadata results under `outputs/features/`. In `main.ipynb`, we use the chosen validation origins and check the tables against the aligned observations.

### Rolling Baseline Selections and Outputs

Our rolling baseline consumes the aligned, quality-filtered concentration stream. With `window_hours=6`, `predict_rolling_average` requires six valid hourly readings ending at forecast origin `t`. It uses their mean to predict the concentrations at both `t + 1 hour` and `t + 6 hours`. No later reading contributes to that mean. If a required hour is missing or invalid, we report an unavailable prediction instead of averaging a shorter window.

To run its standalone demonstration on Mac, please activate the project environment and enter:

```bash
PYTHONPATH=code python -m airquality.baseline --sensor-id 147831 --window-hours 6
```

Each result identifies its sensor, forecast origin, target time, horizon, prediction, units, window bounds, counts of valid, missing, and invalid hours, prediction status, and status reason. An available `baseline_prediction` is an hourly PM2.5 concentration forecast in µg/m³. An unavailable row explains why we could not form one. Generated results are saved under `outputs/rolling_baseline/`.

Our notebook also trains a random forest on Christina's shared features. We compare it with the six-hour rolling average using the same sensor, September through October 2022 validation origins, observed target times, and one-hour and six-hour horizons. Each method has 1,458 paired rows per horizon and zero exclusions in this shared comparison. The notebook displays the scores and four scatter plots. These results concern hourly PM2.5 concentrations, not daily AQI. Strict persistence remains a separate baseline. See the [shared feature results](forecasting_interface.md#week-2-shared-features-and-baseline).

## Week 3 Comparison

`main.ipynb` also compares Ridge, RandomForest and HistGradientBoosting locally,
checks queue forecasts against batch results, and displays the saved hourly
test and next-day scores. The reproduction instructions show how to regenerate
test and next-day outputs using the frozen study workflow. See
[reproduction](reproduction.md), [results](week3_results.md) and
[data provenance](data_package.md).

## Interactive Sensor Map

Christina Bennett created the Folium map in `main.ipynb`. We use the selected PurpleAir target, the EPA daily reference monitor, and the eligible neighbors recorded by `build_feature_tables`, so the map reflects the feature selection used in our program. Dark blue identifies target sensor `147831`, black identifies EPA site `06-075-0005`, POC 3, and steel blue identifies nearby PurpleAir sensors. Clicking a marker shows its identity and, for a neighbor, its distance from the target. The outlined circle shows the demonstrated 5 km radius.

To reproduce it, please install the root `requirements.txt`, open `main.ipynb` from the repository root in Jupyter or VS Code, select the project Python kernel, and run the feature section before the map cell. That cell displays the map and saves `code/airquality/sensor_map.html`. You can open the generated HTML file locally in a web browser, or [view the saved notebook in nbviewer](https://nbviewer.org/github/Syz-git0/CPE551project/blob/main/main.ipynb). An internet connection is needed for the OpenStreetMap background tiles.

The markers show selected locations rather than changing pollution levels. If we change the feature selection's maximum distance from 5 km, we must also update the map circle before using it to explain neighbor eligibility.

## Particulate, Feature, and Baseline Evidence

Our particulate inheritance and subclass behavior are implemented in `code/airquality/particulates.py` and checked by `tests/test_particulates.py`. We implement geographic eligibility and inverse-distance weighting in `code/airquality/features.py`, with checks in `tests/test_spatial_lag_features.py`. `tests/test_feature_causality.py` verifies origin-to-target pairing and checks that future observations cannot enter earlier features. `tests/test_baseline_windows.py` checks complete rolling windows and unavailable predictions when readings or history are insufficient. All 60 tests in these four files passed in our recorded run.

Two of our functional loops appear in `build_feature_tables` and `predict_rolling_average`. In `features.py`, `for lag in lag_hours` constructs features at each requested lag. In `baseline.py`, `for lag in range(window_hours - 1, -1, -1)` examines the hours needed for each baseline window. The condition `if min_neighbors > max_neighbors` rejects an impossible neighbor requirement. The condition `if complete[position]` allows a baseline prediction only when its entire window is valid.

We also use mutable and immutable values in the working feature and baseline logic. `build_feature_tables` adds names to its `target_columns` list with `.append()` and stores feature values in its `feature_columns` dictionary. Its default `lag_hours=(0, 1, 2, 3, 6, 12, 24)` and `horizons=(1, 6)` are tuples, while `max_distance_km=5.0` is a number and `feature="pm2.5_atm"` is a string. `predict_rolling_average` builds mutable lists for columns and reasons and uses a tuple for its default horizons.

## Interpretation and Limitations

A sensor can be geographically eligible without having a valid observation at every hour. We use availability counts and status fields to show whether its reading contributed to a feature or prediction. PurpleAir dates and dependent results remain provisional, and `pm2.5_atm` readings are uncorrected. Missing history and incomplete averaging windows stay identified rather than being silently filled. Our one-hour and six-hour predictions are hourly concentrations. A daily PM2.5 AQI sub-index requires an eligible daily average and the documented breakpoint convention.
