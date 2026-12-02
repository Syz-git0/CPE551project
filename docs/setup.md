# Setup and data preparation

Group 21 · Shengyong Zhang · 2026-11-18

Run commands from the cloned project root. The code locates the packaged data relative to the repository, so no personal filesystem paths are needed. Python 3.14.7 was used for the current verification; exact package versions are pinned in `requirements.txt`.

## macOS

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m ipykernel install --user --name group21-air-quality --display-name "Group 21 Air Quality"
python code/sync_epa.py
python code/main.py
python -m pytest -q
```

## Windows PowerShell

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m ipykernel install --user --name group21-air-quality --display-name "Group 21 Air Quality"
.\.venv\Scripts\python.exe code\sync_epa.py
.\.venv\Scripts\python.exe code\main.py
.\.venv\Scripts\python.exe -m pytest -q
```

The Windows commands use the environment's interpreter directly and do not require shell activation. Windows execution still needs independent verification.

## Notebook

Open the root `main.ipynb` in VS Code with Python and Jupyter extensions, select **Group 21 Air Quality**, and run all cells in order. The initial cell accepts execution from the project root or its `code/` folder. The notebook imports the loaders, preprocessing functions and replay module; it does not contain duplicated implementations. Other group members can add their own sections after the published data outputs.

The current notebook demonstrates real-data loading, hourly alignment, environmental validity fields, fixed-standard-day concentration comparisons, dataset addition, historical replay and the formal tree/persistence validation comparison. The future `AQIValidator` remains separate integration work. See [forecasting](forecasting.md) for the public interfaces, matching-case exclusions and the standalone `python code/forecast_demo.py` command. The Week 3 three-family workflow evaluates the final test only after freezing
validation choices. Install `requirements.txt` and follow
[reproduction](reproduction.md) for the complete notebook and final results.

## Packaged inputs

PurpleAir files are `data/PurpleAirSF-1H/data.npz`, `IDs.json` and `sensor_loc.csv`. The loader opens the `data` array inside the NPZ directly. Its shape is `(112, 13633, 19)`; no manual extraction is needed.

The eight EPA ZIP files live in `data/epa/`. Exact archive/internal filename pairs come from [the source inventory](../epa_inventory/epa_source_inventory.md), and extraction provenance is recorded in [the supplied manifest](../data/epa/data_manifest.md). Five archives contain 2022 daily observations and three contain SF hourly observations for 2021–2023. `sync_epa.py` checks the pairs without downloading or extracting anything. The default command does not use the older `data/EPA2022/` manifest or the ignored `data/archive/` contents.

If an input is missing, fetch the supplied repository files. Do not replace an SF subset with a nationwide ZIP under the subset's name. [PurpleAir provenance and reuse notes](purpleair_data.md) and [EPA loading details](epa_data.md) describe coverage and selection limits.

The main command reports each archive, overlap and quality counts, daily comparison counts, and an eight-step replay. With the default sensor `147831` and `pm2.5_atm`, the packaged snapshot has 13,229 shared timestamps, 12,430 valid hourly pairs, and 350 valid PurpleAir/reference daily pairs among 361 selected reference dates. PurpleAir timestamps remain provisional. Differences between measurement definitions and calibrations remain unresolved.

It also saves the hourly alignment, daily concentrations and reference comparison
to `outputs/prepared_data/`. Each CSV has a `.metadata.json` file with row counts,
measurement attributes, missing-value policy and a SHA-256 checksum. Source files
are unchanged. Use `python code/main.py --output outputs/my_prepared_data` to select
another output folder; rerunning replaces files in that folder.

## Verified environment

The installed versions checked on 2026-11-18 are Python 3.14.7, NumPy 2.5.4, pandas 3.1.1, scikit-learn 1.9.1, matplotlib 3.11.2, folium 0.20.0, pytest 9.2.0 and ipykernel 7.4.0. `ipykernel` supplies the notebook kernel; VS Code supplies the notebook UI. No separate JupyterLab installation is required for that workflow.
