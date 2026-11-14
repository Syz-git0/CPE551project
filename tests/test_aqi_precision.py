"""Regression tests for concentration averaging before AQI conversion.

Author: Christina Bennett, Group 21
"""
 
import sys
from pathlib import Path

import pytest

# Import the project modules from the repository's code directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))

from airquality.aqi import (
    calculate_window_average,
    convert_pm25_to_aqi,
)


@pytest.mark.parametrize("window", [6, 24])
def test_identical_readings_preserve_mean_and_aqi(window):
    """Repeated 15.9 readings must retain their mean and produce AQI 64."""
    average = calculate_window_average([15.9] * window, window)

    # Exact equality detects the slightly-low mean Shengyong reported.
    assert average == 15.9
    assert convert_pm25_to_aqi(average) == 64
    assert convert_pm25_to_aqi(average) == convert_pm25_to_aqi(15.9)


def test_lower_concentration_still_truncates_correctly():
    """The averaging fix must not round genuinely lower concentrations up."""
    assert convert_pm25_to_aqi(15.8999) == 63
