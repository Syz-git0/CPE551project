# Final checks and handoff

Shengyong Zhang · December 11, 2026

Email: szhang107@stevens.edu. Stevens ID: to be supplied.

I completed the data loading, alignment, dataset addition, queue replay and
exports. I also took over Rethick's forecasting, evaluation, timing, event,
next-day and plotting work. The forest connects to Christina's shared features
and rolling baseline. Christina handles the AQI/reference and video work.

Main commits: `6af6e46`, `426d61f`, `9295fdb`, `b445910`, `03c8080`, `a2c1642`.

## Verification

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

## Demo order

Christina records the explanation and demo. I can provide the screen recording.

1. Load data and show the daily comparison.
2. Show shared features, baselines and forest validation scores.
3. Show pooled models, queue/batch matches and event results.
4. Show hourly and next-day test scores, including the baseline comparison.

## Remaining items

I still need to provide my Stevens ID and confirm the contribution handoff.
Video review and the Unlisted link are pending. The repository was private on
December 11; data permissions and final public access still need confirmation.
I will check the final version before submitting the repository URL to Canvas.
