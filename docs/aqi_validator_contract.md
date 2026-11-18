# AQIValidator Input and Output Contract

Christina Bennett · 11-13-26 
Group 21 

## Purpose

The future `AQIValidator` will consume an `AirQualityDataset` object,
obtain the selected concentration series and metadata, and return
identifiable daily comparison records.

This document defines required future behavior. It does not claim that
the validator class or the proposed output fields already exist.

## 1. Existing dataset interface

The interface below is taken from Shengyong's `AirQualityDataset`
implementation in `code/airquality/dataset.py`.

| Existing attribute or method | Contents or behavior | Validator use |
|---|---|---|
| `values` | NumPy array with shape `(sensors, hours, features)` | Access concentration observations without modifying the source array. |
| `sensor_ids` | List of string identifiers in sensor-axis order | Identify the selected sensor or reference site. |
| `latitudes`, `longitudes` | Coordinate arrays in the same sensor order | Retain locations and support an explicit sensor-to-reference mapping. |
| `timestamps` | Timezone-aware UTC `pandas.DatetimeIndex` | Identify observation times and construct the appropriate daily windows. |
| `feature_names` | Names in feature-axis order | Identify the actual measurement feature being compared. |
| `units` | Dictionary mapping feature names to unit strings | Verify units and measurement compatibility. |
| `source` | Dataset source string | Preserve source attribution in comparison records. |
| `shape` | Tuple containing sensor, timestamp, and feature counts | Check dimensions and available coverage. |
| `sensor_index(sensor_id)` | Finds a sensor position; raises `KeyError` when absent | Resolve selected sensor identifiers. |
| `feature_index(name)` | Finds a feature position; raises `KeyError` when absent | Resolve selected measurement features. |
| `series(sensor_id, feature)` | Returns a time-indexed `pandas.Series` | Obtain one sensor's selected feature for daily processing. |
| `metadata()` | Returns sensor IDs and coordinates in a DataFrame | Obtain identifiable sensor metadata. |
| `missing_fraction()` | Returns the dataset-wide NaN fraction | Provide a dataset-level diagnostic, not daily completeness. |

The validator must preserve the dataset's sensor, timestamp, and feature
relationships. It must not change source readings or silently combine
different sensors or parameters.

## 2. Additional required inputs

An `AirQualityDataset` object alone does not contain every field needed
for a valid daily reference comparison.

The validator must also receive:

- The selected dataset sensor ID and feature name.
- Reference daily records, or a compatible reference hourly dataset from
  which daily concentrations can be calculated.
- An explicit mapping between the selected sensor and reference monitor.
  Geographic proximity alone must not silently establish a match.
- Reference parameter, POC, method, units, averaging-period, pollutant-standard,
  and event-treatment information needed to distinguish the selected records.
- Timestamp provenance identifying verified, assumed, or unknown timing.
- The selected daily-window and completeness settings.
- The AQI breakpoint version.

These are requirements for the future validator. They are not asserted
to be existing attributes of `AirQualityDataset`.

### Reference identity

The inspected SF hourly files identify:

- State Code: `06`
- County Code: `075`
- Site Num: `0005`
- Parameter Code: `88101`
- POC: `3`

`AirQualityDataset.sensor_ids` from the supplied legacy EPA hourly loader
contains site identifiers assembled from state, county, and site codes.

The supplied loader does not retain POC as a separate dataset attribute
and averages records at the same site and timestamp. The validator must
not reconstruct a supposedly verified POC from that site identifier alone.
Required monitor-level distinctions must be supplied separately from
preserved source metadata.

### Feature and unit selection

The inspected EPA hourly feature is `pm2.5_epa_lc`.

PurpleAir exposes multiple PM2.5 features. The chosen feature must be
specified by its actual name from `feature_names`; it must not be selected
by guessing a column position.

Equivalent unit spellings may be normalized through documented mappings.
A matching mass-concentration unit does not by itself establish equivalent
instrument response, calibration, or measurement basis.

PMc and individual speciation components must not be passed to the
PM2.5 AQI conversion function as total PM2.5 mass.

## 3. Daily processing requirements

For direct EPA daily comparisons, use the monitor's local standard day.

For San Francisco, this means fixed Pacific Standard Time, UTC−08:00,
rather than daylight saving adjusted local clock time.

The validator must:

1. Obtain the selected series through the dataset interface.
2. Establish the relevant local standard daily boundaries from UTC timestamps.
3. Check duplicate observations, missing hours, invalid readings, units,
   and the selected reference identity.
4. Calculate daily concentrations using compatible observations.
5. Convert eligible daily PM2.5 means using the functions in `aqi.py`.
6. Match the corresponding daily reference record.
7. Return the comparison values, identifiers, settings, and status.

A rolling 24 hour trend ending during the afternoon must not be matched
as though it were a midnight to midnight daily EPA summary.

### Initial completeness policy

The documented initial hourly to daily policy requires 24 distinct,
valid hourly observations within the local standard day.

The caller must verify hourly spacing and daily membership before calling
`calculate_window_average(readings, 24)`. Having 24 rows alone does not
establish 24 distinct valid hours.

A day with insufficient valid hourly coverage must be retained as an
incomplete comparison record. Its ineligible calculated daily mean, AQI,
and comparison differences must be null.

A different completeness policy must be explicitly configured and documented.
It must not be introduced silently by dropping invalid readings and reducing
the averaging window.

Reference daily samples must be interpreted according to their own
`Sample Duration`, method, and completeness information. A supplied
24-hour integrated sample is not required to contain 24 separate hourly rows.

## 4. AQI conventions

The validator must use the conventions documented in
`aqi_conventions.md`:

- EPA PM2.5 breakpoints effective May 6, 2024.
- Concentration averaging before AQI conversion.
- Decimal-based averaging as implemented in `aqi.py`.
- Concentration truncation to one decimal place.
- Piecewise linear interpolation.
- Final integer AQI using half up rounding.

The validator compares PM2.5 sub indices with compatible PM2.5 references.

Overall county AQI must remain separately identified using its
`Defining Parameter` and `Defining Site`. It is not automatically the
reference AQI for an individual PM2.5 sensor.

## 5. Required daily output

The proposed output is a pandas DataFrame containing one row per
local-standard date, selected sensor/feature, reference monitor, and
comparison configuration.

The following field names define the required output of the future AQIValidator. These are interface requirements, they do not require renaming columns in Shengyong’s existing preprocessing code.

| Proposed output field | Required contents |
|---|---|
| `local_date` | Comparison date in `YYYY-MM-DD` format. |
| `day_timezone` | Explicit fixed local-standard timezone or UTC offset. |
| `window_start_utc`, `window_end_utc` | Daily boundaries, with the end boundary exclusive. |
| `dataset_source` | Source from the consumed dataset object. |
| `sensor_id`, `feature_name` | Selected dataset sensor and feature. |
| `sensor_latitude`, `sensor_longitude` | Selected sensor coordinates. |
| `reference_source` | Reference source identity. |
| `reference_site_id` | Reference state-county-site identifier. |
| `reference_parameter_code`, `reference_poc` | Preserved reference measurement identity. |
| `reference_method`, `reference_sample_duration` | Method and sample-duration information for the chosen reference. |
| `reference_pollutant_standard`, `reference_event_type` | Summary-selection information when applicable. |
| `concentration_units` | Common documented units used for the comparison. |
| `expected_hour_count`, `valid_hour_count` | Expected and valid distinct hours for the selected hourly series. |
| `minimum_valid_hours` | Configured hourly completeness threshold. |
| `calculated_daily_pm25`, `reference_daily_pm25` | Eligible calculated and reference daily concentrations. |
| `calculated_pm25_aqi`, `reference_pm25_aqi` | Eligible calculated and reference PM2.5 sub-indices. |
| `concentration_difference` | Calculated concentration minus reference concentration. |
| `aqi_difference` | Calculated PM2.5 AQI minus reference PM2.5 AQI. |
| `aqi_breakpoint_version` | Version used for the calculation. |
| `timestamp_status` | `verified`, `provisional`, or `unknown`, considering the inputs used. |
| `comparison_status` | Outcome such as `comparable`, `incomplete`, `invalid_data`, `missing_metadata`, `incompatible`, or `no_reference`. |
| `status_reason` | Specific explanation of the outcome or missing information. |

The output must preserve enough of the reference selection metadata to distinguish
multiple EPA summaries for the same site, parameter, and date.

Missing reference values must remain null. They must not become zero.
Differences must remain null when either required value is unavailable.

## 6. Provisional timestamps and errors

The supplied `from_purpleair` method constructs timestamps using an assumed
start at `2021-10-01 00:00:00 UTC`. It does not read verified timestamps
from the PurpleAir observation array.

Comparisons using that assumed timeline must remain labelled
`provisional`. Matching timestamps does not independently verify the
assumed timeline.

Missing metadata must not be replaced with guessed monitor identities,
units, dates, or parameters.

Invalid object types or configuration should raise a descriptive exception.
Individual unusable days should return identifiable status records rather
than silently disappearing or being presented as successful comparisons.

## 7. Acceptance requirements

The future validator must:

- Consume the existing dataset object without changing Shengyong's interface.
- Obtain the correct sensor-feature series and preserve its identity.
- Produce an identifiable record for each evaluated daily comparison.
- Distinguish complete, incomplete, invalid, unmatched, and provisional results.
- Return correct mean/AQI comparisons for independently checked examples.
- Keep calculated PM2.5 AQI separate from overall county AQI.
- Preserve the source data without modifying its values or metadata.

## Related implementation and documentation

- [Existing dataset objects]
- [Concentration and AQI functions]
- [Calculation conventions aqi_conventions.md]
