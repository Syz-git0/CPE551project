# Part 1 and Part 2 implementation mapping draft

Christina Bennett | 12-14-2026

Group 21. Based on our original proposal's Section 2 and Section 3. This maps implemented project evidence; the final submission audit will check it against the Dr. Min Song's grading instructions. The current connected `main.ipynb` completed Run All Cells without a traceback.

## Part 1

| Proposal item | Implemented component and evidence | Relevant tests |
| --- | --- | --- |
| 1. Classes, composition, inheritance | `AirQualityDataset` in `code/airquality/dataset.py`; `AQIValidator` contains a dataset and reference values in `code/airquality/aqi_validator.py`; `ParticulateSubstrate` and its EPA and PurpleAir subclasses are in `code/airquality/particulates.py`. The particulate classes are used by the AQI pipeline. | `test_dataset.py`, `test_aqi_validation.py`, `test_particulates.py` |
| 2. Averaging and AQI functions | `calculate_window_average` and `convert_pm25_to_aqi` in `code/airquality/aqi.py`; daily eligible concentrations are converted to PM2.5 AQI sub-indices in the validation pipeline. | `test_aqi_precision.py`, `test_aqi_validation.py` |
| 3. Libraries | NumPy and pandas load and process readings and tables; scikit-learn supplies the notebook's random forest; matplotlib produces the comparison plots. Folium produces the interactive sensor map. | `test_data_io.py`, `test_spatial_lag_features.py`; notebook outputs demonstrate plotting |
| 4. Exceptions and pytest | AQI calculations reject empty, nonnumeric, invalid, and incomplete inputs with useful exceptions. Particulate validation rejects incompatible metadata and concentrations; feature and baseline functions identify missing history. | `test_aqi_precision.py`, `test_reference_agreement.py`, `test_particulates.py`, `test_baseline_windows.py` |
| 5. Data, exports, plots | Dataset and EPA loaders, preprocessing, `code/airquality/reference_agreement.py`, forecasting evaluation, and `main.ipynb` produce identifiable daily comparisons, errors, forecast results, and figures. County AQI is context, not a PM2.5-only reference target. The supported comparison period is the actual overlapping data period; unsupported BAAQMD inputs are not claimed as modeled data. | `test_data_io.py`, `test_epa_files.py`, `test_epa_daily.py`, `test_epa_hourly.py`, `test_preprocessing.py`, `test_reference_agreement.py` |
| 6. Loops and conditions | `build_feature_tables` loops over requested lags and validates neighbor limits; `predict_rolling_average` loops over exact historical hours and allows a prediction only for a complete valid window. AQI conversion selects breakpoint ranges. | `test_spatial_lag_features.py`, `test_feature_causality.py`, `test_baseline_windows.py`, `test_aqi_precision.py` |
| 7. Mutable and immutable types | In `features.py:build_feature_tables`, `target_columns` is appended to and `feature_columns` is updated. Its lag and horizon defaults are tuples, `max_distance_km` is a number, and `feature` is a string. `baseline.py:predict_rolling_average` appends to its `columns` and `reasons` lists. | `test_spatial_lag_features.py`, `test_baseline_windows.py` |
| 8. Special methods/operators | `AirQualityDataset` special-method behavior is covered by the dataset implementation and addition tests. Confirm the exact `__str__` and `__add__` behavior against the current source before the final grading audit. | `test_dataset.py`, `test_dataset_addition.py` |
| 9. Documentation | Module and function docstrings and comments appear in the AQI, particulate, feature, and baseline modules. The repository's README and `docs/` record data, interfaces, limitations, setup, and reproduction. | Documentation inspection; relevant behavior tests above |
| 10. Standalone guards and notebook | `features.py` and `baseline.py` have `if __name__ == "__main__":` entry points; `main.ipynb` imports and connects supporting modules. `particulates.py` is an imported support module with no standalone entry point. | `test_feature_causality.py`, `test_spatial_lag_features.py`, `test_baseline_windows.py`; successful notebook run |

## Part 2

Our proposal explicitly names Components 2, 3, 4, 8, and 10.

| Proposal component | Implemented evidence | Relevant tests |
| --- | --- | --- |
| 2. Built-in modules | This project uses JSON for data/configuration records, a chronological queue for replay, and elapsed-time measurement for forecasting runs. Will confirm the exact queue and timer function names in the current source during the final audit. | `test_data_io.py`, `test_replay.py`, `test_evaluation.py` |
| 3. Generator (`yield`) | The historical replay streams timestamped observations chronologically into the connected workflow. Will confirm its generator function name in the current source during the final audit. | `test_replay.py` |
| 4. `map()` | The AQI validation program consumes `map()` results over eligible daily concentration averages and records the resulting PM2.5 AQI sub-indices. Hourly forecasts are not labeled official daily AQI. | `test_aqi_precision.py`, `test_aqi_validation.py`, `test_reference_agreement.py` |
| 8. Decorator | The forecasting workflow records elapsed time and success/failure while preserving errors. Will confirm the decorator's exact module and function name in the current source during the final audit. | `test_evaluation.py`, `test_week3_pipeline.py` |
| 10. Linear data structure | Historical replay uses a bounded recent-observation queue to advance forecast windows. Will confirm the exact queue construction and bound in the current source during the final audit. | `test_replay.py` |

## Current verification

The AQI/reference test pair passed with 26 tests. The particulate, spatial-feature, causality, and baseline-window test group passed with 60 tests. The current connected notebook completed Run All Cells, including the matched random-forest/rolling-baseline comparison and interactive sensor map. These are Christina's observed checks; Shengyong's separately dated verification remains in `docs/final_verification.md`.
