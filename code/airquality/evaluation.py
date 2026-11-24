"""Calculate paired forecast errors without filling or dropping observations.

Group 21, Shengyong Zhang. Inputs are aligned one-dimensional numeric values.
Outputs are MAE and RMSE in the input units. See docs/evaluation.md.
Dependencies: numpy and pandas.
"""

from numbers import Real
from collections import Counter
import json

import numpy as np
import pandas as pd

from .dataset import SchemaError
from .forecast_schema import FORECAST_KEYS, validate_rows


def _numeric_values(values, name: str) -> np.ndarray:
    """Require a nonempty vector of finite real numbers."""
    try:
        array = np.asarray(values, dtype=object)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} must be a one-dimensional numeric sequence") from error
    if array.ndim != 1:
        raise ValueError(f"{name} must be one-dimensional")
    if array.size == 0:
        raise ValueError(f"{name} must not be empty")
    for value in array:
        if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
            raise TypeError(f"{name} must contain real numbers, not strings or booleans")
    try:
        array = array.astype(np.float64)
    except (OverflowError, ValueError) as error:
        raise ValueError(f"{name} exceeds the finite float64 range") from error
    if not np.isfinite(array).all():
        raise ValueError(f"{name} must contain only finite values")
    return array


def _absolute_errors(observed, predicted) -> np.ndarray:
    """Check pair identity before subtracting values in their supplied order."""
    if isinstance(observed, pd.Series) and isinstance(predicted, pd.Series):
        if not observed.index.equals(predicted.index):
            raise ValueError("observed and predicted Series must have identical indexes")
    observed_values = _numeric_values(observed, "observed")
    predicted_values = _numeric_values(predicted, "predicted")
    if observed_values.shape != predicted_values.shape:
        raise ValueError("observed and predicted must have the same length")
    try:
        with np.errstate(over="raise", invalid="raise"):
            return np.abs(predicted_values - observed_values)
    except FloatingPointError as error:
        raise ValueError("Prediction errors exceed the finite float64 range") from error


def mean_absolute_error(observed, predicted) -> float:
    """Return mean absolute error for aligned observations and predictions.

    Accept numeric lists, NumPy vectors and numeric pandas Series. Two Series
    must have identical indexes; other combinations are paired by position.
    Negative predictions are retained. Inputs are never modified or filtered.
    Raise TypeError for nonnumeric values and ValueError for invalid shape,
    length, indexes, empty input, nonfinite values or unrepresentable errors.
    """
    errors = _absolute_errors(observed, predicted)
    largest_error = float(errors.max())
    if largest_error == 0:
        return 0.0
    # Scaling avoids overflow when summing large but representable errors.
    return float(largest_error * np.mean(errors / largest_error))


def root_mean_squared_error(observed, predicted) -> float:
    """Return root mean squared error using the same input rules as MAE."""
    errors = _absolute_errors(observed, predicted)
    largest_error = float(errors.max())
    if largest_error == 0:
        return 0.0
    # Square normalized errors so large concentrations do not overflow.
    squared_errors = (errors / largest_error) ** 2
    return float(largest_error * np.sqrt(np.mean(squared_errors)))


def evaluate_forecasts(model_predictions: pd.DataFrame, persistence_predictions: pd.DataFrame,
                       targets: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return aligned records and scores, including common exclusions and reasons.

    Persistence rows define the requested candidate schedule. All model methods
    use one shared valid mask for each sensor/horizon. Missing model rows are
    excluded for every method. Finite negative model predictions are retained;
    observed and persistence concentrations must be finite and nonnegative.
    Reason counts may overlap when one candidate has multiple invalid inputs.
    """
    validate_rows(persistence_predictions, value_column="baseline_prediction")
    validate_rows(targets, value_column="observed")
    if not isinstance(model_predictions, pd.DataFrame) or "model_name" not in model_predictions:
        raise SchemaError("Model predictions require a model_name column")
    if persistence_predictions.empty or model_predictions.empty:
        raise ValueError("Evaluation requires candidate rows and at least one model")
    if any(not isinstance(name, str) or not name or name == "persistence"
           for name in model_predictions.model_name.unique()):
        raise SchemaError("Model names must identify models separately from persistence")
    base = persistence_predictions.set_index(FORECAST_KEYS)
    actual = targets.set_index(FORECAST_KEYS).reindex(base.index).observed.to_numpy(dtype=float, na_value=np.nan)
    baseline = base.baseline_prediction.to_numpy(dtype=float, na_value=np.nan)
    methods = {}
    for name, frame in model_predictions.groupby("model_name", sort=False):
        validate_rows(frame, value_column="model_prediction")
        if not frame.set_index(FORECAST_KEYS).index.isin(base.index).all():
            raise SchemaError("Model predictions contain keys outside the persistence candidate schedule")
        methods[name] = frame.set_index(FORECAST_KEYS).reindex(base.index)
    for field, default in (("units", "ug/m3"), ("target_feature", "pm2.5_atm"),
                           ("correction_status", "uncorrected")):
        values = []
        for frame in [persistence_predictions, model_predictions, targets]:
            values.extend(frame[field].dropna().unique() if field in frame else [frame.attrs.get(field, default)])
        if len(set(values)) != 1 or (field == "units" and values[0] != "ug/m3"):
            raise SchemaError(f"Evaluation requires matching {field}")
    observed_valid = np.isfinite(actual) & (actual >= 0)
    baseline_valid = np.isfinite(baseline) & (baseline >= 0)
    if "prediction_status" in base:
        baseline_valid &= base.prediction_status.eq("available").fillna(False).to_numpy(dtype=bool)
    reasons = np.full(len(base), "", dtype=object)

    def add_reason(mask, label):
        reasons[mask] = np.where(reasons[mask] == "", label, reasons[mask] + ";" + label)

    add_reason(np.isnan(actual), "missing_observed")
    add_reason(~np.isnan(actual) & ~observed_valid, "invalid_observed")
    for position in np.flatnonzero(~baseline_valid):
        detail = base.status_reason.iloc[position] if "status_reason" in base else ""
        reasons[position] += (";" if reasons[position] else "") + (
            str(detail) if pd.notna(detail) and detail else "unavailable_persistence")
    model_values, model_valid = {}, {}
    common = observed_valid & baseline_valid
    for name, frame in methods.items():
        values = frame.model_prediction.to_numpy(dtype=float, na_value=np.nan)
        valid = np.isfinite(values)
        if "prediction_status" in frame:
            valid &= frame.prediction_status.eq("available").fillna(False).to_numpy(dtype=bool)
        for position in np.flatnonzero(~valid):
            detail = frame.status_reason.iloc[position] if "status_reason" in frame else ""
            detail = str(detail) if pd.notna(detail) and detail else "missing_prediction_or_record"
            reasons[position] += (";" if reasons[position] else "") + f"model:{name}:{detail}"
        model_values[name], model_valid[name] = values, valid
        common &= valid
    records = []
    for name, frame in methods.items():
        result = base.index.to_frame(index=False)
        result["model_name"] = name
        result["observed"] = actual
        result["baseline_prediction"] = baseline
        result["model_prediction"] = model_values[name]
        result["evaluation_status"] = np.where(common, "eligible", "excluded")
        result["status_reason"] = reasons
        result["model_status_reason"] = frame.status_reason.to_numpy() if "status_reason" in frame else ""
        for field, default in (("units", "ug/m3"), ("target_feature", "pm2.5_atm"),
                               ("correction_status", "uncorrected"), ("timestamp_status", "provisional")):
            result[field] = base[field].to_numpy() if field in base else default
            if field == "timestamp_status" and field in frame:
                result.loc[frame[field].fillna("provisional").to_numpy() != "verified", field] = "provisional"
        records.append(result)
    aligned = pd.concat(records, ignore_index=True)
    summaries = []
    identity = base.index.to_frame(index=False)
    for (sensor_id, horizon), indexes in identity.groupby(["sensor_id", "horizon_hours"], sort=False).indices.items():
        eligible = indexes[common[indexes]]
        counts = Counter(reason for value in reasons[indexes] for reason in value.split(";") if reason)
        for name, values, available in [("persistence", baseline, baseline_valid)] + [
            (name, model_values[name], model_valid[name]) for name in methods
        ]:
            summaries.append({
                "sensor_id": sensor_id, "model_name": name, "horizon_hours": horizon,
                "candidate_count": len(indexes), "paired_count": len(eligible),
                "excluded_count": len(indexes) - len(eligible),
                "valid_observed_count": int(observed_valid[indexes].sum()),
                "prediction_available_count": int(available[indexes].sum()),
                "excluded_reason_counts": json.dumps(dict(sorted(counts.items()))),
                "mae": mean_absolute_error(actual[eligible], values[eligible]) if len(eligible) else np.nan,
                "rmse": root_mean_squared_error(actual[eligible], values[eligible]) if len(eligible) else np.nan,
                "score_status": "available" if len(eligible) else "no_common_pairs",
                "units": "ug/m3", "target_feature": aligned.target_feature.iloc[0],
                "correction_status": aligned.correction_status.iloc[0],
                "timestamp_status": "verified" if aligned.timestamp_status.eq("verified").all() else "provisional",
            })
    return aligned, pd.DataFrame(summaries)
