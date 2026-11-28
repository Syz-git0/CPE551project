# AQI and Daily Reference Validation

Christina Bennett · Group 21

## Purpose and implementation

The AQI validation pipeline compares historical daily PM2.5 concentrations
from a selected PurpleAir sensor with compatible EPA daily reference records.

Supporting files:

- `code/airquality/aqi.py`: concentration averaging and PM2.5 AQI conversion.
- `code/airquality/aqi_validator.py`: AQIValidator composition and comparison methods.
- `code/airquality/preprocessing.py`: hourly alignment and daily aggregation.
- `code/aqi_validation_demo.py`: actual-data execution, diagnostics, and exports.
- `main.ipynb`: imports the supporting module and displays actual results.
- `tests/test_aqi_precision.py`: precision regression and input-validation tests.
- `tests/test_aqi_validation.py`: additional boundaries, invalid inputs, and diagnostics.

AQIValidator contains an actual AirQualityDataset instance and stores the
daily reference values and comparison settings. This demonstrates composition.

## Selected measurements and matching

The verified run uses PurpleAir sensor `147831`, feature `pm2.5_atm`, and
EPA reference station `06-075-0005`, POC `3`, parameter `88101`.

The two identifiers represent separate monitoring locations. Geographic
proximity does not establish colocation or equivalent measurement response.

Daily reference selection preserves:

- Reference station and instrument identity.
- PM2.5 parameter identity.
- Local-standard calendar date.
- Concentration units.
- Sample duration.
- Pollutant-standard label.
- Event-treatment selection.

The selected daily reference uses `24-HR BLK AVG`,
`PM25 24-hour 2012`, and missing Event Type metadata.

The pollutant-standard label is reference-selection metadata. Its `2012`
label does not establish the breakpoint version used for reported AQI.

PurpleAir uses `ug/m3`; EPA retains
`Micrograms/cubic meter (LC)`. Original labels are retained in the outputs.
Expressing both as micrograms per cubic meter does not correct sensor bias
or establish equivalent measurement methods.

## Daily completeness and quality

Computed daily averages use fixed UTC−08 local-standard days.

A computed mean requires 24 valid hourly concentrations. Invalid or missing
hours are not filled, and the required window is not shortened.

Hourly preprocessing excludes nonfinite and negative concentrations.
Qualified EPA hourly readings are retained as raw records but excluded from
eligible hourly concentrations.

EPA daily reference records are source-provided daily summaries. This program
does not independently certify their regulatory completeness.

Unavailable comparisons remain in the full output with a status and reason.
They are excluded from the eligible-comparison output.

## AQI breakpoint and calculation conventions

The program uses EPA PM2.5 breakpoints effective May 6, 2024.

Conversion:

1. Validate the daily concentration.
2. Truncate concentration to one decimal place.
3. Apply the appropriate piecewise linear breakpoint equation.
4. Round the resulting AQI to the nearest integer using half-up rounding.

The implementation continues the final interval's slope above AQI 500.

Both the PurpleAir daily mean and EPA daily reference mean are converted
using this same function and breakpoint convention.

Source-reported EPA AQI remains a separate field. Its calculation basis is
not assumed solely from the observation year or pollutant-standard label.

## Meaningful map() integration

The program applies `map(convert_pm25_to_aqi, ...)` to eligible PurpleAir
daily means and eligible EPA daily reference means.

Dates remain aligned, and unavailable days retain missing AQI values.
The mapped results are consumed in displayed comparisons, AQI differences,
and exported records.

## Rolling trends versus daily AQI

A trailing six-hour or 24-hour concentration average summarizes a rolling
window ending at a selected observation.

A rolling 24-hour window ending during the afternoon is not the same period
as a midnight-to-midnight local-standard day.

The averaging helper counts samples. The surrounding program must establish
the correct timestamps, spacing, monitor identity, and completeness.

Hourly concentrations, rolling trends, and individual hourly forecasts must
not be presented as official daily AQI. This pipeline does not calculate
the EPA NowCast.

## PM2.5 sub-index versus county AQI

The conversion produces a PM2.5 AQI sub-index.

Overall county AQI may be determined by another pollutant or monitoring site.
County AQI is therefore labeled `context_only`, with its defining parameter
and site preserved.

County AQI is not substituted for the PM2.5 reference sub-index and is not
used in the program's PM2.5 AQI difference calculation.

PMc mass and individual speciation components are not interchangeable with
total PM2.5 mass and must not be passed to the PM2.5 AQI conversion as though
they were the prediction target.

## Generated records

Running `python code/aqi_validation_demo.py` generates:

- `outputs/aqi_validation/all_daily_comparisons.csv`
- `outputs/aqi_validation/valid_daily_comparisons.csv`
- `outputs/aqi_validation/county_aqi_context.csv`

The records identify the selected sensor/reference stream, daily period,
units, AQI convention, eligibility, and provisional timestamp status.

The verified run produced:

| Result | Count |
|---|---:|
| Prepared daily comparison dates | 569 |
| Eligible provisional comparisons | 350 |
| Unavailable comparison days | 219 |
| County AQI context dates | 364 |

These are observed execution results, not hard-coded acceptance criteria.
Counts may change when source data or documented settings change.

## Tests and user-facing diagnostics

The two AQI test files passed 71 tests in the recorded execution.

Coverage includes category boundaries, truncation, averaging precision,
known means, invalid windows, incomplete windows, nonnumeric inputs,
and negative/nonfinite concentrations.

At the command-line boundary, TypeError and ValueError produce a readable
diagnostic and exit status 2. Successful execution returns status 0.

## Limitations

PurpleAir source timestamps remain unconfirmed. Its assumed timeline and
all dependent comparisons remain provisional.

The selected PurpleAir feature is uncorrected. Concentration and AQI
differences may reflect location, sensor response, environmental effects,
or measurement-method differences.

These are historical comparisons. They do not independently demonstrate
forecasting improvement, warning lead time, regulatory equivalence, or
individual health outcomes.

Program-derived PurpleAir AQI values are not official EPA county AQI.

## Calculation references

EPA breakpoint update:

https://www.epa.gov/system/files/documents/2024-02/pm-naaqs-air-quality-index-fact-sheet.pdf

EPA calculation guidance:

https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P101AP0Q.txt
