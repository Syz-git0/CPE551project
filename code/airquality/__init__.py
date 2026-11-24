"""Air quality data tools for Group 21."""

from .dataset import AirQualityDataset, SchemaError
from .epa_daily import EPA_DAILY_FILES, read_epa_daily_zip
from .epa_files import read_epa_file_names
from .epa_hourly import read_epa_hourly_zip
from .evaluation import evaluate_forecasts, mean_absolute_error, root_mean_squared_error
from .forecasting import FittedForecaster, fit_forecaster, predict_forecasts, predict_persistence
from .replay import ReplayWindow, chronological_replay, rolling_replay

__all__ = [
    "AirQualityDataset", "SchemaError", "EPA_DAILY_FILES", "read_epa_daily_zip",
    "read_epa_file_names", "read_epa_hourly_zip",
    "mean_absolute_error", "root_mean_squared_error",
    "evaluate_forecasts", "FittedForecaster", "fit_forecaster", "predict_forecasts", "predict_persistence",
    "ReplayWindow", "chronological_replay", "rolling_replay",
]
