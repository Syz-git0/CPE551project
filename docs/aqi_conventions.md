# Concentration Averaging and PM2.5 AQI Conversion

Christina Bennett · Group 21 · Created: 2026-11-13 

## Explanation and Purpose 

The module `code/airquality/aqi.py` provides **two** reusable functions relevant to our program:

- `calculate_window_average(readings, window)`
- `convert_pm25_to_aqi(daily_average)`

These functions support the forecasting and validation pipeline by calculating concentrationwindow averages and 
converting daily PM2.5 concentrations into EPA AQI sub-indices.

Other modules handle dataset loading, timestamp alignment, sensor matching, and model training. 
Calculating an average or converting a concentration does not itself predict future pollution or demonstrate improved prediction accuracy.

# Concentration Averaging and PM2.5 AQI Conversion

## Purpose

The module `code/airquality/aqi.py` provides two reusable functions:

- `calculate_window_average(readings, window)`
- `convert_pm25_to_aqi(daily_average)`

These functions support the forecasting and validation pipeline by calculating concentration-window averages and converting daily PM2.5 concentrations into EPA AQI sub-indices.

Other modules handle dataset loading, timestamp alignment, sensor matching, and model training. Calculating an average or converting a concentration does not itself predict future pollution or demonstrate improved prediction accuracy.

## 1. calculate_window_average(readings, window)

### Purpose

Calculate the arithmetic mean of the latest requested number of concentration samples.

```math
\boxed{\overline{C}_{t,w} = \frac{1}{w}\sum_{j=0}^{w-1} C_{t-j}}
```

- $\overline{C}_{t,w}$: Average concentration for the selected window.
- $w$: Number of samples in the window.
- $C_{t-j}$: Concentration observation at position $t-j$.

### Inputs

| Argument | Required input |
|---|---|
| `readings` | A finite, ordered iterable of numeric concentrations, arranged oldest to newest. |
| `window` | A positive integer specifying the number of samples to average. |

Readings must represent one compatible measurement stream with consistent units. Different sensors or parameters must not be mixed into one sequence without an explicitly defined aggregation method.

For regularly spaced hourly observations:

- `window=6` represents six hours.
- `window=24` represents 24 hours.

The function counts samples. It cannot determine whether six supplied samples actually span six consecutive hours.

### Output

A Python `float` containing the mean of the selected samples. The result is not intentionally rounded or truncated by this function.

When more readings are supplied than requested, only the latest `window` samples are selected.

### Averaging precision

The implementation validates the selected readings, converts their numeric
representations to `Decimal`, sums them, and divides once using a decimal
precision of 50 before returning a float.

This avoids precision loss from dividing individual samples before summation.
EPA concentration truncation is applied separately during AQI conversion.

Regression tests confirm that six and 24 identical readings of 15.9 µg/m³
produce an average of 15.9 and AQI 64. A genuinely lower concentration of
15.8999 still truncates correctly and produces AQI 63.

### Examples

```python
calculate_window_average([10, 20, 30], 3)
# Returns: 20.0

calculate_window_average([100, 10, 20, 30], 3)
# Returns: 20.0 because only the latest three samples are selected.

calculate_window_average(range(1, 25), 24)
# Returns: 12.5
```

The final example uses simplified numerical concentrations to demonstrate the arithmetic. It is not a dataset of observed San Francisco measurements.

### Validation and incomplete windows

The initial implementation requires all requested samples.

- A noninteger or boolean `window` raises `TypeError`.
- A zero or negative `window` raises `ValueError`.
- Empty input or fewer samples than requested raises `ValueError`.
- Strings, mappings, and sets are rejected as the readings container.
- Nonnumeric or boolean values in the selected window raise `TypeError`.
- Negative or nonfinite values in the selected window raise `ValueError`.

The function does not silently remove invalid selected readings, fill missing observations, or shorten the requested window.

Rejecting negative concentrations is this initial module's input policy. It is not a claim that every original EPA measurement is nonnegative.

Before calling this function, the surrounding program must check timestamps, gaps, duplicates, measurement qualifiers, and compatibility of the selected observations.

### Rolling windows versus daily comparisons

Calling the function on the latest observations as each new hour becomes available produces a rolling concentration average.

A rolling 24-hour average ending during the afternoon is not the same reporting period as an EPA midnight-to-midnight local-standard day.

For daily EPA comparisons, the caller must select observations belonging to the appropriate local-standard day before averaging them.

The initial helper does not implement an 18-of-24-hour regulatory completeness procedure.

## 2. convert_pm25_to_aqi(daily_average)

### Purpose

Convert a valid daily PM2.5 concentration in **µg/m³** into an integer **PM2.5 AQI sub-index**.

The calculation uses EPA's piecewise linear interpolation method and the PM2.5 breakpoints effective **May 6, 2024**.

### Input

`daily_average` is a finite, nonnegative numeric daily PM2.5 concentration.

The caller must establish that this value represents the intended daily period and satisfies the project's completeness and quality requirements. A single supplied number does not contain enough information for this function to verify those requirements.

### EPA interpolation equation

$$
\boxed{
I_P =
\frac{I_{HI}-I_{LO}}{BP_{HI}-BP_{LO}}
(C_P-BP_{LO})+I_{LO}
}
$$

| Symbol | Meaning |
|---|---|
| $I_P$ | Calculated AQI sub-index for pollutant P, before final rounding. |
| $C_P$ | Daily PM2.5 concentration after truncation to one decimal place. |
| $BP_{LO}$ | Lower concentration breakpoint of the selected interval. |
| $BP_{HI}$ | Upper concentration breakpoint of the selected interval. |
| $I_{LO}$ | AQI value corresponding to the lower concentration breakpoint. |
| $I_{HI}$ | AQI value corresponding to the upper concentration breakpoint. |

### Breakpoint version

| Category | PM2.5 concentration interval (µg/m³) | AQI interval |
|---|---|---|
| Good | 0.0–9.0 | 0–50 |
| Moderate | 9.1–35.4 | 51–100 |
| Unhealthy for Sensitive Groups | 35.5–55.4 | 101–150 |
| Unhealthy | 55.5–125.4 | 151–200 |
| Very Unhealthy | 125.5–225.4 | 201–300 |
| Hazardous | 225.5–325.4 | 301–500 |

For concentrations above 325.4 µg/m³, the implementation continues the final hazardous interval's slope rather than capping the result at 500.

### Calculation sequence

1. Validate the supplied concentration.
2. Truncate the concentration to one decimal place.
3. Select the applicable breakpoint interval.
4. Apply the interpolation equation.
5. Round the interpolated index to the nearest integer using half-up rounding.

Concentration truncation is different from rounding. For example, `35.49` becomes `35.4`, not `35.5`.

The implementation uses decimal arithmetic for interpolation and explicit half-up rounding rather than Python's default ties-to-even `round()` behavior.

### Output and examples

The return value is a Python `int`.

```python
convert_pm25_to_aqi(9.0)
# Returns: 50

convert_pm25_to_aqi(12.5)
# Returns: 57

convert_pm25_to_aqi(35.49)
# Returns: 100
```

For the 12.5 µg/m³ example, the selected concentration interval is 9.1–35.4 and the corresponding AQI interval is 51–100:

$$
I_P =
\frac{100-51}{35.4-9.1}(12.5-9.1)+51
\approx 57.3346
$$

The rounded result is **57**.

### Invalid inputs

- Nonnumeric inputs and booleans raise `TypeError`.
- Negative, nonfinite, or numerically unrepresentable inputs raise `ValueError`.

The function does not calculate a NowCast, convert an isolated hourly reading into an official daily AQI, or assess a person's individual health outcome.

## 3. How the functions work together

For a daily PM2.5 comparison:

1. Load the relevant observations.
2. Select the compatible monitor, parameter, units, and daily period.
3. Check timestamps, duplicate records, qualifiers, and completeness.
4. Use `calculate_window_average` to calculate the concentration mean.
5. Pass that daily concentration mean to `convert_pm25_to_aqi`.
6. Compare the result with the appropriate pollutant-specific daily reference.

Concentrations are averaged before AQI conversion. Hourly AQI values are not averaged to produce the daily PM2.5 AQI.

For forecasting, trailing window averages can summarize past observations available at forecast time. Future observations must not be included in features used to predict an earlier target.

## 4. Reference and interpretation limits

### PM2.5 sub-index versus overall county AQI

This module calculates a PM2.5 AQI sub-index.

Overall county AQI can be determined by another pollutant or another monitoring site. County comparisons must account for the reported `Defining Parameter` and `Defining Site`.

### Historical observations and breakpoint versions

The project uses observations from 2021–2023 and applies EPA's PM2.5 AQI
breakpoints effective May 6, 2024.

EPA states that AirData AQI summaries use current breakpoints regardless of
the observation year. Therefore, historical observation dates do not require
automatically selecting the older breakpoint table.

The project explicitly records its 2024 breakpoint version. Comparisons must
also match the pollutant, monitor, daily period, units, completeness, and
applicable summary settings.

EPA reference:
(https://www.epa.gov/outdoor-air-quality-data/do-all-aqi-plots-use-most-current-aqi-breakpoints-regardless-which-year)

### Supporting particulate measurements

The averaging helper can summarize compatible concentration samples. PMc and chemical-speciation measurements must retain their own parameter identities, units, and sampling intervals.

`convert_pm25_to_aqi` is specifically for daily PM2.5 mass concentration. It must not be used to convert PMc mass or individual chemical-speciation components into a PM2.5 AQI.

## 5. Sources

Primary EPA calculation guidance, including interpolation, truncation, and index rounding:

https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P101AP0Q.txt

EPA's previous and 2024-updated PM2.5 breakpoints:

https://www.epa.gov/system/files/documents/2024-02/pm-naaqs-air-quality-index-fact-sheet.pdf

Additional explanatory reference:

https://aqihub.info/methods

The additional explanatory website is not the authority for the implementation. The calculation conventions and breakpoint values are based on EPA guidance.

The module code/airquality/aqi.py contains a file header describing its purpose, units, and AQI breakpoint version.
The calculate_window_average(readings, window) docstring defines its inputs, complete-window requirement, output, and errors. Its calculation comment explains why decimal arithmetic preserves repeated concentrations before AQI truncation.
The convert_pm25_to_aqi(daily_average) docstring defines the daily concentration input, PM2.5 AQI sub-index output, breakpoint version, and input errors. Comments in that function explain concentration truncation and final half-up rounding. The standalone if __name__ == "__main__": block demonstrates calling both functions. The behavior is tested in tests/test_aqi_precision.py.
