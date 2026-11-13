This is the Environmental Protection Agency (EPA) source inventory for the Air Quality Index and Pollution Particulate (PM2.5) program. 
This inventory examines and determines the following components, including (1) [exact archive/internal filenames],(2) [sizes],
(3)[data shapes], (4) [row counts], (5) [measurement fields], (6) [units],(7) [timestamps], 
(8) [coordinates], (9) [sensor identifiers], ([3]-[9] Are documented in Table 1) (10) [sources], and (11) [reuse conditions]. 
UTC will be used to align hourly observations. Actual date coverage and source time conventions will be documented for each dataset. 
EPA daily summaries retain their local-standard-date meaning.

## 1. [Exact Archive/ Internal File Names] 
There are 8 Environmental Protection Agency Datasets covered by this inventory, a corresponding csv within each zip. : 

[1] ` AQI by County 2022.zip ` the contents within this zip are ` daily_aqi_by_county_2022.csv `  

[2] ` PM2.5 FRM_FEM Mass (88101)2022.zip ` the contents within this zip are ` daily_88101_2022.csv ` 

[3] ` PM2.5 non FRM_FEM Mass (88502) 2022.zip ` the contents within this zip are ` daily_88502_2022.csv ` 

[4] ` PM2.5 Speciation 2022.zip `  the contents within this zip are ` daily_SPEC_2022.csv ` 

[5] ` PMc Mass (86101) 2022.zip ` the contents within this zip are ` daily_86101_2022.csv ` 

[6] ` Hourly_88101_2021.zip ` the contents within this zip are ` hourly_88101_2021.csv ` 

[7] ` Hourly_88101_2022.zip ` the contents within this zip are ` hourly_88101_2022.csv ` 

[8] ` Hourly_88101_2023.zip ` the contents within this zip are ` hourly_88101_2023.csv ` 


## 2. [Sizes] 
EPA size files. This list contains the sizes of zips, and csv contents within. 

[1] ` AQI by County 2022.zip ` is 1.6MB ,  ` daily_aqi_by_county_2022.csv ` is 26.2 MB  

[2] ` PM2.5 FRM_FEM Mass (88101)2022.zip` is 9.7 MB ,  ` daily_88101_2022.csv ` is 322.2 MB 

[3] ` PM2.5 non FRM_FEM Mass (88502) 2022.zip ` is 2.2 MB , ` daily_88502_2022.csv ` is 74.3 MB 

[4] ` PM2.5 Speciation 2022.zip ` is 15.8 MB , ` daily_SPEC_2022.csv ` is 699.9 MB 

[5] ` PMc Mass (86101) 2022.zip ` is 635 KB  , ` daily_86101_2022.csv ` is 18.8 MB

[6] ` Hourly_88101_2021.zip ` is  68.9 MB  , ` hourly_88101_2021.csv ` is 2.38 GB

[7] ` Hourly_88101_2022.zip ` is 75.8 MB , ` hourly_88101_2022.csv ` is 2.63 GB 

[8] ` Hourly_88101_2023.zip ` is 77MB , ` hourly_88101_2023.csv ` is 2.63 GB 


## 3-9. TABLE 1 (3)[Data Shapes] (4) [Row Counts] (5) [Measurement Fields] (6) [Units] (7) [Timestamps] (8) [Coordinates] (9) [Sensor Identifiers]

Christina Bennett obtained the metadata in Table 1 by creating notebook ` EPA_source_inventory Table 1 [3-9] .ipynb `
Shapes are reported as (data rows, columns), excluding the header row. 
The table consolidates the findings for all eight EPA CSV files.

| CSV File | Shape / Row Count | Measurement Fields | Units | Timestamps | Coordinates | Sensor / Site Identifiers |
|---|---|---|---|---|---|---|
| `daily_aqi_by_county_2022.csv` | (324751, 10) | `AQI`, `Category`, `Defining Parameter`, `Defining Site`, `Number of Sites Reporting`. Defining pollutants: CO, NO2, Ozone, PM10, PM2.5. | AQI is unitless; no `Units of Measure` column. | `Date`: 2022-01-01 through 2022-12-31. | Not present. | `State Code`, `County Code` identify the county; `Defining Site` identifies the AQI-defining site. |
| `daily_88101_2022.csv` | (863466, 29) | Parameter `88101`: PM2.5 - Local Conditions. Daily statistics include `Arithmetic Mean`, `1st Max Value`, and `AQI`. Sample durations: `1 HOUR`, `24 HOUR`, `24-HR BLK AVG`. | `Micrograms/cubic meter (LC)` | `Date Local`: 2022-01-01 through 2022-12-31. | Latitude: 17.712474 to 64.84593; longitude: -159.36624 to -64.784868. | `State Code`, `County Code`, `Site Num`, `POC`. |
| `daily_88502_2022.csv` | (200002, 29) | Parameter `88502`: Acceptable PM2.5 AQI & Speciation Mass. Daily statistics include `Arithmetic Mean`, `1st Max Value`, and `AQI`. Sample durations: `1 HOUR`, `24 HOUR`, `24-HR BLK AVG`. | `Micrograms/cubic meter (LC)` | `Date Local`: 2022-01-01 through 2022-12-31. | Latitude: 18.216038 to 68.637233; longitude: -160.508331 to -64.795972. | `State Code`, `County Code`, `Site Num`, `POC`. |
| `daily_SPEC_2022.csv` | (1946625, 29) | Multiple chemical-component and auxiliary parameters, identified by `Parameter Code` and `Parameter Name`; daily statistics include `Arithmetic Mean` and `1st Max Value`. Full parameter list retained in the inspection notebook. Sample durations: `1 HOUR`, `2 HOUR`, `24 HOUR`. | Parameter-dependent: Cubic meter; Degrees Centigrade; Inverse 100 Megameters; Micrograms/cubic meter (LC); Millimeters (mercury); Percent. | `Date Local`: 2022-01-01 through 2022-12-31. | Latitude: 17.955378 to 68.637233; longitude: -160.508331 to -64.795972. | `State Code`, `County Code`, `Site Num`, `POC`. |
| `daily_86101_2022.csv` | (54417, 29) | Parameter `86101`: PM10-2.5 - Local Conditions. Daily concentration statistics include `Arithmetic Mean` and `1st Max Value`. Sample durations: `1 HOUR`, `24 HOUR`. | `Micrograms/cubic meter (LC)` | `Date Local`: 2022-01-01 through 2022-12-31. | Latitude: 18.334399 to 68.637233; longitude: -160.508331 to -64.795972. | `State Code`, `County Code`, `Site Num`, `POC`. |
| `hourly_88101_2021.csv` | (8620507, 24) | Parameter `88101`: PM2.5 - Local Conditions. Concentration field: `Sample Measurement`; additional fields include `MDL`, `Uncertainty`, `Qualifier`, and measurement-method information. | `Micrograms/cubic meter (LC)` | `Date Local`: 2021-01-01 through 2021-12-31. `Date GMT`: 2021-01-01 through 2022-01-01. Both `Time Local` and `Time GMT` contain times at minutes `:00` and `:26`, across hours 00–23. | Latitude: 19.063186 to 61.534163; longitude: -159.36624 to -68.016195. | `State Code`, `County Code`, `Site Num`, `POC`. |
| `hourly_88101_2022.csv` | (9505464, 24) | Parameter `88101`: PM2.5 - Local Conditions. Concentration field: `Sample Measurement`; additional fields include `MDL`, `Uncertainty`, `Qualifier`, and measurement-method information. | `Micrograms/cubic meter (LC)` | `Date Local`: 2022-01-01 through 2022-12-31. `Date GMT`: 2022-01-01 through 2023-01-01. Both `Time Local` and `Time GMT` contain times at minutes `:00` and `:26`, across hours 00–23. | Latitude: 19.060655 to 61.534163; longitude: -159.36624 to -67.061325. | `State Code`, `County Code`, `Site Num`, `POC`. |
| `hourly_88101_2023.csv` | (9350315, 24) | Parameter `88101`: PM2.5 - Local Conditions. Concentration field: `Sample Measurement`; additional fields include `MDL`, `Uncertainty`, `Qualifier`, and measurement-method information. | `Micrograms/cubic meter (LC)` | `Date Local`: 2023-01-01 through 2023-12-31. `Date GMT`: 2023-01-01 through 2024-01-01. Both `Time Local` and `Time GMT` contain times at minutes `:00` and `:26`, across hours 00–23. | Latitude: 18.420089 to 61.534163; longitude: -158.088613 to -66.150615. | `State Code`, `County Code`, `Site Num`, `POC`. |

  Important: The data above in Table 1 describes the complete EPA file source inventory, before filtering specifically for San Francisco. 

  ## Data Source Information: 10 [Sources] (11) [Reuse Conditions]

### Sources

` Source information ` and source URL's for all EPA zip and csv files are extracted from ` Pre-Generated Data Files ` at https://aqs.epa.gov/aqsweb/airdata/download_files.html
  From ` Pre-Generated Data Files ` , ` Particulates ` was used to obtain daily data across the corresponding categories: 
 ` PM2.5 FRM/FEM Mass (88101)	` ` PM2.5 non FRM/FEM Mass (88502) `  ` PMc Mass (86101) `	` PM2.5 Speciation `	

  ' Daily AQI Air Quality Index ' was used to obtain daily AQI values. PM2.5 Particulates containing hourly data was obtained from ' Particulates'


### Reuse Conditions

` Reuse Conditions ` indicates we've used permissible data, as noted by the EPA. https://www.epa.gov/outdoor-air-quality-data/do-i-need-request-permission-use-monitoring-data-and-graphics-airdata
  Specifically: "The ambient monitoring data in EPA’s Air Quality System (AQS) are public domain. You are welcome to download the data and use freely, without submitting a request."
  Additionally, data licensing information clarifies all data produced by EPA is public domain: https://edg.epa.gov/epa_data_license.html. 
