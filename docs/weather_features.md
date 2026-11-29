# Supported Environmental Features

Christina Bennett · Group 21

## Source and timing

The feature producer reads environmental measurements from the selected
PurpleAir sensor's AirQualityDataset instance.

Each value is matched to the exact UTC forecast origin. Future environmental
observations are not used. Missing hours are not interpolated or replaced
with older readings.

Humidity and temperature describe conditions inside the sensor housing.
They are not independently measured ambient weather-station observations.

## Supported fields

| Feature | Preserved source unit | Basic validity rule |
|---|---|---|
| humidity | percent | Finite and between 0 and 100 inclusive |
| temperature | degF | Finite and at least −459.67 °F |
| pressure | millibar | Finite and greater than zero |

These match the existing preprocessing's basic checks. They do not establish
that every remaining value is plausible for San Francisco or free of sensor
outliers. No full-dataset statistical fitting or outlier thresholds are used.

## Missingness and coverage

Each field has a numeric availability indicator:

- humidity_available
- temperature_available
- pressure_available

A missing, invalid, absent, or unsupported-unit measurement remains NaN.
Its availability flag is 0. Available measurements have flag 1.

weather_available_count reports how many of the three fields are available.
weather_complete is 1 only when all three are available.

These indicators do not automatically discard otherwise usable PM2.5
feature rows. Model-specific missing-feature handling remains explicit.

feature_metadata.json records each field's support status, source units,
requested origins, available origins, missing/invalid origins, and coverage.

## Unsupported fields

Wind speed, wind direction, and precipitation are not supplied as usable
fields in the documented PurpleAirSF-1H dataset.

No values are manufactured for them. They are listed as unsupported in the
feature metadata and are not added as invented numeric predictors.

Measurements using an unexpected unit are marked unsupported_units and
remain unavailable; no undocumented conversion is applied.

## Outputs and limitations

Environmental values and availability indicators are included in
outputs/features/features.csv.

Coverage and unsupported-field information are stored in
outputs/features/feature_metadata.json.

Target labels remain separate. PurpleAir timestamps and dependent feature
alignment remain provisional.
