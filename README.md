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
| **Project framing and sources.** Christina developed the pollution-warning problem and intended users and contributed to the proposal and study scope. She found and investigated EPA and BAAQMD sources, identified the fields needed for valid daily reference comparisons, and documented EPA archives in `epa_source_inventory.md` and the EPA source-inventory notebook. She reviewed sensor coverage and available weather fields in `sensor_coverage_review.md` and `weather_features.md`. She created `EPA_SF_Hourly_Extraction.ipynb` to document the San Francisco County hourly EPA extraction and contributed `epa_data.md` and `data_manifest.md`. Christina selected PM2.5 as the project’s focus because fine particles can be inhaled deeply and are associated with harmful health outcomes. That concern shaped the intended users—people planning outdoor activities or work, community organizations, and air-quality analysts—and the emphasis on information before elevated pollution occurs. She distinguished PurpleAir PM2.5 readings, EPA FRM/FEM and non-FRM/FEM PM2.5 mass measurements, coarse particulate mass (PMc), and PM2.5 speciation when defining the data scope. These measurements represent different sources or particulate quantities and cannot all be used as interchangeable PM2.5 mass targets. | **Project data and sources.**  Shengyong found the PurpleAir sources and built the workflows that load the project’s packaged PurpleAir and EPA observations into the program. In data_io.py, dataset.py, epa_daily.py, epa_files.py, and related modules, he connected measurements to sensor identifiers, coordinates, timestamps, units, and source metadata so records could be selected, aligned, and traced back to their sources. He loaded the PurpleAir array together with its sensor metadata and read the selected EPA hourly and daily archives. He implemented the notebook’s data-loading path and exported identifiable hourly and daily tables rather than leaving the results only in memory. He investigated source formats and coverage and documented how the packaged files are structured, where they came from, and how they are used in purpleair_data.md, data_format.md, data_package.md, and related records. He wrote tests for file loading and preprocessing (af6e46). Shengyong also established the project’s root requirements.txt, pytest.ini, and .gitignore, supplying the dependency list, test discovery configuration, and repository file exclusions needed for others to run the delivered project.|
| **AQI and daily reference validation.** Christina created `aqi.py` and implemented concentration averaging and PM2.5 AQI conversion with documented breakpoint, completeness, and invalid-input behavior. She built `aqi_validator.py`, `reference_agreement.py`, and `aqi_validation_demo.py` to connect the dataset with compatible EPA daily reference values and export identifiable daily comparisons, exclusions, and agreement/error summaries. The supported 2022 study reports **350 eligible PurpleAir–EPA paired days**. She kept calculated PM2.5 sub-indices, source-reported reference values, and contextual county AQI separate. She documented the workflow in `aqi_conventions.md`, `aqi_validator_contract.md`, and `aqi_reference_validation.md` and tested boundaries, incomplete windows, invalid concentrations, and reference compatibility. Christina specified the EPA monitor and POC, parameter, local date, concentration units, and 24-hour averaging period needed to identify compatible records. Her daily calculations use fixed UTC−08 local-standard days and require 24 valid hourly observations; incomplete or invalid windows do not become eligible daily means. She applied `map()` to eligible daily averages so the resulting sub-indices enter the comparison records. Both sides of the calculated AQI comparison use the documented EPA PM2.5 breakpoints effective May 6, 2024, while historical source-reported EPA AQI retains its separate identity. Exports identify the sensor, EPA site and POC, date, values, units, validity status, and reasons a day could not be compared. For the 350 eligible paired days, she calculated concentration and AQI MAE, RMSE, and bias. The PurpleAir concentration has an average bias of approximately **+2.25 µg/m³** relative to the EPA reference. Excluded days and county AQI remain separately labeled. The documentation identifies provisional PurpleAir timestamps, uncorrected sensor readings, and source daily-reference completeness that was not independently certified. Tests address breakpoint boundaries, nonnumeric input, invalid concentrations, duplicate reference dates, incompatible units, and incomplete daily coverage. | **Dataset and preprocessing.**  Shengyong implemented AirQualityDataset in code/airquality/dataset.py as the shared data object used by the notebook and supporting modules. It keeps the measurement array associated with its sensor IDs, latitude and longitude, ordered timestamps, feature names, units, and source information. Its methods let later code retrieve sensor metadata and selected measurement series without losing the identity of the sensor, feature, or time. The notebook demonstrates this with the packaged PurpleAir dataset, which contains 112 sensors, 13,633 hourly positions, and 19 measurement fields, and displays actual sensor metadata after loading. Shengyong built the supporting file-reading and EPA-record workflows in data_io.py, epa_daily.py, epa_files.py, and related modules. The load_project_data function in code/main.py brings the packaged PurpleAir observations, hourly EPA records, and daily EPA reference records into the same notebook run. His work associates the readings with their source fields and measurement information so that a PurpleAir sensor can be selected and compared with the relevant EPA records. He documented the input formats, coverage, and provenance in purpleair_data.md, data_format.md, and data_package.md. In code/airquality/preprocessing.py, Shengyong implemented hourly_overlap_summary to identify overlapping coverage and select the target sensor for the demonstrated comparison. He implemented prepare_hourly_comparison to align PurpleAir and EPA readings on hourly timestamps. The resulting table keeps raw concentrations and eligible concentrations separate, records validity and paired-data status, and preserves missing information. It also carries supported humidity, temperature, and pressure readings with their environmental units. The notebook prints the selected sensor and feature, shared-timestamp count, valid-pair count, and actual aligned rows, then checks that the resulting time index is unique and ordered. This aligned output supplies the observations used by the daily-reference, spatial-feature, baseline, and forecasting sections. Shengyong also implemented compatible dataset addition (426d61f). The notebook constructs two segments from real PurpleAir observations with overlapping hours, combines them using later + earlier, and checks that the result has 24 hourly positions with values matching the corresponding original dataset segment. This demonstrates that the addition operation produces a usable combined dataset while preserving its measurement and sensor metadata. Shengyong tested file loading, EPA daily and hourly records, dataset construction and addition, preprocessing, and invalid-data cases in test_data_io.py, test_dataset.py, test_dataset_addition.py, test_epa_daily.py, test_epa_files.py, test_epa_hourly.py, and test_preprocessing.py. His initial loading, alignment, export, and related tests are represented in commit af6e46. |
| **Measurement classes, spatial features, and baseline.** Christina implemented the particulate base and specialized measurement classes in `particulates.py` and connected PurpleAir and EPA PM2.5 measurements to the pipeline. The `ParticulateSubstrate` base class and its specialized PM2.5, PMc, and speciation classes use inherited behavior to check measurement identity and whether a record can serve as a PM2.5 mass target. She connected the PurpleAir PM2.5 and EPA FRM classes to aligned records so accepted and rejected measurements affect which hourly concentrations enter the pipeline. In `features.py`, Christina built target-history lags, distance-weighted readings from geographically eligible nearby sensors, and supported humidity, temperature, and pressure features with availability and coverage information. The feature builder excludes the target sensor and ineligible neighbors, renormalizes inverse-distance weights over valid neighbors available at the requested time, and leaves an aggregate unavailable when the minimum-neighbor requirement is not met. Target and neighbor histories use observations available at or before each UTC forecast origin; observed one- and six-hour targets remain in a separate table at their future target times. Missing hours, invalid readings, insufficient initial history, unavailable future targets, and unsupported weather fields are represented explicitly rather than filled with invented values. In `baseline.py`, Christina implemented a six-hour rolling concentration-average predictor that requires six valid consecutive hourly readings ending at the origin. Its evaluation-compatible output records the window, target time, horizon, prediction, and availability status. Her tests cover inheritance and subclass behavior, geographic eligibility and weighting, missing neighbors, insufficient history, baseline-window completeness, exact origin-to-target pairing, and future-data leakage. She documented the timing policy in `feature_time_alignment.md`. | **Replay and forecasting interfaces.** Shengyong implemented rolling_replay as a chronological generator backed by a bounded deque. Each new aligned observation enters the trailing window, and an observation leaves when it expires; each replay step therefore exposes the readings available at that time. He demonstrated the queue with actual aligned hourly records in main.ipynb, showing the first readings entering and older timestamps expiring after the six-hour window fills. He connected replay to batch forecasting and verified that all 96 checked one- and six-hour predictions matched (426d61f). In the notebook section after the interactive sensor map, he issued predictions for 48 hourly validation origins, passed the fitted tree only the trailing 25 hours needed to cover its maximum 24-hour lag, checked those 96 queue predictions against batch output, and saved queue start, end, and expiry timestamps to outputs/week3_compact_replay.csv. Shengyong also implemented the forecasting and evaluation interfaces and established chronological training, validation, and test splits (9295fdb). His interfaces keep features available at a UTC forecast origin separate from the observation exactly one or six hours later. Forecast and evaluation rows preserve the sensor, origin, target time, horizon, units, target feature, correction and provisional timestamp status, observed concentration, prediction, and exclusion status. He reports targets that cross a split boundary separately from missing-data exclusions. The documented study trains on January–August 2022, validates on September–October, and records November–December results separately. He documented the interfaces and their feasibility in replay.md, forecasting_interface.md, and forecasting_feasibility.md, with checks in test_replay.py, test_forecasting.py, and the pipeline tests.|
| **Connected notebook, comparison, and map.** In the jointly developed `main.ipynb`, Christina connected her AQI, particulate, feature, and baseline modules to Shengyong’s aligned observations. Her executable AQI cells run `aqi_validation_demo.py`, inspect eligible and unavailable daily records, and display PurpleAir–EPA comparisons alongside separately identified county AQI context. Her feature and baseline cells build separate one- and six-hour targets, check their values against aligned observations, display neighbor and weather coverage, generate rolling predictions, and export results. Christina added the notebook comparison using **Shengyong’s random-forest support and his `fit_forecaster`, `predict_forecasts`, and `evaluate_forecasts` interfaces**. Her notebook section brings the forest predictions together with her rolling-average baseline, Shengyong’s persistence predictions, and the same observed targets by sensor, forecast origin, target time, and horizon. The displayed shared-feature comparison uses **1,458 paired validation cases per horizon**. Christina added comparison charts and plots of feature and baseline behavior. She created the interactive Folium map and `sensor_map.html` using actual EPA coordinates and neighbors selected by `build_feature_tables`. The map identifies PurpleAir target `147831`, EPA reference `06-075-0005` POC 3, eligible nearby sensors, their distances, and the configured radius. Following Shengyong’s suggestions, Christina made the map print its saved HTML path relative to the repository, added a legend and visually distinct EPA marker, and connected the circle radius to `section_features.attrs["max_distance_km"] * 1000`. Her sections distinguish hourly forecasts and rolling trends from eligible daily PM2.5 sub-indices and contextual county AQI. | **Forecast models and evaluation.** Shengyong built model fitting, prediction, persistence comparison, MAE and RMSE evaluation, exclusion handling, and timing/status instrumentation. He compared Ridge, random forest, and histogram gradient boosting with persistence on matching observations, selected models using validation results, and recorded test results separately (`b445910`). He added random-forest support to the shared forecasting interface, trained a separate forest using Christina’s feature table, and compared it with her rolling-average baseline and persistence on **1,458 validation cases per horizon** (`03c8080`). Shengyong implemented the loading, alignment, replay, forecast, and evaluation sections of the jointly developed `main.ipynb` and **all notebook sections after the interactive sensor map**. His later validation section runs `run_week3_workflow` to compare the Ridge, random-forest, and histogram-gradient-boosting neighbor-feature models with persistence on the same September–October cases. In that broader comparison, his random forest achieved the lowest validation MAE at both horizons: **1.078 µg/m³ at one hour and 2.921 µg/m³ at six hours**, versus **1.096 and 3.084 µg/m³** for persistence. This broader model study is distinct from the shared-feature comparison beside Christina’s baseline. During final review, Shengyong found that notebook random-forest settings differed from those documented in the README. He corrected and merged the settings so the notebook reproduces the documented results. In the shared-feature comparison, persistence performs slightly better at one hour and the random forest slightly better at six hours. He also corrected the description of the saved Week 3 study results: a **separate script generates those results**, and the notebook displays them. His model settings and interpretation are documented in `evaluation.md`, `model_selection.md`, `forecasting_interface.md`, and `week3_results.md`. |
| **Testing, exports, and documentation.** Christina exported daily comparison records, excluded daily records, and concentration/AQI agreement summaries, including `daily_comparison_records.csv`, `excluded_daily_records.csv`, and `daily_agreement_summary.csv`. These records preserve sensor and monitor identities, dates, units, AQI convention, eligibility, and missing-data context. Christina developed and ran tests across connected parts of her implementation. `test_aqi_precision.py` checks averaging, AQI breakpoint behavior, and invalid inputs; `test_aqi_validation.py` checks the validator; and `test_reference_agreement.py` checks reference matching, exclusions, duplicate dates, incompatible units, and error calculations. Her AQI precision and reference test run reported **26 passes**. `test_particulates.py` exercises inherited and measurement-specific class behavior. `test_feature_causality.py` checks exact horizon pairing and future-data leakage. `test_spatial_lag_features.py` covers geographic eligibility, inverse-distance weights, unavailable neighbors and targets, insufficient history, weather timing, and feature-table compatibility; its run with the causality tests reported **14 passes**. `test_baseline_windows.py` covers rolling-window availability. Christina ran the connected notebook and checked feature values, weather readings, and future target labels against aligned observations. She contributed course-requirement evidence to `requirement_mapping.md`, reviewed interfaces in `forecasting_interface_review.md`, and contributed to the shared `forecasting.md`, `final_verification.md`, and `README.md`. She expanded the README contribution details and added the project video link. Her documentation covers AQI conventions and limitations, weather coverage, forecast-time alignment, feature and baseline use, and map reproduction. | **Events, next-day results, and reproducibility.** Shengyong implemented elevated-event assessment, including detected episodes, missed high readings, and false alarms, and a separate next-day mean comparison with daily coverage rules (`b445910`). His event section in `main.ipynb` applies the training-period 90th-percentile threshold of **16.74 µg/m³**. It reports detected, missed, and unavailable episodes; false-positive and false-negative hours; and signed lead times by model and horizon. Shengyong generated and displayed `actual_predictions.png`, `forecast_errors.png`, and `event_results.png`, and saved prediction and exclusion tables, scores, event summaries, model details, configurations, and timing records. His final notebook section displays saved November–December hourly test scores and next-day mean validation and test scores; it identifies that the holdout had first been evaluated for an earlier model set. He documented results and reproduction in `week3_results.md`, `week3_legacy_results.md`, `reproduction.md`, `reproduction_legacy.md`, `setup.md`, and shared final-verification documentation. Shengyong tested an earlier version on Windows: **16 notebook code cells ran and 363 tests passed**. He found that `check-data` treated paths and file order differently on Windows even though all **11 packaged files** matched the manifest in size and hash. He corrected the Windows data check, restored missing validation and replay sections, and corrected the README’s description of how the saved Week 3 results are generated (`a2c1642`, `a500efc`). Windows CI subsequently passed. In the final packaged-data run on Mac, he verified **all 11 input hashes**, executed **all 20 notebook code cells**, passed **365 default tests**, and reproduced the published README results. |
| **Project video.** Christina planned, filmed, narrated, screen-recorded, edited in iMovie, and uploaded the complete project video as **Unlisted**. In the opening pitch, she introduced the PM2.5 health and pollution-warning motivation, intended users, features, benefits, and historical-study scope. In the live Jupyter demonstration, she ran notebook cells with actual packaged inputs and displayed outputs. She explained how `AirQualityDataset`, preprocessing, `rolling_replay`, forecasting, `AQIValidator`, the feature builder, and rolling baseline connect the data to results. She showed the **350 eligible paired days in 2022** and approximately **+2.25 µg/m³** PurpleAir–EPA concentration bias; the matched one- and six-hour comparison with persistence; charts; and the interactive sensor map. The demonstration also showed Shengyong’s loading, alignment, replay, forecast records, and evaluation work. Christina timed the cell-by-cell recording, incorporated Shengyong’s feedback into the narration, checked viewer access, and placed the Unlisted link in the README’s **Project Video** section. | **Technical guidance for the video.** Shengyong reviewed the demonstration plan. He suggested showing persistence alongside the random forest and rolling baseline and explaining the approximately **+2.25 µg/m³** concentration bias. He also suggested the map’s relative saved path, distinct EPA marker and legend, and circle radius tied to the feature setting. Christina incorporated those suggestions into the map and recording workflow. Shengyong provided essential details, troubleshooting steps, and suggested narration additions for the **350 eligible paired days in 2022** and approximately **+2.25 µg/m³** PurpleAir–EPA concentration bias; the matched one- and six-hour comparison with persistence; charts; and the interactive sensor map. The demonstration also showed Shengyong’s loading, alignment, replay, forecast records, and evaluation work. |

## Project Video — YouTube Unlisted Link

## Project Video Link: https://youtu.be/tWDsRzUTBvQ - Christina Bennett & Shengyong Zhang CPE551 Project

Air Quality & PM2.5 Programming & Predictive Modeling of Environmental Harm & Human Health
