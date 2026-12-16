# Week 3 reproduction

Group 21 · Shengyong Zhang · 2026-11-24

The default study compares Ridge, RandomForest and HistGradientBoosting with
persistence. All three train locally with scikit-learn. Use Python 3.14 and run
from the project root. Data sources and timestamp assumptions are in
[data_package.md](data_package.md).

## Run

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python code/run_study.py check-data
python code/sync_epa.py
python code/main.py --output outputs/prepared_data
python code/run_study.py --output outputs/week3_compact_validation
python -m pytest -q
python code/run_study.py notebook
```

Study output directories must be new. Keep failed-run logs and use a new
`--output` to retry. `--quick` is an integration check and cannot be frozen.
On Windows, use `.venv\Scripts\python.exe` or activate the project environment
as shown in the README.
`requirements.txt` is the only install file; it also lists optional neural packages.

`airquality.models` contains the three local forecasters. `airquality.study`
handles experiments, frozen selections, reports and the notebook workflow.
Data and labels live in `airquality.model_data`; queue forecasts share the
existing `airquality.replay` module. Neural experiments are kept together in
`code/optional/neural_models.py` and loaded only when requested.

Current validation runs use `outputs/week3_compact_validation/`. The original
hourly study used `outputs/week3_local_*`. Its frozen record contains the code
and model hashes from that run.

The notebook trains the models if needed. Before reusing a validation run, it
checks the code and data hashes and installed model package versions. Move an
outdated `outputs/week3_compact_validation/` folder aside before rerunning the
notebook. It compares 96 queue predictions with the batch results using 25
hours of history. The last cell reads the saved hourly test and next-day
validation and test scores from `docs/results/week3/`.

## Regenerate the test and next-day results

Freeze validation before an explicitly requested test run. Test inference reuses
the fitted models without refitting:

```bash
python code/run_study.py freeze outputs/week3_compact_validation --output outputs/week3_compact_selection.json
python code/run_study.py --split test --selection outputs/week3_compact_selection.json --output outputs/week3_compact_test
```

The frozen record checks settings, code, data, scores and fitted artifacts. It
also checks the installed NumPy, pandas, scikit-learn, SciPy, joblib and
threadpoolctl versions against the validation environment. Annotation-only hash
updates retain the original hashes and an AST equivalence record in
`annotation_update`. Changed inputs require a new validation run and selection
path. Custom settings must match between validation and test commands.

To regenerate the next-day study after the commands above, open `python` in the
activated environment from the project root and run these lines. The workflow
reuses the fitted hourly checkpoints, checks the test replay, and writes the
new next-day scores under `outputs/week3_compact_next_day/`.

```python
from pathlib import Path
import sys

project_root = Path.cwd()
sys.path.insert(0, str(project_root / "code"))
from main import load_project_data
from airquality.study import run_week3_workflow

purpleair, _, _ = load_project_data(project_root / "data")
results = run_week3_workflow(purpleair, project_root, include_test=True)
```

## Packaged-data check

On December 2, 2026, we followed the README on an Apple silicon Mac running
macOS 27.2.1. We used a local clone of `b445910` with the pending shared-feature
changes to the forecaster, tests and notebook. We started with the tracked
data files, no prior outputs and a new Python 3.14.7 environment.
The run used NumPy 2.5.4, pandas 3.1.1, scikit-learn 1.9.1, matplotlib 3.11.2,
ipykernel 7.4.0 and pytest 9.2.0.

| Step | Result |
|---|---|
| Check and load data | All 11 SHA-256 checks passed. The loader read eight EPA ZIPs and found 12,430 valid hourly pairs and 350 complete pairs across 361 selected daily reference dates. |
| Run the notebook | 17 nonempty code cells ran in 305.6 seconds. The pooled models trained from scratch. All 96 queue predictions matched the batch run. |
| Run the default tests | 354 passed, 2 skipped and 5 optional neural tests deselected. |
| Install the optional packages and run `python -m pytest -q -rs --neural-models` | 359 passed and 2 skipped. Both skips require a historical EPA file outside the data package. |

In the development checkout, the historical EPA file was available and all 361
tests passed with the same test switch.

We recalculated the shared-feature, pooled hourly and next-day MAE and RMSE
from the paired prediction rows and checked the rounded values in the reports.
All eight pooled validation rows from the fresh run matched the published
scores within 1e-12. We checked the event counts against the hourly and episode
records. The six published validation and test figures matched the replotted
figures pixel for pixel, as did the three figures in the historical appendix.
The notebook displayed the same numerical results in the new folder. Only the
paths and training log changed.

The daily AQI comparison produced 569 dates, including 350 eligible pairs and
219 unavailable days. The separate county context table contained 364 dates.
We read the saved hourly and next-day test scores from the original study.
This run covered macOS. Windows remains unverified.

## December 11 follow-up

We repeated the packaged-data run from `f67ff9c` with the restored model/replay
notebook sections and the missing-reference regression collected by pytest.
A new default-only environment ran all 18 nonempty notebook cells and passed
360 tests, with two historical-data skips. Fixed-setting hourly and next-day
test inference reproduced the published results. The optional neural contracts
were checked separately in the development environment. See
[final verification and handoff](final_verification.md) for the recorded
commands, comparisons and remaining submission items.

## Study setup

We train on January–August 2022, validate on September–October and test on
November–December, using UTC boundaries. Origins and targets stay in their
split. Training pools 112 sensors; evaluation uses sensor `147831`, uncorrected
`pm2.5_atm` in ug/m3, at one and six hours.

All models share current/past local and neighbor features described in
[forecasting.md](forecasting.md). Imputation and scaling use training rows only.
Persistence requires the reading exactly at issuance; scoring uses common valid
cases and reports exclusions. Mean validation MAE across horizons selects the
learned model. Seed is 42 and CPU threads 4. Detailed settings are below.

**Prior test exposure:** the old tree/Chronos/Graph test results were seen before
Ridge and RandomForest were added. This revised test is not untouched.
Dates remain provisional, readings are uncorrected, and observations are assumed
available immediately. See [results and limitations](week3_results.md).

## Optional experiments

Chronos and Graph remain outside the default dependencies and model list:

```bash
python -m pip install torch==2.15.0 chronos-forecasting==2.3.2 transformers==5.23.0
python code/run_study.py download
python code/run_study.py --models tree chronos graph --output outputs/optional_neural_validation
python -m pytest -q --neural-models tests/test_optional_neural.py
```

Only the optional downloader fetches weights. Default tests deselect five neural
contracts; those contracts use synthetic data and no downloads. Exact historical
test reproduction uses the commit in [reproduction_legacy.md](reproduction_legacy.md).

## Appendix: model settings

| Model | Settings |
|---|---|
| Ridge | Median imputation, empty columns kept as zero, standardization; alpha 1.0, LSQR tolerance 1e-6. Coefficients are per feature standard deviation; predictions are not clipped. |
| RandomForest | Median imputation; 100 trees, depth 16, minimum 20 samples per leaf, 25% bootstrap rows per tree, all features per split. |
| HistGradientBoosting | 100 iterations, learning rate 0.05, 31 leaves, minimum 20 samples per leaf, L2 1.0, no early stopping; native NaN handling. |
