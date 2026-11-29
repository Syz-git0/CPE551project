"""Rolling concentration-average baseline.

Author: Christina Bennett, Group 21, CPE551.
"""

from numbers import Integral
from statistics import mean
import numpy as np
import pandas as pd
from .dataset import SchemaError
from .forecast_schema import metadata, validate_horizons, validate_index, validate_rows


def predict_rolling_average(observations, forecast_origins, *, window_hours, horizons=(1, 6)):
    """Predict horizons using complete historical windows ending at each origin."""
    if not isinstance(observations, pd.DataFrame):
        raise TypeError("observations must be a pandas DataFrame")
    validate_index(observations.index, time_name="utc")
    validate_index(forecast_origins)
    horizons = validate_horizons(horizons)
    if isinstance(window_hours, bool) or not isinstance(window_hours, Integral):
        raise TypeError("window_hours must be an integer")
    if window_hours < 1:
        raise ValueError("window_hours must be positive")
    window_hours = int(window_hours)
    if (
        not observations.columns.is_unique
        or "concentration" not in observations
        or observations["concentration"].dtype.kind not in "iuf"
    ):
        raise SchemaError("observations requires numeric concentration")
    if observations.attrs.get("units", "ug/m3") != "ug/m3":
        raise SchemaError("Observations must use ug/m3")
    if len(forecast_origins) == 0:
        raise ValueError("Supply at least one forecast origin")

    requested = forecast_origins.to_frame(index=False)
    columns = []
    for lag in range(window_hours - 1, -1, -1):
        # Retrieve exact hours; never skip gaps or use future readings.
        keys = pd.MultiIndex.from_arrays(
            [
                requested.sensor_id,
                requested.forecast_origin - pd.Timedelta(hours=lag),
            ],
            names=["sensor_id", "utc"],
        )
        columns.append(
            observations.concentration.reindex(keys).to_numpy(
                dtype=float, na_value=np.nan
            )
        )

    windows = np.column_stack(columns)
    valid = np.isfinite(windows) & (windows >= 0)
    valid_count = valid.sum(axis=1)
    missing_count = np.isnan(windows).sum(axis=1)
    invalid_count = (~valid & ~np.isnan(windows)).sum(axis=1)
    complete = valid_count == window_hours
    predictions = np.full(len(requested), np.nan)
    reasons = []

    for position in range(len(requested)):
        details = []
        if missing_count[position]:
            details.append(f"missing_window_hours={missing_count[position]}")
        if invalid_count[position]:
            details.append(f"invalid_window_hours={invalid_count[position]}")
        if complete[position]:
            predictions[position] = mean(windows[position].tolist())
        reasons.append(";".join(details))

    parts = []
    for horizon in horizons:
        result = requested.copy()
        result["target_time"] = result.forecast_origin + pd.Timedelta(hours=horizon)
        result["horizon_hours"] = horizon
        result["baseline_prediction"] = predictions
        result["baseline_name"] = "rolling_average"
        result["window_hours"] = window_hours
        result["window_start_utc"] = (
            result.forecast_origin - pd.Timedelta(hours=window_hours - 1)
        )
        result["window_end_utc"] = result.forecast_origin
        result["valid_hour_count"] = valid_count
        result["missing_hour_count"] = missing_count
        result["invalid_hour_count"] = invalid_count
        result["prediction_status"] = np.where(complete, "available", "unavailable")
        result["status_reason"] = reasons
        for name, value in metadata(observations).items():
            result[name] = value
        parts.append(result)

    output = pd.concat(parts, ignore_index=True)
    output.attrs.update(metadata(observations))
    validate_rows(output, value_column="baseline_prediction")
    return output


def as_evaluation_method(predictions):
    """Provide separately named rolling-average rows to the existing evaluator."""
    validate_rows(predictions, value_column="baseline_prediction")
    if "window_hours" not in predictions:
        raise SchemaError("Rolling predictions require window_hours")
    windows = predictions["window_hours"]
    if windows.dtype.kind not in "iu" or not windows.gt(0).all():
        raise SchemaError("window_hours must contain positive integers")
    result = predictions.copy(deep=True)
    result["model_prediction"] = result["baseline_prediction"]
    result["model_name"] = "rolling_average_" + windows.astype(str) + "h"
    validate_rows(result, value_column="model_prediction")
    return result


def main():
    """Export actual-data predictions on the existing validation schedule."""
    import argparse
    import json
    from pathlib import Path
    from .dataset import AirQualityDataset
    from .forecast_inputs import (
        EXPERIMENT_SPLITS, chronological_split, prepare_forecast_inputs,
    )

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sensor-id", required=True)
    parser.add_argument("--window-hours", required=True, type=int)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    dataset = AirQualityDataset.from_purpleair(root / "data/PurpleAirSF-1H")
    features, targets, observations = prepare_forecast_inputs(
        dataset, end=EXPERIMENT_SPLITS["validation"][1]
    )
    validation_features, _ = chronological_split(
        features, targets,
        start=EXPERIMENT_SPLITS["validation"][0],
        end=EXPERIMENT_SPLITS["validation"][1],
    )
    times = validation_features.index.get_level_values("forecast_origin")
    sensor = validation_features.index.get_level_values("sensor_id") == args.sensor_id
    if not sensor.any():
        raise ValueError(f"No validation origins for sensor {args.sensor_id}")
    end = pd.Timestamp(EXPERIMENT_SPLITS["validation"][1], tz="UTC")
    origins = validation_features.index[
        sensor & (times + pd.Timedelta(hours=6) < end)
    ]

    predictions = predict_rolling_average(
        observations, origins, window_hours=args.window_hours
    )
    method_rows = as_evaluation_method(predictions)
    output = root / "outputs/rolling_baseline"
    output.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(output / "rolling_predictions.csv", index=False)
    method_rows.to_csv(output / "evaluation_method_rows.csv", index=False)

    configuration = {
        "sensor_id": args.sensor_id,
        "window_hours": args.window_hours,
        "horizons": [1, 6],
        "evaluated_split": "validation",
        "validation_period": list(EXPERIMENT_SPLITS["validation"]),
        "window_policy": "complete UTC hours ending at forecast origin",
        "timestamp_status": "provisional",
        "correction_status": "uncorrected",
        "final_test_evaluated": False,
    }
    (output / "configuration.json").write_text(
        json.dumps(configuration, indent=2), encoding="utf-8"
    )
    print(predictions.groupby(["horizon_hours", "prediction_status"]).size())
    print(predictions.head().to_string(index=False))
    print("Output folder:", output)
    print("Schema validated; final test period was not evaluated.")


if __name__ == "__main__":
    main()
