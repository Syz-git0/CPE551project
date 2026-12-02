# Week 3 local-model results

Group 21 · Shengyong Zhang · 2026-11-24

We compared Ridge, RandomForest and HistGradientBoosting with strict persistence.
All three trained locally with scikit-learn. RandomForest had the lowest
validation MAE and RMSE at both horizons and was frozen as the selected model.
**It did not beat persistence overall on the final test.**

The target is uncorrected `pm2.5_atm` in ug/m3 at sensor `147831`. Training uses
January–August 2022, validation September–October and test November–December.
Each evaluation split has 1,458 common pairs per horizon and no missing-data
exclusions; six boundary origins are reported separately. Settings and fitted
models were frozen before test inference, with no refitting or retuning.

We ran the hourly, event and next-day tests before we combined the Python modules.
The [selection record](results/week3/selection.json) lists the models and code hashes
for the hourly test. The notebook reads the saved scores from that run.

## What the results show

Mean validation MAE was 1.9993 for RandomForest, 2.0684 for HistGradientBoosting
and 2.2346 for Ridge. On the final test, RandomForest had the lowest one-hour
RMSE, but its MAE was slightly higher than persistence (1.8760 vs 1.8651).
Persistence was best at six hours on both metrics. We kept the validation
selection unchanged. Full concentration scores are in the appendix.

![Final test errors](results/week3/test_forecast_errors.png)

The event threshold is the training 90th percentile, 16.7397 ug/m3, strictly
exceeded. At six hours, RandomForest detected 8/22 validation episodes versus
persistence's 11/22. On the test it detected 20/37 versus 16/37, but produced
122 false-alarm hours versus 116 and missed 122 high hours versus 113.
At one hour it detected 28/38 test episodes versus 29/38. Concentration error
and episode detection measure different things; neither establishes a live
warning model. Signed lead is observed onset minus forecast issuance.

The next-day extension requires 24 valid future hours and 24 prior-day hours,
issued at 23:00 fixed UTC-08. It has 60 matched days per period. Validation
selected 100 tree iterations from 50/100. The tree improved validation MAE
(2.7253 vs 3.4726) but lost on the test (5.8721 vs 4.8981).

## Verification and limits

Before we combined the modules, 243 default tests and five optional neural tests passed. The
default suite also passed with neural imports blocked. A fresh notebook kernel
ran 12 code cells in 18.3 seconds, reusing fitted validation artifacts; 96 queue
predictions matched batch results using trailing 25-hour histories.
Training/validation model calls took 7.46 s for Ridge, 258.35 s for RandomForest
and 4.76 s for boosting: 270.57 s total, plus data loading and reporting.

On December 2, all 360 tests passed, including the optional neural tests.
All eight validation rows matched the published MAE and RMSE within 1e-12.
A fresh kernel executed all 16 nonempty code cells and displayed the saved final scores.

The old tree/Chronos/Graph test results were seen before Ridge and RandomForest
were added, so this revised test is not untouched. Dates remain provisional,
readings uncorrected and immediate observation availability assumed. No
uncertainty intervals or generalization beyond this study are established.
Data provenance and remaining calibration/use questions are in
[data_package.md](data_package.md).

Commands are in [reproduction.md](reproduction.md). Full predictions and fitted
models go to ignored `outputs/week3_local_validation/` and
`outputs/week3_local_test/`. The old comparison and its 17 unchanged artifacts
remain in [the historical report](week3_legacy_results.md).

## Appendix: saved results

### Validation

| Method | 1 h MAE | 1 h RMSE | 6 h MAE | 6 h RMSE |
|---|---:|---:|---:|---:|
| Persistence | 1.0960 | 1.7213 | 3.0837 | 4.4450 |
| Ridge | 1.1747 | 1.7582 | 3.2944 | 4.5839 |
| RandomForest | 1.0776 | 1.6784 | 2.9210 | 4.1942 |
| HistGradientBoosting | 1.1289 | 1.7461 | 3.0078 | 4.2622 |

### Final test

| Method | 1 h MAE | 1 h RMSE | 6 h MAE | 6 h RMSE |
|---|---:|---:|---:|---:|
| Persistence | 1.8651 | 3.1285 | 5.1945 | 7.8230 |
| Ridge | 2.1051 | 3.1926 | 6.1643 | 8.2886 |
| RandomForest | 1.8760 | 3.0478 | 6.2839 | 8.9436 |
| HistGradientBoosting | 2.2756 | 3.7945 | 6.7908 | 10.8589 |

The [frozen selection](results/week3/selection.json) records settings and hashes.
Detailed [validation events](results/week3/validation_event_summary.csv),
[test events](results/week3/test_event_summary.csv),
[next-day validation scores](results/week3/next_day_validation_scores.csv) and
[next-day test scores](results/week3/next_day_test_scores.csv) retain the full metrics.
See the [validation error plot](results/week3/forecast_errors.png),
[test prediction plot](results/week3/test_actual_predictions.png) and
[test episode plot](results/week3/test_event_results.png) for more detail.
