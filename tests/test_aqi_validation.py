"""AQI boundary, invalid-input, and program-boundary tests.

Author: Christina Bennett
Group: 21, CPE551

Numeric inputs are controlled test cases, not observed project data.
Expected AQI endpoints follow the documented EPA 2024 breakpoint table.
"""

import sys
from pathlib import Path

import pytest

# Import the project modules and its command-line entry point.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))

import aqi_validation_demo as demo
from airquality.aqi import (
    calculate_window_average,
    convert_pm25_to_aqi,
)


@pytest.mark.parametrize("concentration, expected", [
    (0.0, 0),
    (9.0, 50),
    (9.1, 51),
    (35.4, 100),
    (35.5, 101),
    (55.4, 150),
    (55.5, 151),
    (125.4, 200),
    (125.5, 201),
    (225.4, 300),
    (225.5, 301),
    (325.4, 500),
])
def test_published_aqi_boundaries(concentration, expected):
    """Check every category's lower and upper breakpoint endpoints."""
    assert convert_pm25_to_aqi(concentration) == expected


@pytest.mark.parametrize("concentration, expected", [
    (9.09, 50),
    (35.49, 100),
    (55.49, 150),
    (125.49, 200),
    (225.49, 300),
    (325.49, 500),
])
def test_concentration_is_truncated_before_conversion(concentration, expected):
    """Extra decimal places must not round into the next category."""
    assert convert_pm25_to_aqi(concentration) == expected


@pytest.mark.parametrize("readings, window, expected", [
    ([10, 20, 30], 3, 20.0),
    (list(range(1, 25)), 24, 12.5),
    ([100, 10, 20, 30], 3, 20.0),
])
def test_known_and_trailing_window_means(readings, window, expected):
    """Verify arithmetic and selection of only the latest requested samples."""
    assert calculate_window_average(readings, window) == expected


@pytest.mark.parametrize("window, expected_error", [
    (0, ValueError),
    (-1, ValueError),
    (24.0, TypeError),
    (True, TypeError),
    (False, TypeError),
    (None, TypeError),
])
def test_invalid_window_sizes(window, expected_error):
    """Windows must be positive integers and must exclude booleans."""
    with pytest.raises(expected_error):
        calculate_window_average([10, 20], window)


@pytest.mark.parametrize("readings, window", [
    ([], 1),
    ([10, 20], 3),
])
def test_empty_or_incomplete_windows(readings, window):
    """Missing samples must not silently produce a shorter-window mean."""
    with pytest.raises(ValueError):
        calculate_window_average(readings, window)


@pytest.mark.parametrize("readings", [
    "10",
    b"10",
    {"value": 10},
    {10, 20},
    None,
    17,
])
def test_invalid_readings_containers(readings):
    """Reject unordered containers, text, and noniterable inputs."""
    with pytest.raises(TypeError):
        calculate_window_average(readings, 1)


@pytest.mark.parametrize("value", ["bad", None, True, False])
def test_nonnumeric_and_boolean_concentrations(value):
    """Both functions must reject nonnumeric or boolean concentrations."""
    with pytest.raises(TypeError):
        calculate_window_average([value], 1)

    with pytest.raises(TypeError):
        convert_pm25_to_aqi(value)


@pytest.mark.parametrize("value", [
    -1,
    float("nan"),
    float("inf"),
    float("-inf"),
])
def test_invalid_numeric_concentrations(value):
    """Both functions enforce finite, nonnegative concentration inputs."""
    with pytest.raises(ValueError):
        calculate_window_average([value], 1)

    with pytest.raises(ValueError):
        convert_pm25_to_aqi(value)


@pytest.mark.parametrize("operation, arguments, error_name", [
    (convert_pm25_to_aqi, ("bad",), "TypeError"),
    (convert_pm25_to_aqi, (-1,), "ValueError"),
    (convert_pm25_to_aqi, (float("inf"),), "ValueError"),
    (calculate_window_average, ([10], 0), "ValueError"),
    (calculate_window_average, ([], 24), "ValueError"),
    (calculate_window_average, ([True], 1), "TypeError"),
])
def test_program_boundary_reports_input_errors(
    monkeypatch, capsys, operation, arguments, error_name
):
    """Real helper errors become readable diagnostics and a failure status."""
    def invalid_input_run():
        """Trigger a real input-validation error without loading datasets."""
        operation(*arguments)

    # Substitute only the main action during this test. Production execution
    # still calls the real main() and loads the actual project datasets.
    monkeypatch.setattr(demo, "main", invalid_input_run)

    exit_status = demo.run_cli()
    captured = capsys.readouterr()
    diagnostic = captured.err.strip()

    assert exit_status == 2
    assert f"AQI validation error ({error_name}):" in diagnostic
    assert "Traceback" not in diagnostic
    assert diagnostic.split("):", 1)[1].strip()

    # Visible with pytest -s, demonstrating the user-facing diagnostic.
    print(f"Verified diagnostic: {diagnostic}")


def test_program_boundary_returns_success(monkeypatch, capsys):
    """Successful execution returns zero without an error diagnostic."""
    def successful_run():
        """Represent a successfully completed main action."""
        return None

    monkeypatch.setattr(demo, "main", successful_run)

    assert demo.run_cli() == 0
    assert capsys.readouterr().err == ""