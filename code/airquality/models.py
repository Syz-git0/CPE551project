"""Local Ridge, RandomForest and gradient boosting forecasters."""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .model_data import ForecastData, HORIZONS, positions, timed, tree_features, validate_prediction_origins


class GlobalGradientBoosting:
    """Fit single-sensor, pooled or neighbor models."""

    def __init__(self, *, variant: str = "neighbors", max_iter: int = 100,
                 neighbor_count: int = 5, random_state: int = 42):
        """Set the tree and neighborhood options for each forecast horizon."""
        if variant not in {"single", "global", "neighbors"}:
            raise ValueError("variant must be single, global or neighbors")
        self.variant = variant
        self.max_iter = max_iter
        self.neighbor_count = neighbor_count
        self.random_state = random_state
        self.models = {}

    @classmethod
    def load(cls, checkpoint: Path):
        """Restore fitted trees without retraining."""
        saved = joblib.load(checkpoint)
        model = cls(**saved.get("parameters", {"variant": saved["variant"],
                    "neighbor_count": saved.get("neighbor_count", 5)}))
        model.models, model.feature_names = saved["models"], saved["features"]
        model.sensor_ids = saved["sensor_ids"]
        model.training_counts = saved["training_counts"]
        return model

    def parameters(self) -> dict:
        """Record constructor settings alongside fitted estimators."""
        return {"variant": self.variant, "max_iter": self.max_iter,
                "neighbor_count": self.neighbor_count, "random_state": self.random_state}

    def make_estimator(self):
        """Use fixed iterations without random validation."""
        return HistGradientBoostingRegressor(
            max_iter=self.max_iter, max_leaf_nodes=31, min_samples_leaf=20,
            learning_rate=0.05, l2_regularization=1.0, early_stopping=False,
            random_state=self.random_state,
        )

    @timed
    def predict(self, data: ForecastData, origins: np.ndarray, *, sensor_id: str = "147831"):
        """Predict with the fitted sensor/feature schema."""
        origins = validate_prediction_origins(data, origins)
        if data.sensor_ids != self.sensor_ids:
            raise ValueError("Tree sensor order differs from training")
        features, names = tree_features(data, use_neighbors=self.variant == "neighbors",
                                       neighbor_count=self.neighbor_count)
        if names != self.feature_names:
            raise ValueError("Tree features differ from training")
        selected = features[origins, data.sensor_position(sensor_id)]
        return np.column_stack([self.models[horizon].predict(selected) for horizon in HORIZONS])

    @timed
    def fit_predict(self, data: ForecastData, evaluation_origins: np.ndarray, *,
                    sensor_id: str = "147831", train_limit: int | None = None,
                    checkpoint: Path | None = None) -> np.ndarray:
        """Train on training labels; return HORIZONS-ordered predictions."""
        evaluation_origins = validate_prediction_origins(data, evaluation_origins)
        features, self.feature_names = tree_features(
            data, use_neighbors=self.variant == "neighbors", neighbor_count=self.neighbor_count,
        )
        sensor = data.sensor_position(sensor_id)
        self.sensor_ids = data.sensor_ids.copy()
        training_sensors = [sensor] if self.variant == "single" else np.arange(len(data.sensor_ids))
        output = np.full((len(evaluation_origins), len(HORIZONS)), np.nan)
        self.training_counts = {}
        for column, horizon in enumerate(HORIZONS):
            origins = positions(data, "train", horizon=horizon, limit=train_limit)
            inputs = features[origins][:, training_sensors].reshape(-1, features.shape[-1])
            targets = data.pm25[origins + horizon][:, training_sensors].reshape(-1)
            valid = np.isfinite(targets)
            if not valid.any():
                raise ValueError("No valid training targets")
            model = self.make_estimator()
            model.fit(inputs[valid], targets[valid])
            output[:, column] = model.predict(features[evaluation_origins, sensor])
            self.models[horizon] = model
            self.training_counts[horizon] = int(valid.sum())
        if checkpoint is not None:
            joblib.dump({"parameters": self.parameters(), "models": self.models, "features": self.feature_names,
                         "sensor_ids": data.sensor_ids, "variant": self.variant,
                         "neighbor_count": self.neighbor_count,
                         "training_counts": self.training_counts}, checkpoint)
        return output


class RidgeForecaster(GlobalGradientBoosting):
    """Standardized Ridge models for each horizon."""

    def __init__(self, *, variant="neighbors", alpha=1.0, neighbor_count=5, random_state=42):
        """Configure Ridge regularization and neighborhood features."""
        super().__init__(variant=variant, neighbor_count=neighbor_count, random_state=random_state)
        if not np.isfinite(alpha) or alpha <= 0:
            raise ValueError("alpha must be finite and positive")
        self.alpha = alpha

    def parameters(self) -> dict:
        """Return the settings needed to reconstruct this Ridge forecaster."""
        return {"variant": self.variant, "alpha": self.alpha,
                "neighbor_count": self.neighbor_count, "random_state": self.random_state}

    def make_estimator(self):
        """Build the median imputer, scaler and Ridge regression pipeline."""
        return make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
                             StandardScaler(), Ridge(alpha=self.alpha, solver="lsqr", tol=1e-6))

    def coefficients(self) -> pd.DataFrame:
        """Return standardized coefficients, not causal effects."""
        return pd.DataFrame([
            {"horizon_hours": horizon, "feature": name, "standardized_coefficient": float(value)}
            for horizon, model in self.models.items()
            for name, value in zip(self.feature_names, model[-1].coef_)
        ])


class RandomForestForecaster(GlobalGradientBoosting):
    """Bootstrap forests trained on pooled sensor-hours."""

    def __init__(self, *, variant="neighbors", n_estimators=100, max_depth=16,
                 min_samples_leaf=20, max_samples=0.25, n_jobs=4,
                 neighbor_count=5, random_state=42):
        """Configure forest sampling, tree depth and neighborhood features."""
        super().__init__(variant=variant, neighbor_count=neighbor_count, random_state=random_state)
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.max_samples = max_samples
        self.n_jobs = n_jobs

    def parameters(self) -> dict:
        """Return the settings needed to reconstruct this forest."""
        return {name: getattr(self, name) for name in (
            "variant", "n_estimators", "max_depth", "min_samples_leaf", "max_samples",
            "n_jobs", "neighbor_count", "random_state")}

    def make_estimator(self):
        """Build a median imputer followed by the configured random forest."""
        return make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
            RandomForestRegressor(n_estimators=self.n_estimators, max_depth=self.max_depth,
                min_samples_leaf=self.min_samples_leaf, max_samples=self.max_samples,
                max_features=1.0, bootstrap=True, n_jobs=self.n_jobs, random_state=self.random_state))
