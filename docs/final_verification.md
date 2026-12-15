# Final checks and handoff

Shengyong Zhang · 12-11-2026 | Christina Bennett · 12-14-2026

**Email:** szhang107@stevens.edu - Stevens ID: 20044294 | **Email:** cbennett1@stevens.edu - Stevens ID: 20052422



Shengyong built the PurpleAir and EPA loading, alignment, and export workflows.
He added support for combining compatible datasets and implemented historical
replay with a bounded queue. All 96 replay predictions matched the batch
predictions at the 1-hour and 6-hour horizons.

He compared Ridge, random forest, and histogram gradient boosting against
persistence, recorded prediction errors and model runtimes, and evaluated
high-PM2.5 events and next-day forecasts. He also trained a separate forest
using Christina's shared features and compared it with her rolling-average
baseline. The [saved scores and plots](week3_results.md) and
[reproduction steps](reproduction.md) document this work.

Shengyong Zhang Main commits: `6af6e46`, `426d61f`, `9295fdb`, `b445910`, `03c8080`, `a2c1642`.
Christina Bennett Main commits include `946f10b` (AQI precision), `8613dd0`
(reference agreement), `c511a7f` (particulate tests), `9a58017` (spatial lags),
`b093515` (rolling baseline), `e798317` and `28f36e7` (notebook comparisons),
`40d126a` (documentation), and `7fac0fb` (sensor map rendering).

## December 11 verification

I checked `f67ff9c` with the restored notebook sections and AQI test correction
in a new Python 3.14.7 environment using the packaged data and default dependencies.
All 11 input hashes matched. The notebook ran 18 code cells in 318.7 seconds.
Default tests: 360 passed, 2 historical-data skips and 5 optional tests deselected.
The five optional tests passed separately in the development environment.

Validation and test predictions, scores, events and next-day results matched
the saved records within 1e-12. All six main charts matched pixel for pixel.
The settings were unchanged. Details are in
[verification.json](results/week3/verification.json), under `final_verification`.
The test period was previously seen; dates remain provisional and readings
uncorrected.

## December 15 review fixes and verification

We reran the study on macOS with Python 3.14.7 in a fresh copy containing the
packaged data and no prior outputs. All 11 data hashes matched. The loader
produced 12,430 valid hourly pairs and 350 eligible daily pairs.

| Check | Result |
|---|---|
| Notebook | All 20 code cells ran in 325.3 seconds, including fresh training for the pooled validation run. |
| Shared-feature forest | Validation MAE/RMSE matched the README at both horizons, with 1,458 paired cases per horizon. |
| Default tests | 365 passed, 2 skipped for missing historical EPA data, and 5 optional tests deselected. Joblib emitted one CPU detection warning. |
| Optional neural tests | All 5 passed when run separately. |
| Frozen hourly and next-day test | The regenerated score and event tables matched the saved tables within `1e-12`. All six pooled figures matched pixel for pixel. |
| Historical queue | All 96 replay predictions matched batch predictions in each of validation and test. |
| Windows portability | Regression tests checked POSIX paths, reordered manifests and Windows-style selection paths. A checkout with Git line-ending conversion preserved checksummed bytes. The Windows CI job is configured and awaits an actual Windows run. |

## Demo order

Christina records the explanation and demo, Christina will also provide the screen recording and live deonstrations.

1. Load data and show the daily comparison.
2. Show shared features, baselines and forest validation scores.
3. Show pooled models, queue/batch matches and event results.
4. Show hourly and next-day test scores, including the baseline comparison.

Christina Bennett — implementation and verification
Christina completed her AQI/reference responsibilities and took over Paul’s particulate, feature, baseline, and sensor-map responsibilities. The work below covers Weeks 1–3 completed so far; Weeks 4–6 are not claimed here.

Week 1: Documented the EPA/reference inventory, required comparison fields, AQI breakpoint and averaging conventions, and the AQIValidator data contract; implemented code/airquality/aqi.py and its tests; inspected the loader’s reference metadata. Implemented the particulate class hierarchy and measurement validation in code/airquality/particulates.py, with tests/test_particulates.py, and documented geographic coverage and the planned feature/baseline interface.

Week 2: Implemented code/airquality/aqi_validator.py and the real-data validation pipeline in code/aqi_validation_demo.py, including identifiable daily comparisons and AQI conversion of eligible averages. Added AQI tests, notebook results, and reference documentation. Connected the particulate types to the pipeline; implemented causal target-lag, distance-weighted neighbor, and weather-availability features in code/airquality/features.py, and the complete-window rolling baseline in code/airquality/baseline.py. Added feature, timing, spatial, and baseline tests and connected these components to main.ipynb.

Week 3 to date: Exported identifiable 2022 daily reference comparison records and agreement summaries, addressed missing and invalid values and AQI boundaries, and verified the AQI/reference notebook sections. Compared the random forest and rolling baseline on identical validation cases for both forecast horizons, added four scatter plots, and created the interactive sensor map of the PurpleAir target, EPA reference, and eligible neighbors. Documented reproduction and implementation evidence in docs/forecasting.md.

Verification performed by Christina: tests/test_aqi_precision.py and tests/test_reference_agreement.py passed together (26 passed). tests/test_particulates.py, tests/test_spatial_lag_features.py, tests/test_feature_causality.py, and tests/test_baseline_windows.py passed together (60 passed). The current connected main.ipynb completed Run All Cells without a traceback, including the comparison and interactive map. The 2022 daily reference analysis reported 350 paired days; its timestamps remain labeled provisional. The matched forest/baseline validation comparison used 1,458 paired rows per horizon with zero exclusions.

Commit evidence: Christina’s c511a7f committed the 43 particulate tests. 

## Remaining items

Shengyong still needs to confirm the contribution handoff.
Christina still needs to film and edit the Youtube video, as well as create and display the live demonstration. 
Video review and the Unlisted link are pending. The repository was private on
December 11; data permissions and final public access still need confirmation.
I will check the final version before submitting the repository URL to Canvas.
