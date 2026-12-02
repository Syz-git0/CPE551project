"""Use synthetic hourly data for model contract and leakage tests."""

import numpy as np
import pandas as pd
import pytest

from airquality.model_data import ForecastData


@pytest.fixture
def data():
    """Build synthetic UTC observations spanning all three study splits."""
    times = pd.date_range("2022-08-28", "2023-01-02", freq="h", tz="UTC")
    hour = np.arange(len(times))[:, None]
    pm25 = (10 + 2 * np.sin(hour / 12) + np.arange(3)[None, :]).astype(np.float32)
    environment = np.broadcast_to(np.array([50., 65., 1000.]), (*pm25.shape, 3)).copy()
    return ForecastData(times, ["147831", "neighbor_a", "neighbor_b"], pm25,
                        environment.astype(np.float32), np.array([[37.77, -122.40],
                                                                  [37.771, -122.401],
                                                                  [37.79, -122.42]]))


def pytest_addoption(parser):
    """Register the optional neural-model test switch."""
    parser.addoption("--neural-models", action="store_true", help="Run optional neural backend contracts")


def pytest_configure(config):
    """Register the neural test marker."""
    config.addinivalue_line("markers", "neural: optional neural experiment tests")


def pytest_collection_modifyitems(config, items):
    """Deselect neural contracts unless explicitly requested."""
    if not config.getoption("--neural-models"):
        optional = [item for item in items if item.get_closest_marker("neural")]
        config.hook.pytest_deselected(items=optional)
        items[:] = [item for item in items if item not in optional]
