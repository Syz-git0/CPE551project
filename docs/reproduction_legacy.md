# Historical neural-model reproduction

Group 21 · Shengyong Zhang · 2026-11-24

These commands apply to commit
`9a7c4f98800c7ed780b7006203a5d8672e387a57`. Use that checkout for the original
tree/Chronos/Graph study. Current local-model instructions are in
[reproduction.md](reproduction.md).

## Run in the historical checkout

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-models.txt
python code/check_data.py
python code/sync_epa.py
python code/main.py --output outputs/prepared_data
python code/download_chronos.py
python code/run_study.py --output outputs/week3_validation
python code/freeze_study.py outputs/week3_validation
python code/run_study.py --split test --output outputs/week3_test
python -m pytest -q
python code/execute_notebook.py
```

Use new output directories. For another run, choose a new validation directory
and selection path, then pass `--selection` to test. `--quick` cannot produce
final scores. Notebook reruns reuse verified artifacts; first runs train models.

Chronos downloads `amazon/chronos-2` revision
`29ec3766d36d6f73f0696f85560a422f50e8498c` into
`outputs/checkpoints/chronos-2`. Later inference uses local files. Pretraining
overlap with this dataset is unknown.

## Settings and saved results

The study uses sensor `147831`, one/six-hour PM2.5 forecasts and shared UTC
splits: January–August training, September–October validation and
November–December test. Features use current/past observations; preprocessing
uses training data only. Mean validation MAE selects the family, and validation
MSE selects the graph epoch. Test reuses frozen artifacts without refitting.

Exact settings and hashes are preserved in the archived
[validation configuration](results/week3/legacy_neural/validation_configuration.json),
[test configuration](results/week3/legacy_neural/test_configuration.json) and
[selection](results/week3/legacy_neural/selection.json).
The [historical report](week3_legacy_results.md) contains scores, events,
next-day means, runtime and queue verification.

The daily extension issues at 23:00 fixed UTC-08 and requires 24 valid target
hours and 24 prior-day hours. Dates remain provisional, readings are uncorrected,
and immediate observation availability is assumed. These are historical
simulations; data provenance and remaining limits are in
[data_package.md](data_package.md).
