"""Test model contracts, causal preprocessing and frozen validation."""

from copy import deepcopy
import json

import numpy as np
import pandas as pd
import pytest
from threadpoolctl import threadpool_limits

from airquality.model_data import (SPLITS, TIMINGS, nearest_neighbors, positions,
                                    prediction_records, summarize, timed, tree_features)
from airquality.models import GlobalGradientBoosting, RandomForestForecaster, RidgeForecaster
from run_study import parse_args


@pytest.mark.parametrize("split", ["train", "validation", "test"])
@pytest.mark.parametrize("horizon", [1, 6])
def test_origin_and_target_stay_inside_split(data, split, horizon):
    """Keep both issuance time and forecast target inside the selected split."""
    origins = positions(data, split, horizon=horizon)
    start, end = [pd.Timestamp(value, tz="UTC") for value in SPLITS[split]]
    assert (data.times[origins] >= start).all()
    assert (data.times[origins + horizon] < end).all()
    assert not set(origins) & set(positions(data, "test" if split != "test" else "train"))


def test_boundary_target_is_purged(data):
    """Exclude origins whose target reaches the next split."""
    origins = positions(data, "train", horizon=6)
    assert data.times[origins[-1]] == pd.Timestamp("2022-08-31 17:00", tz="UTC")


def test_causal_tree_features_and_exact_lags(data):
    """Check lag indexing and invariance to changes after the origin."""
    origin = 40
    original, names = tree_features(data, neighbor_count=2)
    changed = deepcopy(data)
    changed.pm25[origin + 1:] = 9999
    changed.environment[origin + 1:] = -999
    other, _ = tree_features(changed, neighbor_count=2)
    np.testing.assert_allclose(original[:origin + 1], other[:origin + 1], equal_nan=True)
    np.testing.assert_equal(original[origin, :, names.index("pm25_lag_6h")], data.pm25[origin - 6])
    neighbors = nearest_neighbors(data, 2)
    assert all(sensor not in row for sensor, row in enumerate(neighbors))
    assert list(neighbors[0]) == [1, 2]


def test_missing_neighbor_and_window_are_not_filled(data):
    """Leave incomplete histories and absent neighbor readings unavailable."""
    data.pm25[39, 0] = np.nan
    data.pm25[40, 1:] = np.nan
    features, names = tree_features(data, neighbor_count=2)
    assert np.isnan(features[40, 0, names.index("pm25_mean_6h")])
    assert np.isnan(features[40, 0, names.index("neighbor_mean")])
    assert features[40, 0, names.index("neighbor_valid_count")] == 0


def test_tree_fit_ignores_heldout_labels_and_saves_models(data, tmp_path):
    """Change held-out labels and verify that fitted tree predictions stay fixed."""
    origins = positions(data, "validation", limit=3)
    model = GlobalGradientBoosting(max_iter=3)
    result = model.fit_predict(data, origins, train_limit=24, checkpoint=tmp_path / "tree.joblib")
    assert result.shape == (3, 2) and np.isfinite(result).all()
    assert (tmp_path / "tree.joblib").is_file()
    restored = GlobalGradientBoosting.load(tmp_path / "tree.joblib")
    np.testing.assert_equal(restored.predict(data, origins), result)
    original_features, _ = tree_features(data)
    changed = deepcopy(data)
    changed.pm25[changed.times >= "2022-09-01"] += 1000
    other = GlobalGradientBoosting(max_iter=3)
    other.fit_predict(changed, origins, train_limit=24)
    for horizon in (1, 6):
        fixed_inputs = original_features[origins, 0]
        np.testing.assert_equal(model.models[horizon].predict(fixed_inputs),
                                other.models[horizon].predict(fixed_inputs))


def test_predictions_preserve_target_times_and_common_scoring_mask(data):
    """Keep horizon-specific target times and score on common valid pairs."""
    origins = positions(data, "validation", limit=3)
    actual = np.column_stack([data.pm25[origins + horizon, 0] for horizon in (1, 6)])
    first = prediction_records(data, origins, actual + 1, "first", split="validation")
    second_values = actual + 2
    second_values[0, 0] = np.nan
    second = prediction_records(data, origins, second_values, "second", split="validation")
    assert (first.target_time - first.forecast_origin == pd.to_timedelta(first.horizon_hours, unit="h")).all()
    scores = summarize(pd.concat([first, second]), threshold=12)
    assert set(scores.loc[scores.horizon_hours == 1, "paired_count"]) == {2}
    assert set(scores.loc[scores.horizon_hours == 6, "paired_count"]) == {3}
    assert scores.loc[scores.model_name == "first", "mae"].tolist() == pytest.approx([1, 1])
    assert scores.loc[scores.model_name == "second", "rmse"].tolist() == pytest.approx([2, 2])
    with pytest.raises(ValueError, match="Duplicate"):
        summarize(pd.concat([first, first]), 12)


def test_timer_preserves_exception_and_records_failure():
    """Record a failed call while propagating its original exception."""
    original = RuntimeError("training failed")
    @timed
    def fail():
        """Raise the original exception to exercise failure logging."""
        raise original
    with pytest.raises(RuntimeError) as caught:
        fail()
    assert caught.value is original
    assert TIMINGS[-1]["status"] == "failed" and TIMINGS[-1]["seconds"] >= 0


def test_invalid_grid_and_empty_origins_fail_clearly(data):
    """Reject an invalid time grid or empty forecast schedule."""
    changed = deepcopy(data)
    changed.times = changed.times + pd.Timedelta(minutes=1)
    with pytest.raises(ValueError, match="hourly boundaries"):
        changed.__post_init__()
    with pytest.raises(ValueError, match="positive"):
        positions(data, "validation", limit=0)


def local_model(name, variant="neighbors"):
    """Construct the requested local estimator for a contract test."""
    if name == "ridge":
        return RidgeForecaster(variant=variant, alpha=2.0)
    return RandomForestForecaster(variant=variant, n_estimators=4, max_depth=4,
                                  min_samples_leaf=2, max_samples=0.8, n_jobs=1)


@pytest.mark.parametrize("name", ["ridge", "forest"])
@pytest.mark.parametrize("variant", ["single", "global", "neighbors"])
def test_local_models_ignore_heldout_training_labels_and_roundtrip(data, tmp_path, name, variant):
    """Check holdout independence and checkpoint reloads for local estimators."""
    origins = positions(data, "validation", limit=3)
    # Exercise missing and entirely missing training columns without dropping features.
    data.environment[:, :, 2] = np.nan
    data.pm25[35, 1] = np.nan
    model = local_model(name, variant)
    checkpoint = tmp_path / f"{name}.joblib"
    with threadpool_limits(limits=2):
        prediction = model.fit_predict(data, origins, train_limit=24, checkpoint=checkpoint)
        assert prediction.shape == (3, 2) and np.isfinite(prediction).all()
        restored = type(model).load(checkpoint)
        np.testing.assert_allclose(restored.predict(data, origins), prediction)
        assert restored.parameters() == model.parameters()
        changed = deepcopy(data)
        changed.pm25[changed.times >= "2022-09-01"] += 10000
        changed.environment[changed.times >= "2022-09-01", :, :2] += 999
        other = local_model(name, variant)
        other.fit_predict(changed, origins, train_limit=24)
        fixed, _ = tree_features(data, use_neighbors=variant == "neighbors")
        for horizon in (1, 6):
            np.testing.assert_allclose(model.models[horizon].predict(fixed[origins, 0]),
                                       other.models[horizon].predict(fixed[origins, 0]))
            np.testing.assert_allclose(model.models[horizon][0].statistics_,
                                       other.models[horizon][0].statistics_)
        # Future observations cannot affect the earlier prediction itself.
        changed = deepcopy(data)
        changed.pm25[origins[0] + 1:] = 99999
        changed.environment[origins[0] + 1:] = -99999
        np.testing.assert_allclose(model.predict(changed, origins[:1]), prediction[:1])
    assert model.training_counts[6] <= model.training_counts[1]
    if name == "ridge":
        coefficients = model.coefficients()
        assert len(coefficients) == 2 * len(model.feature_names)
        assert np.isfinite(coefficients.standardized_coefficient).all()


def test_default_cli_is_local_validation_and_rejects_unfrozen_test(monkeypatch, tmp_path):
    """Default to local validation and require a frozen selection for testing."""
    monkeypatch.setattr("sys.argv", ["run_study.py"])
    args = parse_args()
    assert args.models == ["ridge", "forest", "tree"] and args.split == "validation"
    monkeypatch.setattr("sys.argv", ["run_study.py", "--split", "test", "--selection", str(tmp_path / "missing.json")])
    with pytest.raises(FileNotFoundError):
        parse_args()


@pytest.mark.parametrize("option,value", [("--ridge-alpha", "nan"), ("--ridge-alpha", "0"),
    ("--forest-max-samples", "1.1"), ("--forest-trees", "0")])
def test_bad_local_cli_settings_fail(monkeypatch, option, value):
    """Reject invalid local-model command-line settings."""
    monkeypatch.setattr("sys.argv", ["run_study.py", option, value])
    with pytest.raises(SystemExit):
        parse_args()


def test_notebook_workflow_defaults_to_validation_without_freeze_or_test(data, tmp_path, monkeypatch):
    """Exercise the default notebook path with validation and replay only."""
    import airquality.study as workflow
    from airquality.study import experiment_hashes
    invoked = []

    def forbidden(*args, **kwargs):
        """Fail if validation enters the freeze or next-day path."""
        raise AssertionError("Validation-only workflow must not freeze or run daily testing")

    def run_validation(command, **kwargs):
        """Capture the requested split and inspect the validation command."""
        invoked.append(command)
        assert command[command.index("--split") + 1] == "validation"
        folder = tmp_path / "outputs/week3_compact_validation"
        folder.mkdir(parents=True)
        origins = positions(data, "validation")
        with threadpool_limits(limits=2):
            model = GlobalGradientBoosting(max_iter=2)
            predictions = model.fit_predict(data, origins, train_limit=24, checkpoint=folder / "tree.joblib")
        records = prediction_records(data, origins, predictions, "hist_gradient_boosting_neighbors", split="validation")
        records.to_csv(folder / "predictions.csv", index=False)
        records.to_csv(folder / "tree_predictions.csv", index=False)
        summarize(records, 12).to_csv(folder / "scores.csv", index=False)
        pd.DataFrame({"example": [1]}).to_csv(folder / "event_summary.csv", index=False)
        (folder / "configuration.json").write_text(json.dumps({"split": "validation", "sensor_id": "147831",
            "models": ["ridge", "forest", "tree"], "experiment_hashes": experiment_hashes(),
            "packages": workflow._model_package_versions()}))
        (folder / "status.json").write_text('{"status": "success"}')

    monkeypatch.setattr(workflow.subprocess, "run", run_validation)
    monkeypatch.setattr(workflow, "load_data", lambda **kwargs: data)
    monkeypatch.setattr(workflow, "save_study_report", lambda *args, **kwargs: None)
    monkeypatch.setattr(workflow, "freeze_selection", forbidden)
    monkeypatch.setattr(workflow, "run_next_day_study", forbidden)
    result = workflow.run_week3_workflow(None, tmp_path)
    assert len(invoked) == 1 and result["selection"] is None
    assert "test" not in result and "next_day" not in result
    assert len(result["replay"]) == 96
    assert not (tmp_path / "outputs/week3_compact_selection.json").exists()
    assert not (tmp_path / "outputs/week3_compact_test").exists()


def test_local_freeze_and_test_gate_use_all_three_checkpoints(tmp_path, monkeypatch):
    """Tie a selection to portable checkpoint paths and installed packages."""
    import airquality.study as artifacts
    monkeypatch.setattr(artifacts, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(artifacts, "experiment_hashes", lambda: {"code/model.py": "original"})
    packages = {"scipy": "1.0", "joblib": "2.0"}
    monkeypatch.setattr(artifacts, "_model_package_versions", lambda: packages)
    monkeypatch.setattr("sys.argv", ["run_study.py"])
    args = parse_args()
    folder = tmp_path / "outputs/validation"
    folder.mkdir(parents=True)
    config = {name: str(value) if hasattr(value, "__fspath__") else value
              for name, value in vars(args).items()}
    config["experiment_hashes"] = {"code\\model.py": "original"}
    config["packages"] = packages.copy()
    (folder / "configuration.json").write_text(json.dumps(config))
    (folder / "status.json").write_text('{"status": "success"}')
    rows = [{"model_name": model, "horizon_hours": horizon, "paired_count": 10,
             "mae": error, "event_threshold": 12.0}
            for model, error in (("persistence", 0.9), ("ridge_neighbors", 1.0),
                ("random_forest_neighbors", 1.5), ("hist_gradient_boosting_neighbors", 2.0))
            for horizon in (1, 6)]
    pd.DataFrame(rows).to_csv(folder / "scores.csv", index=False)
    for name in ("ridge", "forest", "tree"):
        (folder / f"{name}.joblib").write_bytes(b"synthetic checkpoint")
    path = tmp_path / "selection.json"
    frozen = artifacts.freeze_selection(folder, path)
    assert frozen["selected_model"] == "ridge_neighbors"
    assert frozen["experiment_hashes"] == {"code/model.py": "original"}
    assert frozen["validation_folder"] == "outputs/validation"
    assert set(frozen["checkpoint_hashes"]) == {
        f"outputs/validation/{name}.joblib" for name in ("ridge", "forest", "tree")
    }
    assert frozen["packages"] == packages
    assert "previously evaluated" in frozen["prior_holdout_exposure"]
    args.selection = path
    assert artifacts.validate_frozen_selection(args) == json.loads(json.dumps(frozen))
    with pytest.raises(FileExistsError):
        artifacts.freeze_selection(folder, path)

    windows_selection = {**frozen, "validation_folder": "outputs\\validation"}
    for field in ("experiment_hashes", "checkpoint_hashes"):
        windows_selection[field] = {name.replace("/", "\\"): digest for name, digest in frozen[field].items()}
    path.write_text(json.dumps(windows_selection))
    assert artifacts.validate_frozen_selection(args)["validation_folder"] == "outputs/validation"

    packages["scipy"] = "1.1"
    with pytest.raises(ValueError, match="package versions changed after selection"):
        artifacts.validate_frozen_selection(args)
    with pytest.raises(ValueError, match="package versions changed since validation"):
        artifacts.freeze_selection(folder, tmp_path / "new_selection.json")
    packages["scipy"] = "1.0"

    args.forest_trees += 1
    with pytest.raises(ValueError, match="forest_trees"):
        artifacts.validate_frozen_selection(args)
    args.forest_trees -= 1
    (folder / "forest.joblib").write_bytes(b"changed forest")
    with pytest.raises(ValueError, match="Fitted artifact changed"):
        artifacts.validate_frozen_selection(args)


def test_freeze_rejects_code_changed_since_validation(tmp_path, monkeypatch):
    """Reject a freeze when the code differs from the validation run."""
    import airquality.study as artifacts
    monkeypatch.setattr("sys.argv", ["run_study.py"])
    config = {name: str(value) if hasattr(value, "__fspath__") else value
              for name, value in vars(parse_args()).items()}
    config["experiment_hashes"] = {"model": "before"}
    (tmp_path / "configuration.json").write_text(json.dumps(config))
    (tmp_path / "status.json").write_text('{"status": "success"}')
    monkeypatch.setattr(artifacts, "experiment_hashes", lambda: {"model": "after"})
    with pytest.raises(ValueError, match="changed since validation"):
        artifacts.freeze_selection(tmp_path, tmp_path / "must_not_exist.json")
    assert not (tmp_path / "must_not_exist.json").exists()
