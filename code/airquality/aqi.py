""" Concentration window averages and daily PM2.5 AQI conversion. 

aqi.py Author: Christina Bennett Group 21, CPE551
Units/Measurement: micrograms per cubic meter (ug/m^3).
AQI version: EPA PM2.5 breakpoints are effective as of May 6, 2024. 
Sources: https://www.epa.gov/system/files/documents/2024-02/pm-naaqs-air-quality-index-fact-sheet.pdf
Calculation: https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P101AP0Q.txt

These functions will support the forecast and validation pipeline by calculating
concentration window averages and by converting daily PM2.5 concentrations into
EPA AQI sub indices. Other modules will handle data loading, timestamp alignment,
and predictive modeling training.
"""

from collections import deque
from collections.abc import Mapping, Set
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP, localcontext
from math import fsum, isfinite
from numbers import Integral, Real


AQI_BREAKPOINT_VERSION = "EPA PM2.5 AQI, effective 2024-05-06"

# The concentration endpoints are strings used to preserve the published decimal values.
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
    """Returns a finite nonnegative numeric value as a python float.

    Raise TypeError for nonnumeric inputs or booleans, and raise ValueError for
    negative, nonfinite, or unrepresentable values. This is a strict project
    input policy, not a statement that all EPA source records are nonnegative.
    """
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
    """Returns the arithmetic mean of the latest `window` concentration samples.

    Args:
        readings: Finite ordered iterable, oldest to newest, of concentrations
            in consistent units from one measurement stream.
        window: Positive integer number of samples. Six samples mean six hours
            only after the caller establishes one observation per hour.

    Returns:
        float: Mean of the selected samples, without AQI truncation or rounding.

    Raises:
        TypeError: Invalid window type, unordered/noniterable readings, or a
            nonnumeric value in the selected window.
        ValueError: Nonpositive window, insufficient samples, or selected
            negative/nonfinite values.

    The caller must select the correct times, check gaps and duplicates, and must
    keep different sensors/parameters separate. This initial helper requires
    a complete window; it does not implement a regulatory 18 of 24 hour rule.
    """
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
    # This prevents repeated 15.9 readings from falling below 15.9 before AQI truncation. 
    #Fix concentration averaging precision before AQI truncation
    with localcontext() as context:
        context.prec = 50
        total = sum(
            (Decimal(str(value)) for value in values),
            Decimal("0")
        )
        return float(total / Decimal(int(window)))


def convert_pm25_to_aqi(daily_average):
    """Convert a daily PM2.5 concentration (ug/m^3) to its integer AQI sub index. 
    Uses the EPA breakpoints effective May 6, 2024. Concentration is truncated
    to one decimal place, interpolated, then rounded half up to an integer.
    Above AQI 500, the final hazardous interval's slope is continued.

    The caller supplies an already validated daily average for the appropriate
    local-standard day. This function cannot verify coverage from one number.
    A rolling 6-hour/24-hour trend is not automatically a calendar-day average.
    This is not overall county AQI, a NowCast, or an individual-hour AQI.

    Raises:
        TypeError: daily_average is nonnumeric or boolean.
        ValueError: daily_average is negative, nonfinite, or unrepresentable.
        EPA piecewise linear interpolation:

        IP = ((IHI - ILO) / (BPHI - BPLO)) * (CP - BPLO) + ILO

    IP: Calculated AQI sub-index for the pollutant.
    CP: Daily PM2.5 concentration truncated to one decimal place.
    BPLO: Lower concentration breakpoint of the selected interval.
    BPHI: Upper concentration breakpoint of the selected interval.
    ILO: AQI value corresponding to BPLO.
    IHI: AQI value corresponding to BPHI.

    The calculated index is then rounded to the nearest integer.

    Additional explanatory reference: https://aqihub.info/methods

  """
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
     
