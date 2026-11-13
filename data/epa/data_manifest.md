# EPA Data Files

Christina Bennett · Group 21 · Created: 2026-11-12 



## 1. Purpose and relationship to the project

Our Python program analyzes historical San Francisco air quality and forecasts Particulate Matter 2.5 concentrations to evaluate prediction accuracy and provide earlier notice of elevated pollution.

This manifest explains:

- Which EPA datasets are supplied with the repository.
- How those datasets relate to the project's hourly and daily analyses.
- How the San Francisco hourly subsets were produced.
- The differences between PM2.5 mass, non-FRM/FEM mass, coarse particulate mass, and chemical speciation.
- The relevance of BAAQMD monitoring information.
- The filenames, geographic scope, identifiers, and time conventions that must remain consistent during loading and preprocessing.

The source inventory documents **11 entries: eight original EPA datasets and three derived San Francisco County hourly subsets**.

The repository supplies **eight EPA ZIP files** in `data/epa/`:

- Five original daily EPA archives for 2022.
- Three San Francisco County hourly subset archives for 2021, 2022, and 2023.

The three original nationwide hourly archives remain documented as the sources of the SF subsets. They are not three additional datasets that must be loaded alongside their subsets for the same San Francisco observations.

Each supplied ZIP contains its corresponding CSV. Extracted CSV copies are not uploaded separately.

The full source inventory is available in:
[`epa_source_inventory.md`](../../epa_inventory/epa_source_inventory.md).

## 2. EPA files supplied in `data/epa/`

The daily files retain their original broader geographic coverage. The three hourly subset files contain only records matching San Francisco County, California.

Shapes are reported as **(data rows, columns)**, excluding the header row. Archive sizes below are approximate displayed sizes.

| Inventory entry | ZIP supplied in the repository | CSV inside the ZIP | Year | Geographic coverage | CSV shape | Approximate ZIP size |
|---|---|---|---|---|---|---|
| 1 | `AQI by County 2022.zip` | `daily_aqi_by_county_2022.csv` | 2022 | Original county-level coverage | (324751, 10) | 1.6 MB |
| 2 | `PM2.5 FRM_FEM Mass (88101)2022.zip` | `daily_88101_2022.csv` | 2022 | Original source coverage | (863466, 29) | 9.7 MB |
| 3 | `PM2.5 non FRM_FEM Mass (88502) 2022.zip` | `daily_88502_2022.csv` | 2022 | Original source coverage | (200002, 29) | 2.2 MB |
| 4 | `PM2.5 Speciation 2022.zip` | `daily_SPEC_2022.csv` | 2022 | Original source coverage | (1946625, 29) | 15.8 MB |
| 5 | `PMc Mass (86101) 2022.zip` | `daily_86101_2022.csv` | 2022 | Original source coverage | (54417, 29) | 635 KB |
| 9 | `hourly_88101_2021_sf.zip` | `hourly_88101_2021_sf.csv` | 2021 | San Francisco County only | (8484, 24) | 60 KB |
| 10 | `hourly_88101_2022_sf.zip` | `hourly_88101_2022_sf.csv` | 2022 | San Francisco County only | (8626, 24) | 61 KB |
| 11 | `hourly_88101_2023_sf.zip` | `hourly_88101_2023_sf.csv` | 2023 | San Francisco County only | (7842, 24) | 55 KB |

The inventory numbers remain aligned with the full source inventory. Entries 6–8 refer to the original nationwide hourly sources listed below.

Filenames are case-sensitive in many execution environments. The derived SF filenames begin with lowercase `hourly`.

## 3. Original nationwide hourly sources

The following original hourly datasets were inspected and used to create the SF subsets:

| Inventory entry | Original archive | Original internal CSV | Original CSV shape | Approximate ZIP size |
|---|---|---|---|---|
| 6 | `Hourly_88101_2021.zip` | `hourly_88101_2021.csv` | (8620507, 24) | 68.9 MB |
| 7 | `Hourly_88101_2022.zip` | `hourly_88101_2022.csv` | (9505464, 24) | 75.8 MB |
| 8 | `Hourly_88101_2023.zip` | `hourly_88101_2023.csv` | (9350315, 24) | 77 MB |

These original files cover multiple geographic areas. Their extracted CSV sizes are approximately 2.38 GB, 2.63 GB, and 2.63 GB, respectively.

Each original hourly ZIP exceeded GitHub's 25 MiB ordinary browser-upload limit. None exceeded GitHub's 100 MiB regular Git file limit.

The project focuses on San Francisco, so the repository supplies geographically filtered hourly records rather than requiring the full nationwide hourly archives for its SF analysis.

The original files remain relevant to source provenance, the nationwide inventory results, and reproduction of the extraction. Their inventory entries must not be overwritten with the smaller SF subset statistics.

The existing project documentation designates `data/archive/epa_hourly/` as the local-only archive location. This manifest does not assert that the original files are present on every member's computer.

## 4. San Francisco extraction and reproducibility

Christina created the SF subsets using:
[`EPA_SF_Hourly_Extraction.ipynb`](EPA_SF_Hourly_Extraction.ipynb).

The notebook processes the three original hourly CSVs sequentially and selects records using:

- `State Code`: `06`, California.
- `County Code`: `075`, San Francisco County.

The extraction:

- Reads the original CSVs without requiring Excel to display them.
- Retains all rows matching both geographic identifiers.
- Retains all 24 original columns.
- Preserves measurement values, timestamp fields, monitor identifiers, units, qualifiers, and method information.
- Writes one SF CSV per year.
- Packages each SF CSV into its corresponding ZIP.
- Reports the resulting row count, column count, and ZIP size.

The extraction does not average readings, convert timestamps, fill missing hours, interpolate measurements, remove flagged records, or create synthetic observations.

The supplied SF files therefore remain subject to the project's subsequent data-quality checks and preprocessing.

Running the program with the supplied SF ZIPs does not require repeating the nationwide extraction. Reproducing the extraction itself requires the original hourly CSVs.

The original-source and SF-subset inspection results are documented in the inspection notebook maintained under:
[`epa_inventory/`](../../epa_inventory/).

## 5. Confirmed SF hourly reference monitor

Inspection of all three SF subsets identified:

| Field | Observed value |
|---|---|
| State Code | `06` |
| County Code | `075` |
| Site Num | `0005` |
| AQS site identifier | `06-075-0005` |
| Parameter Code | `88101` |
| Parameter Name | `PM2.5 - Local Conditions` |
| POC | `3` |
| Latitude | `37.765946` |
| Longitude | `-122.399044` |
| Coordinate datum | `WGS84` |
| Concentration field | `Sample Measurement` |
| Concentration units | `Micrograms/cubic meter (LC)` |

The site identifier corresponds to San Francisco-Arkansas Street in CARB's monitoring-site information.

The extracted reference data represents one observed site and parameter/POC combination. It must not be described as measurements from every San Francisco neighborhood or every PurpleAir sensor.

## 6. Particulate measurement categories and project importance

### Table 1. Differences between the particulate measurement categories

These categories describe particle size, measurement method, or chemical composition. They are not four interchangeable PM2.5 subtypes.

| Metric | Definition | How data collection works | Relevance to health, modeling, and this project |
|---|---|---|---|
| **PM2.5 mass, including the selected FRM/FEM category** | Mass concentration of fine particles with aerodynamic diameters generally **≤ 2.5 μm**. The selected EPA mass parameter is `88101`, named `PM2.5 - Local Conditions`. | The selected AirData category contains FRM/FEM mass measurements. The specific measurement method must be identified from the applicable records and metadata. Daily summaries and hourly records represent different reporting intervals. | Fine particles can penetrate deeply into the lungs and are associated with harmful health effects. **Project importance:** PM2.5 concentration is the primary forecasting target. Compatible reference observations support evaluation of forecast accuracy. Valid daily PM2.5 concentrations also support calculation of a PM2.5 AQI sub-index using documented conversion rules. |
| **PM2.5 non-FRM/FEM mass** | PM2.5 mass reported under the selected AirData category `88502`, named `Acceptable PM2.5 AQI & Speciation Mass`. It measures fine-particle mass, not a different particle-size class. | Includes applicable non-FRM/FEM continuous-monitor and speciation-mass measurements reported to AQS. Records must be assessed using their methods, durations, qualifiers, and units. This EPA dataset is separate from the project's PurpleAirSF dataset. | Additional PM2.5 observations can support comparisons and analysis of measurement differences. **Project importance:** Provides supporting mass records for checking consistency and investigating bias where compatible observations exist. It must not be assumed to be raw, uncorrected PurpleAir data or interchangeable with every reference measurement. |
| **PMc mass** | Coarse particulate mass, commonly expressed as **PM₁₀ − PM₂.₅**, representing the **2.5–10 μm** particle-size fraction. The selected EPA parameter is `86101`, named `PM10-2.5 - Local Conditions`. | Can be determined from compatible PM10 and PM2.5 measurements using the applicable measurement procedure. The supplied EPA dataset already reports the coarse-mass parameter. Unrelated PM10 and PM2.5 records must not simply be subtracted. | Coarse particles can also contribute to harmful particulate exposure. **Project importance:** Helps examine whether an event involves fine particles, coarse particles, or both. Compatible coarse-mass measurements can support event interpretation and assessment of additional forecasting features. PMc is not a PM2.5 subtype and does not replace the PM2.5 target. |
| **PM2.5 speciation** | Measurements of the chemical components contributing to PM2.5 mass, such as elemental carbon, organic carbon, sulfate, nitrate, and measured elements. | Chemical analysis of collected samples and other parameter-specific methods. The supplied `daily_SPEC_2022.csv` contains multiple parameters, including auxiliary measurements, with parameter-dependent units and sampling durations. | Composition helps investigate pollution sources and differences between events with similar total PM2.5 mass. **Project importance:** Adds chemical context for interpreting pollution episodes and assessing relevant supporting variables where sampling aligns. Speciation alone does not establish an individual's health outcome, uniquely identify a source, or demonstrate that one particle mixture is harmless. |

PurpleAir supplies a separate low-cost sensor dataset used in the project's forecasting and comparison work. Its measurements require their own metadata, timestamp checks, and calibration assessment. They are not automatically equivalent to EPA parameter `88502`.

The four categories above must remain distinguishable in data loading, preprocessing, comparisons, and written interpretation.

## 7. County AQI and PM2.5 concentration are different quantities

`daily_aqi_by_county_2022.csv` supplies county-level AQI information, including the defining pollutant and defining site.

AQI is unitless. PM2.5 concentration is a physical mass concentration reported in units such as μg/m³.

County AQI can be defined by a pollutant other than PM2.5. Therefore, an overall county AQI value must not automatically be treated as the PM2.5 AQI sub-index.

The project will distinguish:

- Observed hourly PM2.5 concentrations.
- Daily PM2.5 concentration summaries.
- Calculated daily PM2.5 AQI sub-indices.
- Reported overall county AQI and its defining pollutant.

Hourly concentrations are averaged over the applicable daily measurement window before the documented daily PM2.5 AQI conversion is applied. Hourly AQI values are not averaged to calculate the daily PM2.5 AQI.

Breakpoint version, concentration truncation, AQI rounding, and completeness rules must be documented.

## 8. BAAQMD source relevance

The Bay Area Air Quality Management District, referred to here as BAAQMD, provides local monitoring information relevant to San Francisco.

Its Public Data Center provides access to current and historical air-quality and weather information from the district's monitoring network.

For this project, BAAQMD information supports:

1. **Local reference identification.** Understanding the monitoring station, location, measured pollutant, and available reporting information associated with SF reference observations.
2. **Hourly-to-daily verification.** Examining compatible hourly concentration records and their daily summaries to check the project's aggregation and comparison logic.
3. **Source interpretation.** Understanding the local monitoring context behind measurements also distributed through EPA AQS/AirData.
4. **Discrepancy investigation.** Checking differences involving station selection, averaging periods, time conventions, missing observations, data revisions, and reporting methods.
5. **Meteorological context.** Identifying relevant weather information and its coverage for the forecasting design.

The extracted EPA SF site `06-075-0005` corresponds to San Francisco-Arkansas Street, identified by CARB as a Bay Area AQMD monitoring site.

BAAQMD and EPA records for the same underlying monitor must not automatically be treated as two independent sets of observations. Their relationship must be documented to avoid counting the same measurements twice.

BAAQMD's website is a reference and data-access source. It does not control the Python program, and merely linking to a web page does not make the page's numerical readings available to the program.

This manifest does not list an additional downloaded BAAQMD dataset among the eight supplied EPA ZIPs. Any additional BAAQMD measurements used as required program inputs must be recorded, sourced, and supplied in a reproducible form.

The hourly-to-daily verification process must compare compatible concentrations from the same relevant monitor, pollutant, units, measurement basis, and daily window. An exact match is not assumed solely because both sources are official.

BAAQMD reference pages:

- [Public Data Center](https://www.baaqmd.gov/en/Public-Data-Center)
- [Air Quality Monitoring](https://www.baaqmd.gov/About-Air-Quality/Air-Quality-Measurement)
- [CARB site information for San Francisco-Arkansas Street](https://ww3.arb.ca.gov/carbapps/qaweb/iframe_site2.php?s_arb_code=90306)
- [Bay Area Air Quality Management District PM2.5 Fine Particulate Matter](https://www.baaqmd.gov/about-air-quality/current-air-quality/air-monitoring-data/#/aqi?date=2026-11-13&id=316&view=hourly) 

## 9. Time alignment, coverage, and data quality

The project's observation scope includes 2021–2023. The five supplied daily EPA datasets cover 2022; the three SF hourly subsets cover records within their respective 2021, 2022, and 2023 source years.

These sources must not be described as having identical coverage.

The SF hourly files preserve:

- `Date Local`
- `Time Local`
- `Date GMT`
- `Time GMT`

UTC will be used for compatible hourly alignment. The original source fields remain unchanged in the packaged subsets.

Daily EPA comparisons retain the applicable local-standard-date meaning. UTC calendar days and local-standard days must not be treated as interchangeable.

The inspection found no blank date/time pairs in the retained SF records. This means each retained row has populated timestamp fields. It does not mean every hour of each year is present.

Before aggregation or modeling, preprocessing must assess:

- Duplicate timestamps and monitor records.
- Missing hourly observations and valid-hour completeness.
- Missing, invalid, or flagged measurements.
- Measurement-method and unit compatibility.
- Actual overlap with PurpleAir observations.
- Spatial compatibility between the reference monitor and target sensors.
- Availability of supporting coarse-mass, speciation, and weather observations.

The SF extraction retained source qualifiers and method fields. Geographic filtering is not equivalent to completing data-quality screening.

Daily and rolling summaries must apply documented completeness rules. Missing hours must not silently be interpreted as zero concentration.

## 10. Program integration and submission reproducibility

The agreed repository location for the eight supplied EPA ZIPs is:

`data/epa/`

Loaders must use the exact archive and internal CSV filenames documented in this manifest. Paths must be resolved from the project structure rather than Christina's personal Mac folders.

The loaders may read CSVs directly from ZIPs or extract them as part of a documented setup process. Required execution must not depend on manually supplied private copies of the original nationwide hourly archive.

The supplied SF hourly observations support hourly EPA alignment and comparison without requiring the full nationwide hourly files to be uploaded.

The five original daily EPA files still require geographic selection and parameter-specific handling for San Francisco analysis.

Uploading and documenting the datasets does not by itself verify loading, preprocessing, forecasting, or testing. Those components must be integrated and tested against the supplied files.

For final submission:

- `main.ipynb` is the main program.
- Supporting functions and classes are organized into `.py` modules.
- The README documents setup, dependencies, kernel information, execution, and tests.
- All data required by the submitted program is accessible through the documented project package.
- The grader must be able to execute the program without access to a group member's private laptop or OneDrive session.

The extraction and inspection notebooks document data preparation and provenance. They do not replace the final `main.ipynb` or the program's supporting modules.

## 11. Sources and reuse documentation

The original EPA files were obtained from:

[EPA AirData: Pre-Generated Data Files](https://aqs.epa.gov/aqsweb/airdata/download_files.html)

File definitions and field documentation:

[AirData Download Files Documentation](https://aqs.epa.gov/aqsweb/airdata/FileFormats.html)

Detailed original-source information, archive sizes, inspection results, and reuse conditions are recorded in:

[`epa_source_inventory.md`](../../epa_inventory/epa_source_inventory.md)

The three SF hourly subsets are geographically filtered derivatives of the original EPA records. They preserve their EPA source provenance and are not synthetic datasets.

Scientific and monitoring references:

- [EPA Particulate Matter Basics](https://www.epa.gov/pm-pollution/particulate-matter-pm-basics)
- [EPA technical note on PM2.5 continuous monitoring and speciation reporting](https://www.epa.gov/aqs/aqs-memos-technical-note-reporting-pm25-continuous-monitoring-and-speciation-data-air-quality)
- [EPA Chemical Speciation Network quality-assurance documentation](https://www.epa.gov/sites/default/files/2020-04/documents/csn_qapp_v120_05-2012.pdf)
- [EPA Air Quality System](https://www.epa.gov/aqs)
- [BAAQMD Public Data Center](https://www.baaqmd.gov/en/Public-Data-Center)
- [CARB San Francisco-Arkansas Street site information](https://ww3.arb.ca.gov/carbapps/qaweb/iframe_site2.php?s_arb_code=90306)
