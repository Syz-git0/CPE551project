## Air Quality & PM2.5 - Programming & Predictive Modeling of Environmental Harm & Human Health

**Group 21 CPE-551-WS1**

**Christina Bennett**| cbennett1@stevens.edu | ID: 20052422| 
                            

**Shengyong Zhang**| szhang107@stevens.edu | ID: 20044294 | 


## Project Audience, Description, Functionalities, & Overview, 

Christina Bennett and Shengyong Zhang have developed a Python program to analyze historical **San Francisco** air quality and forecast fine particulate matter (**PM2.5**) concentrations. Our project investigates whether forecasts made before elevated pollution occurs can provide useful advance information for residents, community organizations, and air-quality analysts. We evaluate prediction error and the timing of forecasts.

### Our Problem 

PM2.5 consists of fine airborne particles that can be inhaled deep into the lungs. Pollution can vary by hour and location, so knowing only a daily air-quality category may not show when a shorter period of elevated PM2.5 occurs. People planning travel, work, or outdoor activities benefit from information available before exposure. Thus, our program studies historical measurements and evaluates one-hour and six-hour forecasts to assess the potential for earlier pollution warnings.

### What Our Program Does

Our program reads packaged PurpleAirSF-1H observations, sensor metadata, and EPA monitoring records. It validates measurement types, units, coordinates, and concentrations, aligns compatible observations, and identifies missing or incomplete data. Our program also constructs forecast features from a target sensor's past readings, distance-weighted readings from eligible nearby sensors, and supported humidity, temperature, and pressure readings. Our Jupyter notebook displays the target, EPA reference monitor, and selected neighboring sensors on an interactive map.

Our programs forecasting models predict hourly PM2.5 concentrations _one_ and _six_ hours ahead. We compare predictions with persistence and a six-hour rolling-average baseline on _matched observations, forecast origins, target times, and horizons._ Chronological training, validation, and test periods help keep future observations out of forecast inputs. **The results include mean absolute error (MAE), root mean squared error (RMSE), plots, elevated-event analysis, next-day analysis, and historical replay.**

We've created a separate daily validation workflow that forms eligible daily PM2.5 concentration averages, converts them to PM2.5 AQI sub-indices using documented EPA breakpoints, and compares compatible records with an EPA reference monitor. County AQI is shown separately as context. This program distinguishes hourly concentration forecasts, rolling concentration trends, daily PM2.5 sub-index values, and contextual county AQI.

### What is “Good” & What Is “Hazardous”?

#### EPA AQI and Daily PM2.5 Categories Applicable to San Francisco

Our program uses EPA's AQI framework when interpreting _compatible_ observations. The table below presents the updated EPA PM2.5 breakpoints effective May 6, 2024. PM2.5 concentrations are **24-hour averages in µg/m³**, not individual hourly readings. AQI is unitless.

| Category | AQI range | Daily PM2.5 concentration (µg/m³) |
| --- | --- | --- |
| Good | 0–50 | 0.0–9.0 |
| Moderate | 51–100 | 9.1–35.4 |
| Unhealthy for Sensitive Groups | 101–150 | 35.5–55.4 |
| Unhealthy | 151–200 | 55.5–125.4 |
| Very Unhealthy | 201–300 | 125.5–225.4 |
| Hazardous | 301–500 | 225.5–325.4 |

These national categories also apply in **San Francisco**. _Using the same AQI scale does not make measurements from different instruments interchangeable._ The historical daily comparisons identify the breakpoint convention they use.

**Authoritative AQI sources:** [Air Quality Index basics](https://www.airnow.gov/aqi/aqi-basics/), [Bay Area air-quality information](https://www.baaqmd.gov/About-Air-Quality/Air-Quality-Forecast), and [EPA AQI for particulate matter](https://www.epa.gov/system/files/documents/2024-02/pm-naaqs-air-quality-index-fact-sheet.pdf).

### Data Sources and Study Scope

Our project uses **PurpleAirSF-1H** observations and sensor metadata, **Environmental Protection Agency (EPA)** AirData records, and **Bay Area Air Quality Management District (BAAQMD)** information for context. PurpleAirSF identifies 112 sensors, 13,633 hourly positions, and 19 measurement fields. The EPA selections include 2022 PM2.5 FRM/FEM mass (parameter 88101), non-FRM/FEM mass (88502), PMc mass (86101), PM2.5 speciation, county AQI, and hourly parameter 88101 records for 2021–2023. PMc and speciation describe different measurements and they are not interchangeable PM2.5 mass targets.

This repository includes San Francisco County subsets extracted from the original 2021, 2022, and 2023 EPA hourly 88101 CSVs. We've filtered on California state code `06` and San Francisco County code `075`, retaining all 24 original columns and all matching records without changing values or timestamps. The files `hourly_88101_2021_sf.zip`, `hourly_88101_2022_sf.zip`, and `hourly_88101_2023_sf.zip` are in `data/epa/` alongside five original daily EPA ZIPs. The nationwide hourly archives remain documented source files, and the San Francisco subsets provide the hourly observations packaged with our project. The extraction process is recorded in `EPA_SF_Hourly_Extraction.ipynb`.

Our program cleans and aligns observations, uses concentration history available at forecast time, and preserves missingness. Trailing six-hour and 24-hour averages summarize trends alongside hourly readings. Supported sensor weather fields are humidity, temperature, and pressure; unsupported fields are documented rather than manufactured. The primary forecast horizons are one and six hours. A separate next-day mean study requires complete daily windows.

The reference workflow compares compatible monitor, date, units, averaging period, and breakpoint convention. County AQI is contextual rather than a direct PM2.5-only target. PurpleAir timestamps and dependent results are labeled provisional, and the readings are uncorrected. See [data provenance](docs/data_package.md), [PurpleAir documentation](docs/purpleair_data.md), [EPA documentation](docs/epa_data.md), and [AQI/reference validation](docs/aqi_reference_validation.md).

BAAQMD's [Public Data Center](https://www.baaqmd.gov/en/Public-Data-Center) supplies contextual monitoring information. The BAAQMD website is not a live control for the program. EPA and BAAQMD records from the same underlying monitor are not treated as independent observations.

### Models and Evaluation

We forecast hourly PM2.5 at PurpleAir sensor `147831`, one and six hours ahead.
The target is the raw `pm2.5_atm` concentration in µg/m³. We apply no sensor
correction. The source has no timestamps, so the dates below use the assumed
hourly UTC timeline.

We trained on January 1–August 31, 2022, validated on September 1–October 31,
and tested on November 1–December 31. Each forecast and its target stay in the
same period. Both horizons use the same 1,458 origins per evaluation period.
We excluded the last six origins because their six-hour targets crossed the split boundary. Persistence uses the
reading at the forecast origin.

#### Random Forest with the Shared Features

We trained a forest for each horizon on sensor `147831`. The 32 shared features
include local PM2.5 lags, distance-weighted readings from up to five neighbors
within 5 km, and sensor humidity, temperature and pressure with availability
flags. We fitted the median imputer on training data. Each forest used 100 trees,
depth 16, at least 20 samples per leaf and a 25% bootstrap sample per tree.

| Validation Method | 1 h MAE | 1 h RMSE | 6 h MAE | 6 h RMSE |
|---|---:|---:|---:|---:|
| Persistence | 1.0960 | 1.7213 | 3.0837 | 4.4450 |
| Six-hour rolling average | 2.0111 | 2.9382 | 3.3198 | 4.6970 |
| Shared-feature forest | 1.0993 | 1.7467 | 2.9799 | 4.3571 |

All errors are in µg/m³. Persistence had the lowest one-hour error. The forest
had the lowest six-hour error. We evaluated this forest on validation only.
[Shared feature and baseline interface](docs/forecasting_interface.md)

#### Models Trained Across Sensors

The Week 3 study pooled training data from 112 sensors. It used local PM2.5
lags, trailing 6- and 24-hour means and standard deviations, sensor weather,
coordinates and readings from the five nearest sensors. We compared Ridge
(alpha 1), random forest (the settings above) and histogram gradient boosting
(100 iterations, learning rate 0.05, up to 31 leaves). The study used seed 42.

| Method | Validation 1 h MAE / RMSE | Validation 6 h MAE / RMSE | Test 1 h MAE / RMSE | Test 6 h MAE / RMSE |
|---|---:|---:|---:|---:|
| Persistence | 1.0960 / 1.7213 | 3.0837 / 4.4450 | 1.8651 / 3.1285 | 5.1945 / 7.8230 |
| Ridge | 1.1747 / 1.7582 | 3.2944 / 4.5839 | 2.1051 / 3.1926 | 6.1643 / 8.2886 |
| Random forest | 1.0776 / 1.6784 | 2.9210 / 4.1942 | 1.8760 / 3.0478 | 6.2839 / 8.9436 |
| Gradient boosting | 1.1289 / 1.7461 | 3.0078 / 4.2622 | 2.2756 / 3.7945 | 6.7908 / 10.8589 |

We selected the forest by mean validation MAE across the two horizons. On the
test, it had the lowest one-hour RMSE. Persistence had the lowest one-hour MAE
and both six-hour errors. The saved test scores come from the frozen models
before we combined the Python modules. We had already seen results for this
period in an earlier model comparison. [Results and frozen settings](docs/week3_results.md)

**High-concentration events.** We used the training sensor's 90th percentile
(16.7397 µg/m³). At six hours the forest detected 20 of 37 assessable test
episodes and persistence detected 16. The forest had 122 false-alarm hours
and missed 122 high hours. Persistence had 116 and 113, respectively.
At one hour the forest detected 28 of 38 episodes and persistence detected 29.

**Next-day mean.** At 23:00 fixed UTC−08, we predicted the following day's
mean PM2.5 and compared it with the previous day's mean. Each comparison
required 24 valid hours in both days. There were 60 paired days in validation
and 60 in the test. Validation selected the 100-iteration tree over 50
iterations. Its validation MAE was 2.7253 versus 3.4726 for the baseline.
On the saved test, the baseline had lower MAE and RMSE (4.8981 / 7.2316
versus 5.8721 / 9.4491 µg/m³ for the tree).

**Daily AQI.** We also compared complete daily means with EPA site
`06-075-0005`, POC 3. The program converts each eligible daily mean to a
unitless PM2.5 sub-index using the 2024 breakpoints. County AQI is shown
separately for context. [Daily comparison](docs/aqi_reference_validation.md)

## Project Files & Module Structure

_**Our repository-root `main.ipynb` is the connected main program.**_ It loads our packaged observations, imports supporting Python modules, and displays the feature, forecasting, baseline, AQI/reference, and visualization results. The [nbviewer rendering of the notebook](https://nbviewer.org/github/Syz-git0/CPE551project/blob/main/main.ipynb) provides another way to view its saved outputs and map, **please run the notebook in Jupyter or VS Code to interact with the map.**

Our `code/airquality/` package organizes the dataset and particulate classes, data readers, preprocessing, AQI calculations and validation, spatial features, rolling baseline, forecasting, evaluation, and replay logic. We've created `code/aqi_validation_demo.py` which runs the AQI/reference demonstration file `code/forecast_demo.py` which runs the forecasting demonstration,  `code/main.py` prepares the data, and `code/run_study.py` provides packaged-data and notebook execution commands.

We use folders `data/PurpleAirSF-1H/` and `data/epa/` to supply the packaged study observations. Our `tests/` folder contains unit and integration tests. We used the `docs/` folder to create files containing source inventories, data contracts, interfaces, reproduction steps, results, verification, and requirements mapping. Our `requirements.txt` file pins the default dependencies. Our output folders contain prepared records, comparison tables, scores, and figures after the program runs.

## Project Dependencies, Environments, and Libraries

Use Python 3.14 and the root `requirements.txt`. The default dependencies for this project include NumPy, pandas, scikit-learn, matplotlib, Folium, pytest, ipykernel, nbclient, and nbformat. We used NumPy and pandas to process and align observations, scikit-learn to fit models, matplotlib to displays figures, Folium to build the interactive sensor map; pytest to runs the tests, and nbclient to executes the notebook through the command line workflow.

The project Jupyter kernel is **Python (CPE551 Group 21)**. After activating the project environment and installing the requirements, please register it with:

`python -m ipykernel install --user --name cpe551-group21 --display-name "Python (CPE551 Group 21)"`

## Environment Instructions for Running This Project (Mac and Windows) 

__**These details include both Mac and Windows environments, please see more detailed instruction and installation steps below**_

**Mac** users create the environment with `python3.14 -m venv .venv` and activate it with `source .venv/bin/activate`. 

**Windows** users create the environment in PowerShell with `py -3.14 -m venv .venv` and activate it with `.\.venv\Scripts\Activate.ps1`. Each person uses **only the commands for their own operating system**. After activation, please install the same requirements with `python -m pip install -r requirements.txt`.

## How Our Project Meets Parts 1, 2, & The Grading Rubric

Our detailed implementation-based mapping is in [docs/requirement_mapping.md](docs/requirement_mapping.md). These tables identify the corresponding modules and functional tests.

### Part 1: 10 Components

| Requirement | Implementation and Evidence |
| --- | --- |
| 1. Meaningful related classes and instances | For meaningful related classes and instances, our `AirQualityDataset` stores observations and metadata, and `AQIValidator` contains a dataset instance and reference data through composition. The particulate base and specialized measurement classes demonstrate inheritance. Our program instantiates and uses these classes. Please see the following files we've created:`tests/test_dataset.py`, `tests/test_aqi_validation.py`, and `tests/test_particulates.py`. |
| 2. Meaningful functions | We've created the following for meaningful functions: `calculate_window_average` and `convert_pm25_to_aqi` which we used toimplement concentration averaging and AQI conversion. Additionally, our program uses functions `build_feature_tables` and the rolling-baseline prediction function to implement additional central operations. |
| 3. Advanced libraries | Our advanced libraries include: NumPy to load and processes measurement arrays, pandas to align observation tables, scikit-learn to fit forecasting models, matplotlib to produce result figures, and Folium to build the interactive map of the target, the EPA reference monitor, and the eligible nearby sensors. The libraries we've used provide core functionality in main.ipynb and its supporting modules. |
| 4. Exceptions and pytest | For exceptions and pytests we used the following: type and value checks to handle nonnumeric or invalid concentrations, incomplete windows, incompatible measurements, and other invalid inputs. Our program also uses functional evidence which includes `tests/test_aqi_precision.py`, `tests/test_reference_agreement.py`, `tests/test_particulates.py`, and `tests/test_baseline_windows.py`. |
| 5. Data I/O | Our program reads packaged PurpleAir and EPA files and exports prepared observations, identified comparisons, predictions, error summaries, and plots. This is evident in`tests/test_data_io.py`, `tests/test_epa_daily.py`, and `tests/test_epa_hourly.py`. |
| 6. Loops and conditionals | We used loops & conditionals such as feature construction loops through requested lags and neighbors, and checks eligibility and available readings. The baseline construction processes origins and horizons and checks our window completeness. This is evident in `tests/test_spatial_lag_features.py`, `tests/test_feature_causality.py`, and `tests/test_baseline_windows.py`. |
| 7. Mutable and immutable types | Our feature construction uses mutable neighbor lists and metadata dictionaries. We used sensor and feature names which are immutable strings, concentrations and distances are numbers, and our configured horizons and lags are tuples. |
| 8. Special methods | For special methods,`AirQualityDataset` implements `__str__()` and compatible dataset addition with `__add__()`. See `tests/test_dataset.py` and `tests/test_dataset_addition.py`. |
| 9. Documentation and comments | We've created extensive documentation, including supporting modules that contain headers, class and function docstrings, and meaningful comments explaining validation, missingness, alignment, and forecast-time decisions. Our corresponding contracts and limitations are expanded in `docs/`. |
| 10. `__name__` | Our programs' applicable standalone scripts use `if __name__ == "__main__":` so that the workflows can run directly while supporting functions remain importable by `main.ipynb`. |

### Part 2: Five selected components

| Component | Implementation and Evidence |
| --- | --- |
| 2. Built-in module | We use JSON which handles structured metadata, queue functionality supports chronological replay, and timing functionality measures execution. |
| 3. Generator | Our generator includes historical replay advances through timestamped observations as evident in `tests/test_replay.py`. |
| 4. Special function | We used the special function `map()`, which converts eligible daily PM2.5 averages to AQI sub-index values consumed by the AQI validation workflow. This is shown in`code/aqi_validation_demo.py` and our AQI/reference tests. |
| 8. Decorator | Our decorator includes forecast timing/status instrumentation records duration and success or failure while preserving errors. |
| 10. Linear data structure | Our linear data structure includes bounded observation queue that holds recent readings during historical replay. Please see `tests/test_replay.py`. |

### Grading Rubric Evidence

**Correctness and Requirements:** To ensure our project aligns with the correctness & requirements regulations as stated by Dr. Min Song, our connected notebook uses packaged observations, our tests exercise valid inputs and edge cases which include invalid concentrations, incomplete daily or rolling windows, AQI boundaries, neighbor availability, geographic weighting, forecast-horizon pairing, and prevention of future observations entering features. **Our tables above map all ten Part 1 components and five Part 2 components to implementation evidence.**

**Code Quality and Style:**  **Our main program** `main.ipynb` imports organized supporting `.py` modules. Our project separates loading, measurement classes, features, baselines, forecasting, AQI, and evaluation. We've included descriptive names, docstrings, headers, and comments that explain important data and time-alignment decisions.

**Documentation and Presentation:** This README.md supplies our project title, project description, structure, dependencies, setup and execution instructions, requirement evidence, member information, and video section. Our `docs/` folder provides more detailed provenance, interfaces, results, and limitations. The Project Video section below tracks the Unlisted link for Christina Bennett's pitch and live demonstration.

## Step-by-Step Instructions To Run The Program on Mac or Windows

Start in the **repository root**, the folder containing `main.ipynb` and `requirements.txt`. The repository includes the PurpleAir data and EPA archives used by the default workflow. The original nationwide hourly EPA archives are separately documented; the packaged San Francisco subsets are used for the repository run.

### Mac: Terminal

1. Download or clone the repository and open Terminal in the extracted `CPE551project` folder.
2. Create the environment: `python3.14 -m venv .venv`.
3. Activate it: `source .venv/bin/activate`.
4. Install the dependencies: `python -m pip install -r requirements.txt`.
5. Register the kernel: `python -m ipykernel install --user --name cpe551-group21 --display-name "Python (CPE551 Group 21)"`.
6. Check the packaged data: `python code/run_study.py check-data`.
7. Prepare aligned tables: `python code/main.py --output outputs/prepared_data`.
8. Execute the connected notebook: `python code/run_study.py notebook`.
9. Run the test suite: `python -m pytest -q -rs`.
10. To explore interactively, open the root `main.ipynb` in Jupyter or VS Code, select **Python (CPE551 Group 21)**, and run its cells in order.

### Windows: PowerShell

1. Download or clone the repository and open PowerShell in the extracted `CPE551project` folder.
2. Create the environment: `py -3.14 -m venv .venv`.
3. Activate it: `.\.venv\Scripts\Activate.ps1`.
4. Install the dependencies: `python -m pip install -r requirements.txt`.
5. Register the kernel: `python -m ipykernel install --user --name cpe551-group21 --display-name "Python (CPE551 Group 21)"`.
6. Check the packaged data: `python code/run_study.py check-data`.
7. Prepare aligned tables: `python code/main.py --output outputs/prepared_data`.
8. Execute the connected notebook: `python code/run_study.py notebook`.
9. Run the test suite: `python -m pytest -q -rs`.
10. To explore interactively, open the root `main.ipynb` in Jupyter or VS Code, select **Python (CPE551 Group 21)**, and run its cells in order.

The Windows installation section above documents the commands a Windows user should run, both Christina Bennett & Shengyong Zhang use Mac systems.

### Notebook outputs

Our loader writes cleaned hourly and daily tables to `outputs/prepared_data/`. Our notebook writes the shared-feature comparison to `outputs/feature_baseline_notebook/` and pooled validation scores and figures to `outputs/week3_compact_validation/`. The first run trains the three pooled models locally and takes several minutes. The notebook compares 96 forecasts from the historical queue with batch predictions and saves them to `outputs/week3_compact_replay.csv`. Our AQI/reference workflow exports daily comparison records and agreement summaries. The last notebook section displays the saved hourly test scores and the saved next-day validation and test scores.

We have listed test outcomes, contributions, demo order and remaining handoff items in [final verification](docs/final_verification.md).

### Regenerate Week 3 test results

After Step 8 finishes, freeze the pooled validation run and reuse its fitted models for November–December test inference. Run the same commands in the activated Mac or Windows environment.

```text
python code/run_study.py freeze outputs/week3_compact_validation --output outputs/week3_compact_selection.json
python code/run_study.py --split test --selection outputs/week3_compact_selection.json --output outputs/week3_compact_test
```

Use a fresh selection file and test output directory for a new run. The steps for regenerating the next-day scores are in [Week 3 reproduction](docs/reproduction.md#regenerate-the-test-and-next-day-results).

## Group Member Names, Emails, and Stevens ID's

| Member | Email | Stevens ID |
| --- | --- | --- |
| Shengyong Zhang | szhang107@stevens.edu |ID: 20044294|
| Christina Bennett | cbennett1@stevens.edu |20052422|

## Main Contributions of Each Group Member



| Christina Bennett | Shengyong Zhang |
| --- | --- |
| **Project framing and sources.** Christina developed the pollution-warning problem and intended users and contributed to the proposal and study scope. She found and investigated the EPA and BAAQMD sources, identified the fields needed for valid daily reference comparisons, and documented the EPA archives in `epa_source_inventory.md` and the EPA source-inventory notebook. She reviewed sensor coverage and available weather fields in `sensor_coverage_review.md` and `weather_features.md`. She created `EPA_SF_Hourly_Extraction.ipynb` to document the San Francisco County hourly EPA extraction and contributed `epa_data.md` and `data_manifest.md`. Christina selected PM2.5 as the project’s focus because fine particles can be inhaled deeply and are associated with harmful health outcomes. That concern shaped both the project’s intended users—people planning outdoor activities or work, community organizations, and air-quality analysts—and its emphasis on obtaining useful information before elevated pollution occurs. She also distinguished PurpleAir PM2.5 readings, EPA FRM/FEM and non-FRM/FEM PM2.5 mass measurements, coarse particulate mass (PMc), and PM2.5 speciation when defining the data scope. These measurements represent different sources or particulate quantities and cannot all be used as interchangeable PM2.5 mass targets. | **Project data and sources.** Shengyong found the PurpleAir sources and developed the packaged PurpleAir and EPA data-loading workflows. His `data_io.py`, `dataset.py`, `epa_daily.py`, `epa_files.py`, and related modules read observations and associate them with sensor identifiers, coordinates, timestamps, units, and measurement metadata. He documented source formats, coverage, provenance, and packaged-data use in `purpleair_data.md`, `data_format.md`, `data_package.md`, and related records. He also created the root `requirements.txt`, `pytest.ini`, and `.gitignore`. Shengyong built the data-loading and alignment pipeline, added support for combining compatible datasets, and implemented historical replay with a bounded queue. He verified that all 96 replay predictions matched the batch predictions at the 1-hour and 6-hour horizons. He compared Ridge, random forest, and histogram gradient boosting against persistence, and evaluated high-PM2.5 events and next-day forecasts. He also trained a separate forest using Christina’s shared features and compared it with her rolling-average baseline. He saved the scores and plots and documented how to reproduce the results. |
| **AQI and daily reference validation.** Christina created `aqi.py` and implemented concentration averaging and PM2.5 AQI conversion with documented breakpoint, completeness, and invalid-input behavior. She built `aqi_validator.py`, `reference_agreement.py`, and `aqi_validation_demo.py` to connect the dataset with compatible EPA daily reference values and export identifiable daily comparisons, exclusions, and agreement/error summaries. The supported 2022 study reports **350 eligible PurpleAir–EPA paired days**. She kept calculated PM2.5 sub-indices, source-reported reference values, and contextual county AQI separate. She documented the workflow in `aqi_conventions.md`, `aqi_validator_contract.md`, and `aqi_reference_validation.md` and tested boundaries, incomplete windows, invalid concentrations, and reference compatibility. Christina carried this work from the initial source and convention review through a functioning comparison pipeline. She specified which EPA fields identify a compatible reference record, including the monitor and POC, parameter, local date, concentration units, and 24-hour averaging period. Her daily calculations use fixed UTC−08 local-standard days and require 24 valid hourly observations; incomplete or invalid concentration windows do not become eligible daily means. She implemented `map()` over eligible daily averages so the resulting PM2.5 sub-indices are actually used in the comparison records. Both sides of the calculated AQI comparison use the documented EPA PM2.5 breakpoints effective May 6, 2024, while source-reported historical EPA AQI retains its separate identity. Christina’s exports identify the selected PurpleAir sensor, EPA site and POC, date, values, units, validity status, and reasons a day could not be compared. For the supported 2022 period, she summarized concentration and AQI differences over the 350 eligible paired days with MAE, RMSE, and bias. She retained excluded days and county AQI as separately labeled records, and documented that the PurpleAir timestamps are provisional, the sensor readings are uncorrected, and source daily-reference completeness was not independently certified. Her tests and program-boundary diagnostics address breakpoint boundaries, nonnumeric input, negative or otherwise invalid concentrations, duplicate reference dates, incompatible units, and incomplete daily coverage.| **Dataset and preprocessing.** Shengyong implemented the `AirQualityDataset` functionality used across the project, including metadata access and compatible dataset addition. His preprocessing aligns PurpleAir and EPA observations while retaining raw readings, validity flags, missing values, and supported environmental measurements. The aligned output supplies both the daily reference workflow and forecast-feature construction. His data and preprocessing tests check loading, EPA records, dataset behavior, compatible addition, and invalid records. His loader reads the packaged PurpleAir array and metadata together with the selected EPA daily and hourly archives, making their observations available to the same notebook workflow. The demonstrated PurpleAir dataset contains 112 sensors, 13,633 hourly positions, and 19 measurement fields. The preprocessing output retains the original and eligible PurpleAir and EPA concentrations separately, along with validity indicators and supported humidity, temperature, and pressure readings. This lets the notebook show which records were usable and lets Christina’s feature and AQI workflows consume identifiable, aligned observations. Dataset addition checks compatibility and overlapping observations before returning a combined dataset. Relevant test coverage includes `test_data_io.py`, `test_dataset.py`, `test_dataset_addition.py`, `test_epa_daily.py`, `test_epa_files.py`, `test_epa_hourly.py`, and `test_preprocessing.py`.|
| **Measurement classes, spatial features, and baseline.** Christina implemented the particulate base and specialized measurement classes in `particulates.py` and connected relevant PurpleAir and EPA PM2.5 measurements to the pipeline. In `features.py`, she built historical target lags, distance-weighted eligible-neighbor readings, and humidity, temperature, and pressure features with explicit availability information. One- and six-hour targets remain separate from forecast-time inputs. In `baseline.py`, she implemented the six-hour rolling concentration-average predictor and explicit unavailable results for incomplete history. Her tests cover inheritance, geographic eligibility and weighting, missing neighbors, insufficient history, horizon pairing, baseline windows, and future-data leakage. She explained the timing policy in `feature_time_alignment.md`. Christina’s particulate work uses inheritance for functional measurement checks, rather than classes that only label data. The `ParticulateSubstrate` base class and its specialized PM2.5, PMc, and speciation classes validate measurement identity and whether a record can serve as a PM2.5 mass target. She connected the PurpleAir PM2.5 and EPA FRM measurement classes to actual aligned records so their acceptance and rejection counts affect which hourly concentrations enter the pipeline. For forecasting, her feature builder selects nearby sensors using their coordinates, excludes the target and ineligible sensors, and uses inverse-distance weighting over valid neighbors available at the requested time. It records neighbor counts and leaves an aggregate unavailable when the minimum-neighbor requirement is not met. Her target-history lags and neighbor lags use observations at or before each UTC forecast origin, while the observed one- and six-hour targets are stored separately at their future target times. Initial history, missing hours, invalid readings, and unavailable future targets remain explicit rather than being filled with unrelated observations. Supported humidity, temperature, and pressure readings are matched at the forecast origin with availability and coverage information; unsupported weather fields are documented without invented values. Christina’s six-hour rolling baseline requires six valid, consecutive hourly concentrations ending at the origin, records its window and availability status, and produces separate predictions for the one- and six-hour horizons in the evaluation-compatible table. She tested class behavior, geographic selection, weight renormalization, missing neighbors, insufficient history, window completeness, exact origin-to-target pairing, and prevention of future-data leakage.| **Replay and forecasting interfaces.** Shengyong implemented chronological historical replay with a bounded observation queue, so new readings enter and expired readings leave the available history. He connected aligned observations to forecasting inputs and defined chronological training, validation, and test periods. His forecast and evaluation records identify sensors, forecast origins, target times, horizons, observed concentrations, predictions, and exclusions. He documented the interfaces and feasibility decisions in `replay.md`, `forecasting_interface.md`, and `forecasting_feasibility.md`, with corresponding replay and forecasting tests. The notebook demonstrates the replay queue advancing through actual aligned hourly records: once its six-hour window is full, each new observation causes an expired timestamp to leave the queue. Shengyong also checked replay forecasting against batch execution and reported matching predictions for all 96 checked cases across the one- and six-hour horizons. His interfaces preserve forecast origins and future targets as distinct times, enforce chronological split boundaries, and report origins whose targets cross a boundary separately from missing-data exclusions. `test_replay.py`, `test_forecasting.py`, and the pipeline tests provide evidence for these behaviors. Shengyong’s replay is a chronological generator backed by a bounded `deque`; each yielded step exposes only the current observation and the history still inside the trailing window. The notebook uses real aligned records to show the first six readings entering the queue and earlier timestamps expiring as time advances. He connected that time-ordered history to the same forecast workflow used for batch predictions, then checked their agreement on 96 one- and six-hour prediction cases. His forecast-input interface keeps feature rows separate from observed target labels: a forecast issued at a UTC origin is paired with an observation exactly one or six hours later. It records the sensor, origin, target time, horizon, units, target feature, correction status, and provisional timestamp status so predictions from different methods can be compared without losing their identity. The documented study trains on January–August 2022, uses September–October for validation, and records November–December results separately. |
| **Connected notebook, comparison, and map.** In the jointly developed `main.ipynb`, Christina connected her AQI, particulate, feature, and baseline modules to Shengyong’s aligned observations. She added the shared-feature random-forest versus rolling-average comparison using matching validation observations, origins, targets, and horizons, and displayed scores and plots. She created the interactive Folium map and `sensor_map.html`, showing target sensor `147831`, EPA reference `06-075-0005` POC 3, eligible nearby sensors, their distances, and the configured 5 km radius. Her notebook sections distinguish hourly forecasts and rolling trends from eligible daily PM2.5 AQI sub-indices and contextual county AQI. Christina contributed executable cells to `main.ipynb`, not just the modules displayed by it. Her AQI cells locate and run `aqi_validation_demo.py`, check the exported eligible records, and display daily PurpleAir–EPA comparisons alongside separately identified county AQI context. Her feature and baseline cells build separate one- and six-hour targets, check feature and target values against Shengyong’s aligned observations, display neighbor and weather coverage, generate rolling predictions, and export the resulting tables. Her random-forest cell trains by horizon and joins forest predictions, rolling predictions, and actual observations by sensor ID, forecast origin, target time, and horizon before calculating errors on the same valid rows. The displayed validation comparison contains 1,458 paired rows per horizon. Her map cell uses the actual EPA coordinates and the neighbors selected by `build_feature_tables`, connecting the displayed geography directly to the forecasting features. Christina refined the map output so that it prints the saved HTML path relative to the repository, making the file easy to locate on another computer. She added a legend and kept the EPA reference marker visually distinct from the PurpleAir target and neighbors. She also made the displayed circle radius read `section_features.attrs["max_distance_km"] * 1000`, so the map reflects the neighbor-distance setting used by the feature code.| **Forecast models and evaluation.** Shengyong developed model training, prediction, persistence-baseline comparison, MAE and RMSE evaluation, exclusion handling, and timing/status instrumentation. His broader study compared Ridge, random forest, and histogram gradient boosting across the sensor data, selected models using validation results, and separately recorded test results. The jointly developed `main.ipynb` displays his packaged-data loading, alignment, replay, forecast predictions, scores, and boundary exclusions. His settings and interpretation appear in `evaluation.md`, `model_selection.md`, `forecasting_interface.md`, and `week3_results.md`. Shengyong also investigated a difference between the random-forest settings used in the notebook and those documented in the README. With the notebook settings, the six-hour forest had higher error than persistence; rerunning with the README settings reproduced the published README results. He identified this settings difference so that readers could distinguish the two runs and interpret their scores correctly. Shengyong’s evaluation compares methods on matched observed concentrations rather than allowing each model to be scored on a different set of usable rows. The notebook shows one- and six-hour prediction records with their sensor IDs, forecast origins, target times, observed values, prediction methods, and evaluation status. His broader study pooled information from the available sensors, compared Ridge, random forest, and histogram gradient boosting with persistence, and documented both validation-based selection and separately saved test results. He also trained a separate forest using Christina’s shared feature interface and evaluated it alongside her rolling-average baseline. During final review, he identified that the forest settings in one notebook run differed from the settings documented in the README: the notebook settings produced higher six-hour error than persistence, while rerunning with the README settings reproduced its published figures. That distinction is important when interpreting which run a reported score describes. |
| **Testing, exports, and documentation.** Christina exported daily comparison records, excluded daily records, and concentration/AQI agreement summaries, including `daily_comparison_records.csv`, `excluded_daily_records.csv`, and `daily_agreement_summary.csv`. She verified the AQI and reference behavior and the feature/baseline connection to aligned observations. She contributed implementation evidence to `requirement_mapping.md`, reviewed interfaces in `forecasting_interface_review.md`, and contributed to the shared `forecasting.md`, `final_verification.md`, and `README.md`. Christina developed and ran tests across several connected parts of her implementation. `test_aqi_precision.py` checks concentration averaging, AQI breakpoint behavior, and invalid inputs; `test_aqi_validation.py` checks the validator workflow; and `test_reference_agreement.py` checks reference matching, exclusions, duplicate dates, incompatible units, and known error calculations. She ran the AQI precision and reference tests together and reported 26 passing tests. `test_particulates.py` exercises inherited and measurement-specific class behavior. `test_feature_causality.py` verifies exact one- and six-hour target pairing and that changing future observations cannot change earlier features. `test_spatial_lag_features.py` covers geographic eligibility, inverse-distance weights, missing or invalid neighbors, insufficient history, unavailable targets, weather timing, and shared feature-table compatibility; the causality and spatial-feature run reported 14 passing tests. `test_baseline_windows.py` covers the rolling baseline’s window and availability behavior. Christina also ran the connected notebook and used explicit checks to compare its feature values, weather readings, and future target labels with Shengyong’s aligned observation stream. Her exports preserve sensor and monitor identities, dates, units, AQI convention, eligibility, and missing-data context so the 2022 daily-reference comparisons and their error summaries can be inspected rather than inferred from printed scores alone. Her documentation records AQI conventions, reference limitations, weather coverage, forecast-time alignment, the feature and baseline interface, map reproduction, and evidence for the course requirements. | **Events, next-day results, and reproducibility.** Shengyong implemented elevated-event assessment, including detected episodes, missed high readings, and false alarms, and a separate next-day mean forecast comparison with daily coverage rules. His saved outputs include prediction and exclusion tables, validation and test scores, event summaries, model details, configurations, timing records, and figures such as `actual_predictions.png`, `forecast_errors.png`, and `event_results.png`. He documented results and reproducibility in `week3_results.md`, `week3_legacy_results.md`, `reproduction.md`, `reproduction_legacy.md`, `setup.md`, and shared final-verification documentation. He independently checked packaged inputs, notebook execution, tests, and saved forecasting results. Shengyong independently tested the project on Windows: all 16 notebook code cells ran and 363 tests passed. He found that `check-data` failed because its path and file-order comparisons behaved differently on Windows, even though all 11 packaged files matched the manifest in both size and hash. He opened a pull request to correct the Windows data check and restore the notebook sections, then reran the notebook on Mac and confirmed that it reproduced the published results. Shengyong preserved settings, model details, scores, exclusions, event summaries, timing information, and figures in saved outputs so the findings can be inspected beyond a single notebook display. He also performed a Windows execution check in which all 16 notebook code cells ran and 363 tests passed. |
| **Project video.** Christina will complete planning, demonstrations, and recording for the Youtube video, showcasing both her and Shengyongs detailed project work. Christina planned, narrated, screen-recorded, edited, and uploaded the complete video herself. In its opening pitch, she introduced the PM2.5 health and pollution-warning motivation, identified the intended users, and explained the program’s features, potential benefits, and historical-study scope. In the live Jupyter demonstration, she ran the notebook with actual inputs and outputs and explained how its data, imported modules, dataset and particulate classes, features, baselines, forecasting, evaluation, and AQI validation work together. She demonstrated her daily EPA comparison, matched one- and six-hour feature and baseline results, plots, and interactive sensor map, as well as Shengyong’s loading, alignment, replay, model predictions, and evaluation results. She edited the demonstration into the required 3–4-minute video, uploaded it as Unlisted, checked viewer access, and placed the link in the README. | **Technical work represented in the video.** Shengyong’s loading, alignment, replay, models, evaluation, and results are part of the program Christina will demonstrate. The demonstration will show how his packaged PurpleAir and EPA records enter the notebook, how preprocessing aligns and marks usable observations, and how replay advances through a bounded history. It will also show his identified one- and six-hour predictions, persistence comparison, MAE and RMSE results, and the relationship between those outputs and the event and next-day analyses. |

## Project Video — YouTube Unlisted Link

Christina Bennett will add the Unlisted YouTube link after upload. The link is pending.
