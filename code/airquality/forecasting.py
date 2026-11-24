"""Public DataFrame interfaces for tree forecasts and strict persistence.

Group 21, Shengyong Zhang. Hourly outputs are PM2.5 concentrations, not AQI.
Inputs follow docs/forecasting_interface.md. Dependencies: numpy, pandas,
scikit-learn. Chronos/graph experiments remain separate under modeltest/.
"""

from dataclasses import dataclass
from numbers import Integral

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from .dataset import SchemaError
from .evaluation import mean_absolute_error, root_mean_squared_error
from .forecast_schema import (FEATURE_KEYS, metadata, validate_features, validate_horizons,
                              validate_index, validate_rows, validate_times)
from .timing import timed


@dataclass
class FittedForecaster:
    """Independent horizon estimators and the exact training feature contract."""
    estimators: dict
    feature_names: tuple[str, ...]
    horizons: tuple[int, ...]
    training_counts: dict
    validation_scores: pd.DataFrame
    measurement: dict


def _select_training(features, targets, horizon):
    selected = targets.loc[targets.horizon_hours == horizon]
    keys = pd.MultiIndex.from_frame(selected[FEATURE_KEYS])
    inputs = features.reindex(keys).to_numpy(dtype=float, na_value=np.nan)
    observed = selected.observed.to_numpy(dtype=float, na_value=np.nan)
    valid = np.isfinite(observed) & (observed >= 0) & np.isfinite(inputs).any(axis=1)
    return inputs[valid], observed[valid], int((~valid).sum())


@timed
def fit_forecaster(train_features: pd.DataFrame, train_targets: pd.DataFrame, *, model_name: str,
                   validation_features=None, validation_targets=None,
                   horizons=(1, 6), random_state: int = 42) -> FittedForecaster:
    """Fit tree models on supplied training rows; optionally score later validation.

    The caller selects chronological splits before calling. The function checks
    that validation origins follow every training feature and target timestamp.
    Feature generation must already be causal; arbitrary feature provenance
    cannot be established from a numeric table. No imputation/scaling is fitted.
    """
    if model_name in {"chronos", "graph"}:
        raise NotImplementedError("The public DataFrame adapter currently supports tree; other models remain local experiments")
    if model_name != "tree":
        raise ValueError("model_name must be tree for the current public adapter")
    horizons = validate_horizons(horizons)
    validate_features(train_features)
    validate_rows(train_targets, value_column="observed")
    if train_features.empty or train_targets.empty:
        raise ValueError("Training features and targets must not be empty")
    for field in ("units", "target_feature", "correction_status"):
        if field in train_targets.attrs and train_targets.attrs[field] != metadata(train_features)[field]:
            raise SchemaError(f"Training target {field} differs from feature metadata")
    if (validation_features is None) != (validation_targets is None):
        raise ValueError("Supply validation features and targets together")
    if validation_features is not None:
        validate_features(validation_features)
        validate_rows(validation_targets, value_column="observed")
        if validation_features.empty or validation_targets.empty:
            raise ValueError("Validation features and targets must not be empty")
        if list(validation_features.columns) != list(train_features.columns):
            raise SchemaError("Validation features must match the training columns")
        for field in ("units", "target_feature", "correction_status"):
            if metadata(validation_features)[field] != metadata(train_features)[field]:
                raise SchemaError(f"Validation {field} differs from training")
            if field in validation_targets.attrs and validation_targets.attrs[field] != metadata(train_features)[field]:
                raise SchemaError(f"Validation target {field} differs from training")
        last_training = max(train_targets.target_time.max(),
                            train_features.index.get_level_values("forecast_origin").max())
        first_validation = min(validation_targets.forecast_origin.min(),
                               validation_features.index.get_level_values("forecast_origin").min())
        if last_training >= first_validation:
            raise SchemaError("Validation must follow all training origins and targets")
    estimators, counts = {}, {}
    for horizon in horizons:
        inputs, observed, excluded = _select_training(train_features, train_targets, horizon)
        if not len(observed):
            raise ValueError(f"No eligible training pairs for horizon {horizon}")
        estimator = HistGradientBoostingRegressor(
            max_iter=100, max_leaf_nodes=31, min_samples_leaf=20,
            learning_rate=0.05, l2_regularization=1.0,
            early_stopping=False, random_state=random_state,
        )
        estimator.fit(inputs, observed)
        estimators[horizon] = estimator
        counts[horizon] = {"fitted_count": len(observed), "excluded_count": excluded}
    fitted = FittedForecaster(estimators, tuple(train_features.columns), horizons,
                             counts, pd.DataFrame(), metadata(train_features))
    if validation_features is not None:
        scores = []
        for horizon, estimator in estimators.items():
            inputs, observed, excluded = _select_training(validation_features, validation_targets, horizon)
            predicted = estimator.predict(inputs) if len(inputs) else np.array([])
            scores.append({"horizon_hours": horizon, "paired_count": len(observed),
                           "excluded_count": excluded,
                           "mae": mean_absolute_error(observed, predicted) if len(observed) else np.nan,
                           "rmse": root_mean_squared_error(observed, predicted) if len(observed) else np.nan})
        fitted.validation_scores = pd.DataFrame(scores)
    return fitted


@timed
def predict_forecasts(model: FittedForecaster, features: pd.DataFrame,
                      forecast_origins: pd.MultiIndex, *, horizons=(1, 6)) -> pd.DataFrame:
    """Predict selected sensor/origin keys without reading any target labels."""
    if not isinstance(model, FittedForecaster):
        raise TypeError("model must be returned by fit_forecaster")
    validate_features(features)
    validate_index(forecast_origins)
    horizons = validate_horizons(horizons)
    if not set(horizons).issubset(model.horizons):
        raise ValueError("Requested horizon was not fitted")
    if set(features.columns) != set(model.feature_names):
        raise SchemaError("Prediction features must match the fitted feature names")
    for name in ("units", "target_feature", "correction_status"):
        if metadata(features)[name] != model.measurement[name]:
            raise SchemaError(f"Prediction {name} differs from training")
    values = features.reindex(forecast_origins).loc[:, list(model.feature_names)].to_numpy(dtype=float, na_value=np.nan)
    present = forecast_origins.isin(features.index)
    valid = present & np.isfinite(values).any(axis=1)
    reason = np.where(~present, "missing_feature_row", np.where(~valid, "all_features_missing", ""))
    parts = []
    for horizon in horizons:
        predicted = np.full(len(values), np.nan)
        if valid.any():
            predicted[valid] = model.estimators[horizon].predict(values[valid])
        result = forecast_origins.to_frame(index=False)
        result["target_time"] = result.forecast_origin + pd.Timedelta(hours=horizon)
        result["horizon_hours"] = horizon
        result["model_prediction"] = predicted
        result["model_name"] = "hist_gradient_boosting"
        result["prediction_status"] = np.where(valid, "available", "unavailable")
        result["status_reason"] = reason
        result["missing_feature_count"] = np.isnan(values).sum(axis=1)
        for name, value in model.measurement.items():
            result[name] = value
        if metadata(features)["timestamp_status"] != "verified":
            result["timestamp_status"] = metadata(features)["timestamp_status"]
        parts.append(result)
    return pd.concat(parts, ignore_index=True)


@timed
def predict_persistence(observations: pd.DataFrame, forecast_origins: pd.MultiIndex, *,
                        horizons=(1, 6), max_age_hours: int = 0) -> pd.DataFrame:
    """Default: require a valid concentration exactly at the forecast origin.

    Missing/negative/nonfinite origin readings produce unavailable records.
    A positive explicit age limit enables bounded reuse of older valid readings;
    this option never fills feature gaps or accesses a future measurement.
    """
    if not isinstance(observations, pd.DataFrame):
        raise TypeError("observations must be a pandas DataFrame")
    validate_index(observations.index, time_name="utc")
    validate_index(forecast_origins)
    if ("concentration" not in observations or observations.concentration.dtype.kind not in "iuf"
            or not observations.columns.is_unique):
        raise SchemaError("observations requires a real numeric concentration column")
    if observations.attrs.get("units", "ug/m3") != "ug/m3":
        raise SchemaError("Persistence observations must use ug/m3")
    if isinstance(max_age_hours, bool) or not isinstance(max_age_hours, Integral) or max_age_hours < 0:
        raise ValueError("max_age_hours must be a nonnegative integer")
    horizons = validate_horizons(horizons)
    requested = forecast_origins.to_frame(index=False)
    exact_keys = pd.MultiIndex.from_arrays(
        [requested.sensor_id, requested.forecast_origin], names=["sensor_id", "utc"],
    )
    exact = observations.concentration.reindex(exact_keys).to_numpy(dtype=float, na_value=np.nan)
    prediction = np.where(np.isfinite(exact) & (exact >= 0), exact, np.nan)
    source = pd.Series(pd.NaT, index=np.arange(len(requested)), dtype="datetime64[ns, UTC]")
    valid = np.isfinite(prediction)
    source.loc[valid] = requested.loc[valid, "forecast_origin"].to_numpy()
    if max_age_hours:
        for sensor in requested.sensor_id.unique():
            mask = requested.sensor_id.eq(sensor).to_numpy()
            if sensor not in observations.index.get_level_values("sensor_id"):
                continue
            available = observations.xs(sensor, level="sensor_id").concentration.sort_index()
            available = available.loc[np.isfinite(available) & available.ge(0)]
            if available.empty:
                continue
            times = pd.DatetimeIndex(requested.loc[mask, "forecast_origin"])
            selected = available.index.get_indexer(times, method="pad", tolerance=pd.Timedelta(hours=int(max_age_hours)))
            eligible = selected >= 0
            indexes = np.flatnonzero(mask)[eligible]
            prediction[indexes] = available.to_numpy()[selected[eligible]]
            source.loc[indexes] = available.index[selected[eligible]].to_numpy()
    valid = np.isfinite(prediction)
    invalid_origin = ~np.isnan(exact) & (~np.isfinite(exact) | (exact < 0))
    reason = np.where(valid, "", np.where(invalid_origin, "invalid_origin_reading", "missing_origin_reading"))
    if max_age_hours:
        reason = np.where(valid, "", "no_valid_reading_within_age_limit")
    parts = []
    for horizon in horizons:
        result = requested.copy()
        result["target_time"] = result.forecast_origin + pd.Timedelta(hours=horizon)
        result["horizon_hours"] = horizon
        result["baseline_prediction"] = prediction
        result["baseline_source_time"] = source.to_numpy()
        result["baseline_age_hours"] = (result.forecast_origin - source).dt.total_seconds() / 3600
        result["baseline_name"] = "persistence"
        result["prediction_status"] = np.where(valid, "available", "unavailable")
        result["status_reason"] = reason
        for name, value in metadata(observations).items():
            result[name] = value
        parts.append(result)
    return pd.concat(parts, ignore_index=True)
