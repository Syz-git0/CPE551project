# Sensor Coordinates, Historical Coverage, and Map Feasibility

Christina Bennett · Group 21

## Scope

This review examines geographic and historical eligibility using the supplied
PurpleAir documentation and Christina's EPA source inventory. It is a review
of documented metadata, not a new execution of the loaders or forecasting models.

## 1. Available coordinates and identifiers

| Source | Available geographic metadata | Finding |
|---|---|---|
| PurpleAirSF-1H | 112 sensor IDs in `IDs.json`, with corresponding coordinates in `sensor_loc.csv` | Shengyong documents matching counts, content, and order, with no duplicate IDs. Latitude ranges from 37.7078 to 37.8017; longitude ranges from -122.5061 to -122.3848. |
| EPA San Francisco hourly subsets | State, county, site, parameter, POC, latitude, longitude, and datum | The inspected subsets identify site `06-075-0005`, parameter `88101`, POC `3`, at latitude 37.765946 and longitude -122.399044, with WGS84 datum. |
| EPA daily measurement files | Site identifiers and coordinates for individual measurement records | Filter to California `06` and San Francisco County `075`. Preserve parameter, instrument, sampling-duration, and standard distinctions. |
| EPA county AQI file | State and county identifiers and `Defining Site`; no coordinate columns | County AQI records cannot supply independent map coordinates. Link the defining site to verified station metadata before mapping it. |

A coordinate bounding range describes the sensor distribution. It does not
independently prove that every point falls inside an administrative boundary.

## 2. Geographic eligibility

The primary study area is San Francisco County.

The EPA hourly subsets already select state `06` and county `075`. They provide
one reference monitoring location, not multiple independent stations.

The 112 PurpleAir sensors are documented as San Francisco sensors and are
candidate study observations. Individual eligibility also requires valid
coordinates, correct ID-to-array mapping, and usable readings for the selected
feature and evaluation period.

Sensors outside the primary study area may be considered as neighbors only
under an explicitly documented geographic or distance rule. Nearby location
alone does not establish temporal or measurement compatibility.

PMc and speciation observations remain supporting measurements with their
own identities. They must not replace the total PM2.5 prediction target.

## 3. Historical coverage

| Dataset | Documented coverage |
|---|---|
| EPA San Francisco hourly 2021 | 8,484 rows; local timestamps from 2021-01-01 00:00 through 2021-12-31 23:00 |
| EPA San Francisco hourly 2022 | 8,626 rows; local timestamps from 2022-01-01 00:00 through 2022-12-31 23:00 |
| EPA San Francisco hourly 2023 | 7,842 rows; local timestamps from 2023-01-01 00:00 through 2023-12-31 23:00 |
| EPA original daily files | Nationwide source coverage in 2022; eligible San Francisco dates depend on county filtering, measurement selection, and quality checks |
| PurpleAirSF-1H | 13,633 hourly array positions per sensor; assumed UTC timeline from 2021-10-01 00:00 through 2023-04-22 00:00 |

EPA hourly alignment uses `Date GMT` and `Time GMT`. Daily EPA summaries retain
their local-standard-day meaning.

First and last timestamps do not establish complete hourly coverage. The EPA
row counts and missing observations must be considered when constructing
comparison windows.

The PurpleAir files contain no original timestamps. Their assumed start,
continuity, and hour-label meaning remain unconfirmed. Correlation diagnostics
support an investigative alignment but do not verify the dates.

The assumed PurpleAir timeline overlaps portions of EPA's 2021–2023 coverage.
The exact usable overlap must be calculated after selecting the sensor,
PM2.5 feature, reference stream, and quality/completeness rules.

The historical figure of 13,229 overlapping timestamps must retain its
provisional status and source context. It is not a daily comparison count or
a count of valid pairs for every sensor.

## 4. Interactive map feasibility

An interactive sensor-location map can be built from the supplied metadata:

- PurpleAir provides sensor identifiers and latitude/longitude pairs.
- EPA hourly subsets provide an identifiable reference site and coordinates.
- Different marker styles can distinguish the two sources.
- Popups can identify sensors, measurement types, and coverage limitations.
- Repeated observations from one station should not create duplicate station
  markers. Distinct instruments can be described within the station popup.

The existing `AirQualityDataset.metadata()` interface is documented as returning
sensor IDs and coordinates, providing an appropriate source for PurpleAir map
markers.

A static location map does not require verified observation timestamps.
Time-dependent playback, dated readings, and overlap displays must clearly
identify the provisional PurpleAir timeline.

Map feasibility is established from the available metadata. This review does
not claim that a new interactive map has been implemented or tested.

## BAAQMD supporting context

BAAQMD monitoring information can support verification of station identity,
location, operator, and monitoring history for relevant Bay Area stations.
Where BAAQMD and EPA describe the same station, treat them as descriptions
of one monitoring location rather than independent reference observations.

This review does not establish coverage for a separately supplied BAAQMD
dataset. Any additional BAAQMD observations require their own geographic,
timestamp, parameter, unit, and quality checks before inclusion.

## 5. Documentation consistency

The supplied `purpleair_data.md` and `data_format.md` describe an earlier
five-daily-ZIP setup under `data/EPA2022/` and a locally archived EPA hourly file.

The current package prepared by Christina contains five original daily ZIPs
and three San Francisco hourly subset ZIPs under `data/epa/`. The original
nationwide hourly sources remain documented in the source inventory.

Use the current packaged subsets for integration. Do not interpret older
archive paths or overlap descriptions as proof of the current loader's behavior.

## Source material

- `docs/purpleair_data.md`
- `docs/data_format.md`
- `epa_inventory/epa_source_inventory.md`
- `data/epa/data_manifest.md`
