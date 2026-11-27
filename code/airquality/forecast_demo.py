"""Run the public tree/persistence interfaces using packaged validation data."""

import json
from pathlib import Path

import pandas as pd
from threadpoolctl import threadpool_limits

from .dataset import AirQualityDataset
from .evaluation import evaluate_forecasts
from .forecast_inputs import EXPERIMENT_SPLITS, chronological_split, prepare_forecast_inputs
from .forecasting import fit_forecaster, predict_forecasts, predict_persistence


def run_forecasting_demo(dataset: AirQualityDataset, *, output_folder: Path | None = None,
                          sensor_id: str = "147831", threads: int = 4) -> dict:
    """Train once on January-August and compare only September-October 2022.

    A common six-hour-bounded origin schedule matches the local comparison.
    Boundary exclusions and missing/invalid evaluation cases are reported
    separately. No modeltest import, checkpoint or deep-learning package is used.
    """
    features, targets, observations = prepare_forecast_inputs(dataset, end=EXPERIMENT_SPLITS["validation"][1])
    train_features, train_targets = chronological_split(
        features, targets, start=EXPERIMENT_SPLITS["train"][0], end=EXPERIMENT_SPLITS["train"][1],
    )
    validation_features, validation_targets = chronological_split(
        features, targets, start=EXPERIMENT_SPLITS["validation"][0], end=EXPERIMENT_SPLITS["validation"][1],
    )
    times = validation_features.index.get_level_values("forecast_origin")
    sensor = validation_features.index.get_level_values("sensor_id") == sensor_id
    if not sensor.any():
        raise ValueError(f"Unknown validation sensor {sensor_id}")
    end = pd.Timestamp(EXPERIMENT_SPLITS["validation"][1], tz="UTC")
    inside = times + pd.Timedelta(hours=6) < end
    origins = validation_features.index[sensor & inside]
    boundary_exclusions = validation_features.index[sensor & ~inside].to_frame(index=False)
    boundary_exclusions["status_reason"] = "six_hour_target_outside_validation"
    # Validation labels for other sensors remain outside the scoring call.
    selected_validation = validation_targets.loc[validation_targets.sensor_id == sensor_id].copy()
    selected_validation.attrs["split"] = "validation"
    selected_features = validation_features.loc[sensor].copy()
    with threadpool_limits(limits=threads):
        model = fit_forecaster(train_features, train_targets, model_name="tree",
                               validation_features=selected_features,
                               validation_targets=selected_validation)
        predictions = predict_forecasts(model, selected_features, origins)
    persistence = predict_persistence(observations, origins)
    records, scores = evaluate_forecasts(predictions, persistence, selected_validation)
    records["split"] = "validation"
    scores["split"] = "validation"
    excluded = records.loc[records.evaluation_status == "excluded"].copy()
    result = {"model": model, "predictions": predictions, "persistence": persistence,
              "records": records, "scores": scores, "excluded": excluded,
              "boundary_exclusions": boundary_exclusions}
    if output_folder is not None:
        output_folder = Path(output_folder)
        output_folder.mkdir(parents=True, exist_ok=True)
        for name in ("predictions", "persistence", "records", "scores", "excluded", "boundary_exclusions"):
            result[name].to_csv(output_folder / f"{name}.csv", index=False)
        configuration = {"sensor_id": sensor_id, "model_name": "tree", "splits": EXPERIMENT_SPLITS,
                         "evaluated_split": "validation", "timestamp_status": "provisional",
                         "correction_status": "uncorrected", "baseline_max_age_hours": 0,
                         "boundary_excluded_origins": len(boundary_exclusions),
                         "boundary_excluded_target_rows": validation_targets.attrs["boundary_excluded_count"],
                         "training_counts": model.training_counts,
                         "feature_names": model.feature_names}
        (output_folder / "configuration.json").write_text(json.dumps(configuration, indent=2))
    return result
