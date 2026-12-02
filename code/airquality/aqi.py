"""Average concentrations and calculate daily AQI.

Author: Christina Bennett, Group 21. Units: ug/m3.
EPA PM2.5 breakpoints: May 6, 2024.
Sources:
https://www.epa.gov/system/files/documents/2024-02/pm-naaqs-air-quality-index-fact-sheet.pdf
https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P101AP0Q.txt"""

from collections import deque
from collections.abc import Mapping, Set
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP, localcontext
from math import isfinite
from numbers import Integral, Real


AQI_BREAKPOINT_VERSION = "EPA PM2.5 AQI, effective 2024-05-06"

# Strings preserve exact decimal endpoints.
# Each of the tuples contains: concentration low/high, AQI low/high.
PM25_BREAKPOINTS = (
    ("0.0", "9.0", 0, 50),
    ("9.1", "35.4", 51, 100),
    ("35.5", "55.4", 101, 150),
    ("55.5", "125.4", 151, 200),
    ("125.5", "225.4", 201, 300),
    ("225.5", "325.4", 301, 500),
)


def _validated_concentration(value, name):
    """Return a finite, nonnegative float; reject invalid inputs."""
    if isinstance(value, bool) or not isinstance(value, (Real, Decimal)):
        raise TypeError(f"{name} must be numeric, not a string or boolean.")
    try:
        number = float(value)
    except (OverflowError, ValueError) as error:
        raise ValueError(f"{name} must be a finite representable number.") from error
    if not isfinite(number) or value < 0:
        raise ValueError(f"{name} must be finite and nonnegative.")
    return number


def calculate_window_average(readings, window):
    """Average the latest window without rounding. Hourly coverage is caller-checked."""
    if isinstance(window, bool) or not isinstance(window, Integral):
        raise TypeError("window must be an integer number of samples.")
    if window <= 0:
        raise ValueError("window must be greater than zero.")
    if isinstance(readings, (str, bytes, Mapping, Set)):
        raise TypeError("readings must be an ordered iterable of numbers.")
    try:
        # Retain only the trailing window without changing the input data.
        selected = deque(readings, maxlen=int(window))
    except TypeError as error:
        raise TypeError("readings must be an ordered iterable of numbers.") from error
    if len(selected) < window:
        raise ValueError(f"Need {window} samples; received {len(selected)}.")

    values = [
        _validated_concentration(value, f"readings[{index}]")
        for index, value in enumerate(selected)
    ]
    # Average decimal representations to avoid rounding each sample's division.
    # Keep repeated 15.9 values exact before truncation.
    #Fix concentration averaging precision before AQI truncation
    with localcontext() as context:
        context.prec = 50
        total = sum(
            (Decimal(str(value)) for value in values),
            Decimal("0")
        )
        return float(total / Decimal(int(window)))


def convert_pm25_to_aqi(daily_average):
    """Convert a complete daily mean using 2024 breakpoints and half-up rounding."""
    value = _validated_concentration(daily_average, "daily_average")
    concentration = (
        daily_average if isinstance(daily_average, Decimal)
        else Decimal(str(value))
    )
    with localcontext() as context:
        context.prec = max(28, concentration.adjusted() + 10)
        # EPA truncates concentration before selecting the breakpoint interval.
        concentration = concentration.quantize(Decimal("0.1"), rounding=ROUND_DOWN)
        interval = PM25_BREAKPOINTS[-1]
        for candidate in PM25_BREAKPOINTS:
            if concentration <= Decimal(candidate[1]):
                interval = candidate
                break

        low, high, index_low, index_high = interval
        low, high = Decimal(low), Decimal(high)
        # Piecewise linear interpolation; the last interval also extrapolates.
        index = (
            Decimal(index_high - index_low) / (high - low)
            * (concentration - low) + Decimal(index_low)
        )
        # Explicit half-up rounding avoids Python round()'s ties-to-even rule.
        return int(index.to_integral_value(rounding=ROUND_HALF_UP))
     
