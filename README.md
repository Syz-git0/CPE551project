# CPE551project

## Our Python program will analyze historical San Francisco air quality and forecast PM2.5 concentrations to support earlier pollution warnings for residents, community organizations, and air quality agencies. 


Two engineers; **Christina Bennett & Shengyong Zhang**, have built a program intended to provide accurate, fast paced predictions of harmful pollutants adversely effecting air quality index, and thus human health.




### The Problem: 
Larger cities such as San Francisco often have higher levels of pollution due to various factors like transportation, population, congestion, construction, etc. As a result, increased levels of pollution leads to diminished air quality index, and an increase of harmful pollution particulates such as _PM2.5_ which has direct negative implications on human health. PM2.5 consists of very fine and tiny particles more easily inhaled by the human lungs, and AQI [Air Quality Index] predictions such as on mobile devices, often notify individuals of harmful AQI levels when they're already outside, or only few hours before, leaving less time to prepare and adjust. 

### How We Plan To Solve: 
Thus, our program intends to solve for (1) accuracy and (2) notification time, by implementing the methods and approach explained in detail below. We intend to create a program that will notify populations of harmful AQI levels with a larger notification window, while maintaining accuracy of predictions. Additionally, we intend to enhance the usefulness and awareness of this notification, thus giving humans who may be outside at any given moment, or intend to be (traveling, working, attending an event, etc) an earlier alert of when AQI levels are projected to be harmful, and when those levels illustrate direct implications of particulates like PM2.5 (and substrates detailed), that can potentially result in inhalation of those harmful particles, and effect ones' lungs/overall health. 


The primary goal of our program is to evaluate both prediction accuracy and advance notice of elevated pollution, using past readings from a target sensor and nearby sensors. Our period of observation includes 2021-2023, and our comparisons will account for overlapping dates, locations, units, and measurement intervals. 


## What is 'Good' and What is 'Hazardous' 

(please see data/ )

### EPA AQI and Daily PM2.5 Categories Applicable to San Francisco

The program uses EPA's AQI framework when interpreting compatible EPA, PurpleAirSF, and BAAQMD observations. The table below presents the most recent **updated EPA breakpoints**, effective May 6, 2024.

PM2.5 concentrations are **24-hour averages in µg/m³**, not individual hourly readings. AQI is unitless.

| Category | AQI Range | Daily PM2.5 Concentration (µg/m³) |
|---|---|---|
| Good | 0–50 | 0.0–9.0 |
| Moderate | 51–100 | 9.1–35.4 |
| Unhealthy for Sensitive Groups | 101–150 | 35.5–55.4 |
| Unhealthy | 151–200 | 55.5–125.4 |
| Very Unhealthy | 201–300 | 125.5–225.4 |
| Hazardous | 301–500 | 225.5–325.4 |

These national EPA categories apply specifically in San Francisco. Using the same scale does not make measurements from different instruments _interchangeable_.

Our observations cover 2021–2023. The breakpoint version used for historical AQI comparisons will be documented separately.

#### Authoritative Sources

[Air Quality Index (AQI) Basics](https://www.airnow.gov/aqi/aqi-basics/?)

[Bay Area District Clean Air for All](https://www.baaqmd.gov/About-Air-Quality/Air-Quality-Forecast)

[Air Quality Index (AQI) for Particulate Matter](https://www.epa.gov/system/files/documents/2024-02/pm-naaqs-air-quality-index-fact-sheet.pdf)


 For our data and scoping process, our sources include: PurpleAirSF-1H (data.npy, sensor_loc.csv, IDs.json, and map.html), EPA AirData, and Bay Area Air Quality Management District (BAAQMD) monitoring records (2021-2023). PurpleAirSF identifies 112 sensors, 13,633 time steps, and 19 measurement fields, with array dimensions and timestamp metadata. Our EPA selections include 2022 PM2.5 FRM/FEM mass (88101), non-FRM/FEM mass (88502), PMc mass (86101), PM2.5 speciation, and county AQI, as well as hourly 88101 files for 2021-2023.  PMc focuses on course particulate matter rather than a PM2.5 subtype, and the speciation will further describe the particle composition. So these are separate supporting measurements instead if interchangeable targets, but they assess where compatible observations exist. We do not currently plan to use any synthetic datasets, we’ve documented sources, reuse permissions, and sampling limitations.  
 _For the EPA hourly component, the repository now includes San Francisco County subsets extracted from the original 2021, 2022, and 2023 hourly 88101 CSVs. Christina filtered these files using California state code `06` and San Francisco County code `075`, retaining all 24 original columns and all matching records without averaging or changing measurement values or timestamps. The resulting files; `hourly_88101_2021_sf.zip`, `hourly_88101_2022_sf.zip`, and `hourly_88101_2023_sf.zip` are stored in `data/epa/`, alongside the five **original** daily EPA ZIPs. The original nationwide hourly files remain the documented sources; the SF subsets provide the geographically relevant hourly observations packaged with the project. The extraction process is recorded in `EPA_SF_Hourly_Extraction.ipynb`._ 

For processing and forecasting, we will clean invalid and duplicate records as well as standardize timestamps and units to sufficiently match sensors to the suitable reference stations. The trailing 6hr and 24hr concentration averages will summarize trends alongside unsmoothed hourly readings so spikes remain visible, and a rolling average baseline can be compared with random forest using the lagged target readings, distance weighted nearby sensor readings, aligned humidity, temperature, and wind speed (where available). The primary horizons are one and six hours ahead and next day mean predictions are extensions. So the features will use data and information available at the forecast time.  

Lastly, for the validation as well as the program outputs we’ll use chronological training, validation, as well as test periods to account for future data leakage, and for preprocessing and model fitting we’ll solely use training data. We will compare forecast and observed PM2.5 using mean absolute error and root mean squared error (MAE/RMSE) and assess elevated event detection. The deterministic EPA piecewise linear function that is commonly used (interpolation helper) will convert valid daily PM2.5 concentration averages into a PM2.5 AQI sub index documented with completeness, truncation, rounding, and breakpoint version. The rolling windows are trend

## Data and running the program

Air quality data and loading utilities for Group 21.

- [EPA 2022 datasets](docs/epa_data.md): the five original daily ZIP files are now supplied under `data/epa/`, replacing the previously documented `data/EPA2022/` location. These archives can be read directly without extracting or recompressing.
- [EPA hourly San Francisco subsets](data/epa/data_manifest.md): `hourly_88101_2021_sf.zip`, `hourly_88101_2022_sf.zip`, and `hourly_88101_2023_sf.zip` are supplied under `data/epa/`. Each contains its corresponding `_sf.csv`, retaining all original columns and records matching San Francisco County.
- [EPA source inventory](epa_inventory/epa_source_inventory.md): documents the eight original EPA sources and three derived SF hourly subsets.
- [PurpleAir data](docs/purpleair_data.md): observations and sensor metadata under `data/PurpleAirSF-1H/`.
- [Data format and loaders](docs/data_format.md).
- [BAAQMD Public Data Center](https://www.baaqmd.gov/en/Public-Data-Center): provides local monitoring information for interpreting reference observations and checking compatible hourly to daily concentration comparisons. EPA and BAAQMD records from the same underlying monitor must not be counted as independent observations. **The website (BAAQMD) is a reference source, not a live control for the program** 

Install dependencies with `python -m pip install -r requirements.txt`. The existing loader command is `python code/main.py`, intended to load PurpleAir and report the San Francisco County records in the five daily EPA ZIPs. Run `python -m pytest` to check the loaders.

**Integration update:** The loader paths and supporting documentation need to reflect `data/epa/`. The three SF hourly archives also require loading/preprocessing integration. Their upload does not establish that the existing command already processes them.

The original nationwide EPA hourly archive remains designated for local storage in `data/archive/epa_hourly/`, excluded from Git. The default program does not require that full nationwide archive. The three SF hourly subsets are separately included in `data/epa/` so their observations are available from the repository without requiring the nationwide files.
