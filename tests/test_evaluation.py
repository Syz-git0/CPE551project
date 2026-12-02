"""Test evaluation."""

import numpy as np
import pandas as pd
import pytest

from airquality import mean_absolute_error, root_mean_squared_error


def test_metrics_match_independent_hand_calculation():
    # Errors are 0, -2 and 4: MAE = 6/3; MSE = 20/3.
    """Compare MAE and RMSE with values calculated independently."""
    observed = [10, 20, 30]
    predicted = [10, 18, 34]
    assert mean_absolute_error(observed, predicted) == pytest.approx(2.0)
    assert root_mean_squared_error(observed, predicted) == pytest.approx(2.581988897471611)


@pytest.mark.parametrize("metric", [mean_absolute_error, root_mean_squared_error])
def test_identical_values_and_single_negative_prediction(metric):
    """Exercise zero error and a signed prediction on a single pair."""
    assert metric([0, 2, 5], [0, 2, 5]) == 0.0
    assert metric([2], [-1]) == 3.0


def test_numeric_arrays_and_series_keep_input_values():
    """Verify that scoring preserves the caller's NumPy and pandas inputs."""
    times = pd.date_range("2022-01-01", periods=3, freq="h", tz="UTC")
    observed = pd.Series([10., 20., 30.], index=times)
    predicted = pd.Series([10., 18., 34.], index=times)
    original = observed.copy()
    original_prediction = predicted.copy()
    assert mean_absolute_error(observed, predicted) == pytest.approx(2.0)
    assert mean_absolute_error(observed, predicted.to_numpy()) == pytest.approx(2.0)
    assert root_mean_squared_error(observed.to_numpy(), predicted.to_numpy()) == pytest.approx(2.581988897471611)
    pd.testing.assert_series_equal(observed, original)
    pd.testing.assert_series_equal(predicted, original_prediction)


@pytest.mark.parametrize("metric", [mean_absolute_error, root_mean_squared_error])
@pytest.mark.parametrize("observed, predicted, message", [
    ([], [], "empty"),
    ([1, 2], [1], "same length"),
    ([[1, 2]], [[1, 2]], "one-dimensional"),
    (1, 1, "one-dimensional"),
    ([np.nan], [1], "finite"),
    ([1], [np.inf], "finite"),
    ([-np.inf], [1], "finite"),
])
def test_invalid_shape_length_and_nonfinite_values(metric, observed, predicted, message):
    """Reject invalid dimensions, unequal lengths and nonfinite metric inputs."""
    with pytest.raises(ValueError, match=message):
        metric(observed, predicted)


@pytest.mark.parametrize("metric", [mean_absolute_error, root_mean_squared_error])
@pytest.mark.parametrize("values", [["1"], [True], [1, True], [1, "2"], [None], [1j], {1, 2}, {"value": 1}])
def test_nonnumeric_and_unordered_inputs_are_rejected(metric, values):
    """Require ordered numeric observations and predictions."""
    with pytest.raises((TypeError, ValueError)):
        metric(values, [1])
    with pytest.raises((TypeError, ValueError)):
        metric([1], values)


@pytest.mark.parametrize("metric", [mean_absolute_error, root_mean_squared_error])
def test_series_with_different_time_pairing_are_rejected(metric):
    """Reject series whose values correspond to different timestamps."""
    times = pd.date_range("2022-01-01", periods=2, freq="h", tz="UTC")
    observed = pd.Series([1., 2.], index=times)
    for wrong_times in (times[::-1], times + pd.Timedelta(hours=1)):
        predicted = pd.Series([1., 2.], index=wrong_times)
        with pytest.raises(ValueError, match="identical indexes"):
            metric(observed, predicted)


@pytest.mark.parametrize("metric", [mean_absolute_error, root_mean_squared_error])
def test_large_representable_errors_do_not_overflow(metric):
    """Calculate finite metrics when the final error is representable."""
    assert metric([0., 0.], [1e200, 1e200]) == pytest.approx(1e200)
    with pytest.raises(ValueError, match="float64 range"):
        metric([-1e308], [1e308])
