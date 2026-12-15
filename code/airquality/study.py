"""Run model studies, freeze validation choices and report results."""

from datetime import datetime, timezone
import importlib.metadata
import json
import logging
import os
from pathlib import Path
import platform
import subprocess
import sys
from types import SimpleNamespace

FOLDER = Path(__file__).resolve().parents[2] / "outputs"
os.environ.setdefault("HF_HOME", str(FOLDER / ".cache/huggingface"))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(os.cpu_count() or 1))

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from .data_io import file_digest, write_table
from .evaluation import evaluate_forecasts, mean_absolute_error, root_mean_squared_error
from .events import assess_episodes, event_summary, hourly_cases, observed_episodes
from .model_data import (ForecastData, PROJECT_ROOT, SPLITS, TIMINGS, load_data, next_day_inputs,
                         positions, prediction_records, summarize)
from .models import GlobalGradientBoosting, RandomForestForecaster, RidgeForecaster
from .replay import replay_forecasts

DEFAULT_MODELS = ["ridge", "forest", "tree"]
LOCAL_MODELS = DEFAULT_MODELS
MODEL_PACKAGES = ("numpy", "pandas", "scikit-learn", "scipy", "joblib", "threadpoolctl")
SETTING_NAMES = ("sensor_id", "variant", "seed", "tree_iterations", "ridge_alpha",
                 "forest_trees", "forest_depth", "forest_min_leaf", "forest_max_samples", "threads")


def experiment_hashes() -> dict:
    """Hash model code, requirements and source data."""
    files = [PROJECT_ROOT / "code/airquality" / name for name in (
        "dataset.py", "model_data.py", "models.py",
        "study.py", "replay.py", "evaluation.py", "forecast_schema.py", "events.py",
    )]
    files += [PROJECT_ROOT / name for name in ("requirements.txt", "code/run_study.py")]
    files += [PROJECT_ROOT / "data/PurpleAirSF-1H" / name for name in (
        "data.npz", "IDs.json", "sensor_loc.csv",
    )]
    return {path.relative_to(PROJECT_ROOT).as_posix(): file_digest(path) for path in files}


def _portable_hashes(hashes: dict) -> dict:
    """Read hash keys written with either platform's path separator."""
    return {name.replace("\\", "/"): digest for name, digest in hashes.items()}


def _model_package_versions() -> dict:
    """Return installed versions used to fit and load local models."""
    return {name: importlib.metadata.version(name) for name in MODEL_PACKAGES}


def freeze_selection(validation_folder: Path, destination: Path) -> dict:
    """Freeze validation choices and fitted artifacts without refitting."""
    folder = Path(validation_folder)
    config = json.loads((folder / "configuration.json").read_text())
    status = json.loads((folder / "status.json").read_text())
    if (config["split"] != "validation" or config["quick"] or config["max_train_origins"]
            or config["max_origins"] or config["stride"] != 1
            or config["data_folder"] is not None
            or config["models"] != LOCAL_MODELS or status["status"] != "success"):
        raise ValueError("Selection requires a successful full local three-family validation run")
    if _portable_hashes(config.get("experiment_hashes", {})) != experiment_hashes():
        raise ValueError("Model code, dependencies or data changed since validation; rerun validation")
    model_packages = _model_package_versions()
    if any(config.get("packages", {}).get(name) != version for name, version in model_packages.items()):
        raise ValueError("Installed model package versions changed since validation; rerun validation")
    scores = pd.read_csv(folder / "scores.csv")
    if set(scores.horizon_hours) != {1, 6} or not scores.mae.notna().all():
        raise ValueError("Selection requires valid scores at both horizons")
    if not scores.groupby("horizon_hours").paired_count.nunique().eq(1).all():
        raise ValueError("Selection requires shared valid cases")
    candidates = scores.loc[scores.model_name != "persistence"].groupby("model_name").mae.mean()
    expected = {f"{name}_{config['variant']}" for name in ("ridge", "random_forest", "hist_gradient_boosting")}
    if (set(candidates.index) != expected or len(scores) != 8
            or not scores.groupby("model_name").horizon_hours.nunique().eq(2).all()
            or not scores.paired_count.gt(0).all()):
        raise ValueError("Selection requires all local models and persistence at both horizons")
    checkpoints = [folder / f"{name}.joblib" for name in LOCAL_MODELS]
    frozen = {"selection_rule": "lowest mean validation MAE across 1 h and 6 h",
              "selected_model": candidates.idxmin(), "validation_mean_mae": candidates.to_dict(),
              "settings": {name: config[name] for name in SETTING_NAMES}, "splits": SPLITS,
              "event_threshold": float(scores.event_threshold.iloc[0]),
              "models": LOCAL_MODELS, "timestamp_status": "provisional",
              "validation_folder": folder.resolve().relative_to(PROJECT_ROOT).as_posix(),
              "validation_scores_sha256": file_digest(folder / "scores.csv"),
              "experiment_hashes": experiment_hashes(),
              "packages": model_packages,
              "checkpoint_hashes": {path.resolve().relative_to(PROJECT_ROOT).as_posix(): file_digest(path)
                                    for path in checkpoints},
              "test_used_for_selection": False,
              "prior_holdout_exposure": "Nov-Dec holdout previously evaluated for tree, Chronos and Graph; "
                  "Ridge and RandomForest were added after those results were seen. "
                  "This is a revised comparison, not an untouched confirmatory holdout."}
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    # A new selection is explicit and never silently overwrites the first one.
    with destination.open("x") as stream:
        json.dump(frozen, stream, indent=2)
        stream.write("\n")
    return frozen


def validate_frozen_selection(args) -> dict:
    """Reject changed settings, inputs or fitted artifacts."""
    if getattr(args, "data_folder", None) is not None:
        raise ValueError("Final evaluation requires the checksummed packaged data folder")
    frozen = json.loads(args.selection.read_text())
    if getattr(args, "models", frozen.get("models")) != frozen.get("models"):
        raise ValueError("Final model set differs from the frozen validation choice")
    for name, value in frozen["settings"].items():
        if getattr(args, name) != value:
            raise ValueError(f"Final setting {name} differs from the frozen validation choice")
    if _portable_hashes(frozen["experiment_hashes"]) != experiment_hashes():
        raise ValueError("Model code, dependencies or data changed after selection")
    if "packages" in frozen and frozen["packages"] != _model_package_versions():
        raise ValueError("Installed model package versions changed after selection")
    for name, digest in _portable_hashes(frozen["checkpoint_hashes"]).items():
        if file_digest(PROJECT_ROOT / name) != digest:
            raise ValueError(f"Fitted artifact changed after selection: {name}")
    frozen["validation_folder"] = frozen["validation_folder"].replace("\\", "/")
    folder = PROJECT_ROOT / frozen["validation_folder"]
    if file_digest(folder / "scores.csv") != frozen["validation_scores_sha256"]:
        raise ValueError("Validation scores changed after selection")
    return frozen


def save_study_report(data, records: pd.DataFrame, output: Path, threshold: float, configuration: dict,
                      *, preserve_scores: bool = False):
    """Save shared scores, events and charts."""
    output = Path(output)
    keys = ["sensor_id", "forecast_origin", "target_time", "horizon_hours"]
    base = records.drop_duplicates(keys)[keys + ["baseline_prediction", "units", "target_feature",
                                                "correction_status", "timestamp_status"]].copy()
    base["prediction_status"] = np.where(np.isfinite(base.baseline_prediction), "available", "unavailable")
    target = records.drop_duplicates(keys)[keys + ["observed"]].copy()
    models = records[keys + ["model_name", "model_prediction", "units", "target_feature",
                             "correction_status", "timestamp_status"]].copy()
    models["prediction_status"] = np.where(np.isfinite(models.model_prediction), "available", "unavailable")
    aligned, scores = evaluate_forecasts(models, base, target)
    split = configuration["split"]
    aligned["split"], scores["split"] = split, split
    # Preserve the training-frozen threshold and hourly confusion metrics.
    from .model_data import summarize
    hour_scores = summarize(records, threshold)
    event_columns = ["event_threshold", "true_positive", "false_positive", "false_negative",
                     "true_negative", "precision", "recall"]
    scores = scores.merge(hour_scores[["model_name", "horizon_hours", *event_columns]],
                          on=["model_name", "horizon_hours"], validate="one_to_one")
    cases = hourly_cases(data, records, threshold, sensor_id=configuration["sensor_id"])
    start, end = [pd.Timestamp(value, tz="UTC") for value in SPLITS[split]]
    sensor = data.sensor_position(configuration["sensor_id"])
    in_split = (data.times >= start) & (data.times < end)
    observed = pd.Series(data.pm25[in_split, sensor], index=data.times[in_split])
    episodes = observed_episodes(observed, threshold)
    assessment = assess_episodes(episodes, cases)
    summary = event_summary(assessment, cases)
    for frame in (cases, episodes, assessment, summary):
        frame["split"] = split
        frame["sensor_id"] = configuration["sensor_id"]
        frame["timestamp_status"] = "provisional"
        frame["simulation"] = True
    boundaries = data.times[in_split & (data.times + pd.Timedelta(hours=6) >= end)]
    excluded_boundaries = pd.DataFrame({"forecast_origin": boundaries,
                                        "status_reason": "six_hour_target_outside_split"})
    tables = {"records": aligned, "scores": scores, "event_hours": cases,
              "episodes": episodes, "episode_assessment": assessment, "event_summary": summary,
              "excluded": aligned.loc[aligned.evaluation_status == "excluded"],
              "boundary_exclusions": excluded_boundaries,
              "missed_hours": cases.loc[cases.classification == "false_negative"],
              "false_alarm_hours": cases.loc[cases.classification == "false_positive"]}
    for name, table in tables.items():
        if name == "scores" and preserve_scores:
            original = pd.read_csv(output / "scores.csv", dtype={"sensor_id": str})
            pd.testing.assert_frame_equal(original.reset_index(drop=True), table.reset_index(drop=True),
                                           check_dtype=False, check_exact=False, rtol=1e-10, atol=1e-10)
            continue
        table.to_csv(output / f"{name}.csv", index=False)
    from .visualization import save_forecast_figures
    save_forecast_figures(aligned, scores, summary, output)


def _daily_scores(records):
    """Score common complete target and prediction pairs."""
    common = np.isfinite(records[["observed", "baseline_prediction", "model_prediction"]]).all(axis=1)
    records = records.copy()
    records["evaluation_status"] = np.where(common, "eligible", "excluded")
    records["status_reason"] = np.where(~np.isfinite(records.observed), "incomplete_target_day",
        np.where(~np.isfinite(records.baseline_prediction), "incomplete_previous_day",
                 np.where(~np.isfinite(records.model_prediction), "missing_prediction", "")))
    scores = []
    actual = records.loc[common, "observed"]
    for name, column in (("previous_day_mean", "baseline_prediction"), ("tree_next_day_mean", "model_prediction")):
        prediction = records.loc[common, column]
        scores.append({"model_name": name, "candidate_count": len(records),
                       "paired_count": int(common.sum()), "excluded_count": int((~common).sum()),
                       "mae": mean_absolute_error(actual, prediction) if len(actual) else np.nan,
                       "rmse": root_mean_squared_error(actual, prediction) if len(actual) else np.nan,
                       "units": "ug/m3", "timestamp_status": "provisional"})
    return records, pd.DataFrame(scores)


def run_next_day_study(data: ForecastData, output_folder: Path, *, sensor_id="147831", threads=4) -> dict:
    """Select iterations on validation; test without refitting."""
    inputs, labels = next_day_inputs(data)
    flattened = inputs.reshape(-1, inputs.shape[-1])
    splits = {}
    for split, (start, end) in SPLITS.items():
        start, end = pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
        splits[split] = (labels.forecast_origin.ge(start) & labels.forecast_origin.lt(end)
                         & labels.target_window_start_utc.ge(start)
                         & labels.target_window_end_utc.le(end))
    train = splits["train"] & np.isfinite(labels.observed)
    if not train.any():
        raise ValueError("No complete training days for next-day means")
    validation = splits["validation"] & labels.sensor_id.eq(sensor_id)
    if not validation.any():
        raise ValueError("No validation days for selected sensor")
    models, candidates = {}, []
    with threadpool_limits(limits=threads):
        for iterations in (50, 100):
            model = HistGradientBoostingRegressor(max_iter=iterations, learning_rate=.05,
                l2_regularization=1., early_stopping=False, random_state=42)
            model.fit(flattened[train], labels.loc[train, "observed"])
            models[iterations] = model
            records = labels.loc[validation].copy()
            records["model_prediction"] = model.predict(flattened[validation])
            _, scores = _daily_scores(records)
            candidates.append({"max_iter": iterations,
                               "validation_mae": float(scores.loc[scores.model_name == "tree_next_day_mean", "mae"].iloc[0])})
        if not all(np.isfinite(row["validation_mae"]) for row in candidates):
            raise ValueError("Cannot select next-day settings without matched validation pairs")
        selected = min(candidates, key=lambda row: (row["validation_mae"], row["max_iter"]))["max_iter"]
        output_folder = Path(output_folder)
        output_folder.mkdir(parents=True, exist_ok=True)
        configuration = {"target": "next_day_mean", "sensor_id": sensor_id, "splits": SPLITS,
            "issuance": "23:00 fixed UTC-08 after current observation", "expected_hours": 24,
            "selection_rule": "lowest validation MAE; tie prefers fewer iterations",
            "candidates": candidates, "selected_max_iter": selected, "training_pairs": int(train.sum()),
            "feature_names": labels.attrs["feature_names"], "random_state": 42,
            "timestamp_status": "provisional", "simulation": True, "refit_on_validation": False}
        # Write the selection before generating any test predictions.
        config_path = output_folder / "configuration.json"
        serialized = json.dumps(configuration, indent=2) + "\n"
        if config_path.exists() and config_path.read_text() != serialized:
            raise ValueError("Next-day validation selection changed; use a new experiment directory")
        if not config_path.exists():
            config_path.write_text(serialized)
        results = {}
        for split in ("validation", "test"):
            mask = splits[split] & labels.sensor_id.eq(sensor_id)
            records = labels.loc[mask].copy()
            records["model_prediction"] = models[selected].predict(flattened[mask])
            records, scores = _daily_scores(records)
            records["split"], scores["split"] = split, split
            records.to_csv(output_folder / f"{split}_records.csv", index=False)
            scores.to_csv(output_folder / f"{split}_scores.csv", index=False)
            results[split] = {"records": records, "scores": scores}
    return results


def run_study(args):
    """Fit validation models or reuse frozen test models."""
    output = args.output or FOLDER / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    # Existing result directories are never overwritten by a rerun.
    output.mkdir(parents=True, exist_ok=False)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", handlers=[
        logging.StreamHandler(), logging.FileHandler(output / "run.log"),
    ])
    TIMINGS.clear()
    configuration = {name: str(value) if isinstance(value, Path) else value for name, value in vars(args).items()}
    configuration.update(splits=SPLITS, timestamp_status="provisional", correction_status="uncorrected",
                         mode="integration_check" if args.quick else "experiment",
                         python=platform.python_version(), platform=platform.platform())
    configuration["experiment_hashes"] = experiment_hashes()
    configuration["packages"] = _model_package_versions()
    for name in ("torch", "chronos-forecasting", "transformers"):
        try:
            configuration["packages"][name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            configuration["packages"][name] = "not installed"
    (output / "configuration.json").write_text(json.dumps(configuration, indent=2))
    records = []
    try:
        frozen = None
        if args.split == "test":
            frozen = validate_frozen_selection(args)
            fitted_folder = PROJECT_ROOT / frozen["validation_folder"]
            configuration["frozen_selection"] = frozen
            (output / "configuration.json").write_text(json.dumps(configuration, indent=2))
        np.random.seed(args.seed)
        data = load_data(args.data_folder)
        sensor = data.sensor_position(args.sensor_id)
        context = max(25, args.graph_context if "graph" in args.models else 1,
                      args.chronos_context if "chronos" in args.models else 1)
        origins = positions(data, args.split, context=context,
                            limit=args.max_origins, stride=args.stride)
        pd.Series(data.times[origins], name="forecast_origin").to_csv(output / "origins.csv", index=False)
        logging.info("Loaded %s sensors; evaluating %s on %s %s origins",
                     len(data.sensor_ids), args.sensor_id, len(origins), args.split)
        if "graph" in args.models or "chronos" in args.models:
            import torch
            torch.set_num_threads(args.threads)
            torch.manual_seed(args.seed)
        for name in args.models:
            timing_start = len(TIMINGS)
            if name in DEFAULT_MODELS:
                classes = {"tree": GlobalGradientBoosting, "ridge": RidgeForecaster,
                           "forest": RandomForestForecaster}
                settings = {"variant": args.variant, "random_state": args.seed}
                if name == "tree":
                    settings["max_iter"] = args.tree_iterations
                elif name == "ridge":
                    settings["alpha"] = args.ridge_alpha
                else:
                    settings.update(n_estimators=args.forest_trees, max_depth=args.forest_depth,
                        min_samples_leaf=args.forest_min_leaf, max_samples=args.forest_max_samples,
                        n_jobs=args.threads)
                model = (classes[name].load(fitted_folder / f"{name}.joblib") if frozen else
                         classes[name](**settings))
                with threadpool_limits(limits=args.threads):
                    if frozen:
                        predicted = model.predict(data, origins, sensor_id=args.sensor_id)
                    else:
                        predicted = model.fit_predict(data, origins, sensor_id=args.sensor_id,
                                                  train_limit=args.max_train_origins,
                                                  checkpoint=output / f"{name}.joblib")
                label = {"tree": "hist_gradient_boosting", "ridge": "ridge", "forest": "random_forest"}[name]
                model_name = f"{label}_{args.variant}"
                if name == "ridge":
                    model.coefficients().to_csv(output / "ridge_coefficients.csv", index=False)
                (output / f"{name}_details.json").write_text(json.dumps({
                    "training_counts": model.training_counts, "feature_names": model.feature_names,
                }, indent=2))
            elif name == "chronos":
                from optional.neural_models import ChronosForecaster
                model = ChronosForecaster(context=args.chronos_context, device=args.device,
                                          use_covariates=not args.chronos_no_covariates).load()
                predicted = model.predict(data, origins, sensor_id=args.sensor_id)
                model_name = "chronos_2_zero_shot_p50"
                (output / "chronos_revision.json").write_text(json.dumps(model.revision, indent=2))
            elif name == "graph":
                from optional.neural_models import GraphForecaster
                model = (GraphForecaster.load(fitted_folder / "graph.pt", device=args.device) if frozen else
                         GraphForecaster(context=args.graph_context, epochs=args.graph_epochs,
                                         hidden_channels=args.graph_channels, device=args.device,
                                         random_state=args.seed))
                if not frozen:
                    model.fit(data, sensor_id=args.sensor_id, train_limit=args.max_train_origins,
                          validation_limit=args.max_origins, checkpoint=output / "graph.pt")
                predicted = model.predict(data, origins, sensor_id=args.sensor_id)
                pd.DataFrame(model.history).to_csv(output / "graph_training.csv", index=False)
                model_name = "graph_wavenet"
            for entry in TIMINGS[timing_start:]:
                entry["model"] = name
            frame = prediction_records(data, origins, predicted, model_name,
                                       split=args.split, sensor_id=args.sensor_id)
            frame.to_csv(output / f"{name}_predictions.csv", index=False)
            records.append(frame)
            del model
        combined = pd.concat(records, ignore_index=True)
        combined.to_csv(output / "predictions.csv", index=False)
        start, end = [pd.Timestamp(value, tz="UTC") for value in SPLITS["train"]]
        training = data.pm25[(data.times >= start) & (data.times < end), sensor]
        threshold = float(pd.Series(training).dropna().quantile(0.9, interpolation="linear"))
        if frozen and threshold != frozen["event_threshold"]:
            raise ValueError("Event threshold changed after validation selection")
        scores = summarize(combined, threshold)
        scores.to_csv(output / "scores.csv", index=False)
        print(scores[["model_name", "horizon_hours", "paired_count", "mae", "rmse"]].to_string(index=False))
        print(f"Saved results to {output}")
        save_study_report(data, combined, output, threshold, configuration)
        (output / "status.json").write_text(json.dumps({"status": "success", "mode": configuration["mode"]}))
    except Exception as error:
        (output / "status.json").write_text(json.dumps({"status": "failed", "error_type": type(error).__name__,
                                                       "error": str(error)}, indent=2))
        logging.exception("Experiment failed; completed outputs remain in %s", output)
        raise
    finally:
        (output / "timing.json").write_text(json.dumps(TIMINGS, indent=2))


def run_week3_workflow(dataset, project_root: Path, *, include_test: bool = False) -> dict:
    """Validate and replay; include_test=True enables freezing and final testing."""
    root = Path(project_root)
    validation, test = [root / "outputs" / f"week3_compact_{split}" for split in ("validation", "test")]
    selection_path = root / "outputs/week3_compact_selection.json"
    reused = (validation / "status.json").exists()
    runs = [(validation, "validation")] + ([(test, "test")] if include_test else [])
    for folder, split in runs:
        if split == "test" and not selection_path.exists():
            freeze_selection(validation, selection_path)
        status_path = folder / "status.json"
        if not status_path.exists():
            subprocess.run([sys.executable, str(root / "code/run_study.py"),
                            "--split", split, "--output", str(folder),
                            "--selection", str(selection_path)], cwd=root, check=True)
        if json.loads(status_path.read_text())["status"] != "success":
            raise ValueError(f"Incomplete study in {folder}; inspect its run.log and use a new output directory")
    frozen = None
    if include_test:
        settings = json.loads(selection_path.read_text())["settings"]
        frozen = validate_frozen_selection(SimpleNamespace(**settings, selection=selection_path))
    data = load_data(dataset=dataset)
    result = {"selection": frozen, "reused_fitted_artifacts": reused}
    model_packages = _model_package_versions()
    for folder, split in runs:
        records = pd.read_csv(folder / "predictions.csv", dtype={"sensor_id": str},
                               parse_dates=["forecast_origin", "target_time"])
        configuration = json.loads((folder / "configuration.json").read_text())
        if (configuration["split"] != split or configuration["sensor_id"] != "147831"
                or configuration["models"] != ["ridge", "forest", "tree"]):
            raise ValueError("Saved study has incompatible split or sensor")
        if (_portable_hashes(configuration.get("experiment_hashes", {})) != experiment_hashes()
                or any(configuration.get("packages", {}).get(name) != version
                       for name, version in model_packages.items())):
            raise ValueError(f"Saved study is stale; move {folder} aside and rerun")
        threshold = float(pd.read_csv(folder / "scores.csv").event_threshold.iloc[0])
        save_study_report(data, records, folder, threshold, configuration,
                           preserve_scores=True)
        result["event_threshold"] = threshold
        result[split] = {name: pd.read_csv(folder / f"{name}.csv") for name in ("scores", "event_summary")}
    replay_start = pd.Timestamp("2022-11-01" if include_test else "2022-09-01", tz="UTC")
    with threadpool_limits(limits=4):
        model = GlobalGradientBoosting.load(validation / "tree.joblib")
        replay = pd.DataFrame(replay_forecasts(data, model,
            start=replay_start, end=replay_start + pd.Timedelta(days=2),
            context_hours=25, model_name="hist_gradient_boosting_neighbors"))
    batch = pd.read_csv((test if include_test else validation) / "tree_predictions.csv", dtype={"sensor_id": str},
                         parse_dates=["forecast_origin", "target_time"])
    keys = ["sensor_id", "forecast_origin", "target_time", "horizon_hours"]
    matched = replay.merge(batch[keys + ["model_prediction"]], on=keys, validate="one_to_one",
                            how="left", suffixes=("_replay", "_batch"))
    if len(matched) != 96 or not matched.model_prediction_batch.notna().all():
        raise ValueError("Replay must match all 48 hourly batch origins at both horizons")
    np.testing.assert_allclose(matched.model_prediction_replay, matched.model_prediction_batch,
                               rtol=1e-10, atol=1e-10)
    write_table(replay, root / "outputs/week3_compact_replay.csv", index=False)
    result["replay"] = replay
    if include_test:
        result["next_day"] = run_next_day_study(data, root / "outputs/week3_compact_next_day")
    return result
