"""Optional Chronos-2 and Graph WaveNet experiments; PyTorch is required."""

from copy import deepcopy
import json
import logging
import os
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader, Dataset

from airquality.model_data import (ForecastData, HORIZONS, SPLITS, nearest_neighbors,
                                   positions, timed, validate_prediction_origins)

LOCAL_FOLDER = Path(__file__).resolve().parents[2] / "outputs"
os.environ.setdefault("HF_HOME", str(LOCAL_FOLDER / ".cache/huggingface"))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")


def context_inputs(data: ForecastData, origins: np.ndarray, *, sensor_id: str,
                   context: int = 256, use_covariates: bool = True,
                   neighbor_count: int = 5) -> list[dict]:
    """Build one past-only task per origin."""
    origins = validate_prediction_origins(data, origins, context=context)
    sensor = data.sensor_position(sensor_id)
    neighbors = nearest_neighbors(data, neighbor_count)[sensor] if use_covariates else []
    tasks = []
    for origin in origins:
        if origin < context - 1:
            raise ValueError("Insufficient Chronos history")
        selected = slice(origin - context + 1, origin + 1)
        task = {"target": data.pm25[selected, sensor].copy()}
        if use_covariates:
            covariates = {
                name: data.environment[selected, sensor, channel].copy()
                for channel, name in enumerate(("humidity", "temperature", "pressure"))
            }
            for rank, neighbor in enumerate(neighbors):
                covariates[f"neighbor_{rank + 1}_pm25"] = data.pm25[selected, neighbor].copy()
            task["past_covariates"] = covariates
        tasks.append(task)
    return tasks


class ChronosForecaster:
    """Frozen Chronos-2 median forecasts."""

    def __init__(self, *, checkpoint: Path | None = None, context: int = 256,
                 batch_size: int = 32, device: str = "cpu", use_covariates: bool = True):
        """Configure the Chronos checkpoint, context length and inference device."""
        if context < 1 or batch_size < 1:
            raise ValueError("Chronos context and batch size must be positive")
        self.checkpoint = checkpoint or LOCAL_FOLDER / "checkpoints/chronos-2"
        self.context, self.batch_size, self.device = context, batch_size, device
        self.use_covariates = use_covariates

    @timed
    def load(self):
        """Load pinned local weights."""
        from chronos import Chronos2Pipeline
        if not (self.checkpoint / "config.json").is_file():
            raise FileNotFoundError("Download Chronos first: python code/run_study.py download")
        self.pipeline = Chronos2Pipeline.from_pretrained(
            str(self.checkpoint), device_map=self.device, local_files_only=True,
            trust_remote_code=False,
        )
        revision_file = self.checkpoint / "checkpoint_revision.json"
        self.revision = json.loads(revision_file.read_text()) if revision_file.exists() else {"revision": "unknown"}
        return self

    @timed
    def predict(self, data: ForecastData, origins: np.ndarray, *, sensor_id: str = "147831"):
        """Predict medians at steps one and six."""
        inputs = context_inputs(data, origins, sensor_id=sensor_id, context=self.context,
                                use_covariates=self.use_covariates)
        result = []
        # Do not cross-learn between tasks at different origins in the same batch:
        # Later histories contain future observations for earlier origins.
        for start in range(0, len(inputs), self.batch_size):
            quantiles, _ = self.pipeline.predict_quantiles(
                inputs[start:start + self.batch_size], prediction_length=6,
                quantile_levels=[0.5], context_length=self.context,
                batch_size=self.batch_size, cross_learning=False,
            )
            for forecast in quantiles:
                # Official shape: (target variates, forecast steps, quantile levels).
                result.append(forecast[0, [horizon - 1 for horizon in HORIZONS], 0].cpu().numpy())
        return np.stack(result)


class TemporalGraphBlock(nn.Module):
    """Preserve temporal length using left padding only."""

    def __init__(self, channels: int, dilation: int, dropout: float):
        """Build the dilated filter and gate for one temporal block."""
        super().__init__()
        self.dilation = dilation
        self.dropout = dropout
        self.filter = nn.Conv2d(channels, channels, (1, 2), dilation=(1, dilation))
        self.gate = nn.Conv2d(channels, channels, (1, 2), dilation=(1, dilation))
        self.diffusion = nn.Conv2d(channels * 3, channels, 1)
        self.skip = nn.Conv2d(channels, channels, 1)

    def forward(self, values, adjacency):
        """Apply causal filters and graph diffusion."""
        padded = F.pad(values, (self.dilation, 0, 0, 0))
        gated = torch.tanh(self.filter(padded)) * torch.sigmoid(self.gate(padded))
        one_hop = torch.einsum("bcnt,mn->bcmt", gated, adjacency)
        two_hop = torch.einsum("bcnt,mn->bcmt", one_hop, adjacency)
        spatial = self.diffusion(torch.cat([gated, one_hop, two_hop], dim=1))
        residual = values + F.dropout(spatial, p=self.dropout, training=self.training)
        return residual, self.skip(gated)


class GraphWaveNet(nn.Module):
    """Map (batch, channels, nodes, history) to (batch, 6, nodes)."""

    def __init__(self, node_count: int, input_channels: int = 8,
                 hidden_channels: int = 16, dropout: float = 0.1):
        """Initialize node embeddings and the graph forecasting layers."""
        super().__init__()
        embedding_size = min(10, node_count)
        self.node_left = nn.Parameter(torch.randn(node_count, embedding_size) * 0.1)
        self.node_right = nn.Parameter(torch.randn(embedding_size, node_count) * 0.1)
        self.input_projection = nn.Conv2d(input_channels, hidden_channels, 1)
        self.blocks = nn.ModuleList([
            TemporalGraphBlock(hidden_channels, dilation, dropout) for dilation in (1, 2, 4, 8)
        ])
        self.output_head = nn.Sequential(
            nn.ReLU(), nn.Conv2d(hidden_channels, hidden_channels, 1),
            nn.ReLU(), nn.Conv2d(hidden_channels, 6, 1),
        )

    def adjacency(self):
        """Return learned, row-normalized adjacency."""
        return torch.softmax(torch.relu(self.node_left @ self.node_right), dim=-1)

    def forward(self, inputs):
        """Apply causal filters and graph diffusion."""
        values = self.input_projection(inputs)
        adjacency = self.adjacency()
        skip_total = 0
        for block in self.blocks:
            values, skip = block(values, adjacency)
            skip_total = skip_total + skip
        # Learn changes from the latest concentration rather than an absolute level.
        return self.output_head(skip_total)[..., -1] + inputs[:, :1, :, -1]


class GraphWindows(Dataset):
    """Past inputs, future labels and validity masks."""

    def __init__(self, inputs, targets, origins, context: int):
        """Store the input histories, targets and eligible forecast origins."""
        self.inputs, self.targets = inputs, targets
        self.origins, self.context = origins, context

    def __len__(self):
        """Return the number of selected historical issuance positions."""
        return len(self.origins)

    def __getitem__(self, index):
        """Return history, six-step labels and masks."""
        origin = self.origins[index]
        history = self.inputs[origin - self.context + 1:origin + 1].transpose(2, 1, 0)
        future = self.targets[origin + 1:origin + 7]
        valid = np.isfinite(future)
        return (torch.from_numpy(history.copy()),
                torch.from_numpy(np.nan_to_num(future, nan=0).copy()),
                torch.from_numpy(valid.copy()))


def graph_inputs(data: ForecastData):
    """Scale training channels and add validity masks."""
    values = np.concatenate([data.pm25[:, :, None], data.environment], axis=-1)
    start, end = SPLITS["train"]
    training = (data.times >= start) & (data.times < end)
    selected = values[training]
    if not np.isfinite(selected[:, :, 0]).any():
        raise ValueError("No valid training concentrations")
    count = np.isfinite(selected).sum(axis=(0, 1))
    center = np.divide(np.nansum(selected, axis=(0, 1), dtype=np.float64), count,
                       out=np.zeros(4), where=count > 0)
    variance = np.divide(np.nansum((selected - center) ** 2, axis=(0, 1)), count,
                         out=np.ones(4), where=count > 0)
    scale = np.sqrt(variance)
    scale[scale < 1e-6] = 1.0
    normalized = (values - center) / scale
    masks = np.isfinite(values).astype(np.float32)
    inputs = np.concatenate([np.nan_to_num(normalized, nan=0), masks], axis=-1).astype(np.float32)
    targets = ((data.pm25 - center[0]) / scale[0]).astype(np.float32)
    return inputs, targets, center, scale


class GraphForecaster:
    """Train six-step forecasts; select epochs on validation."""

    def __init__(self, *, context: int = 24, epochs: int = 10, batch_size: int = 32,
                 hidden_channels: int = 16, device: str = "cpu", random_state: int = 42):
        """Configure graph training and the length of each input history."""
        if context < 1 or epochs < 1 or batch_size < 1 or hidden_channels < 1:
            raise ValueError("Graph context, epochs, batch size and channels must be positive")
        self.context, self.epochs, self.batch_size = context, epochs, batch_size
        self.hidden_channels, self.device = hidden_channels, device
        self.random_state = random_state

    @classmethod
    def load(cls, checkpoint: Path, *, device: str = "cpu"):
        """Restore the selected epoch and training-fitted normalization."""
        saved = torch.load(checkpoint, map_location=device, weights_only=True)
        forecaster = cls(context=saved["context"], hidden_channels=saved["hidden_channels"], device=device)
        forecaster.center, forecaster.scale = np.array(saved["center"]), np.array(saved["scale"])
        forecaster.sensor_ids, forecaster.history = saved["sensor_ids"], saved["history"]
        forecaster.model = GraphWaveNet(len(forecaster.sensor_ids), hidden_channels=forecaster.hidden_channels).to(device)
        forecaster.model.load_state_dict(saved["state_dict"])
        forecaster.model.eval()
        return forecaster

    @timed
    def fit(self, data: ForecastData, *, sensor_id: str = "147831",
            train_limit: int | None = None, validation_limit: int | None = None,
            checkpoint: Path | None = None):
        """Keep the epoch with lowest validation MSE."""
        torch.manual_seed(self.random_state)
        inputs, targets, self.center, self.scale = graph_inputs(data)
        train_origins = positions(data, "train", context=self.context, limit=train_limit)
        validation_origins = positions(data, "validation", context=self.context, limit=validation_limit)
        training = GraphWindows(inputs, targets, train_origins, self.context)
        validation = GraphWindows(inputs, targets, validation_origins, self.context)
        generator = torch.Generator().manual_seed(self.random_state)
        loader = DataLoader(training, batch_size=self.batch_size, shuffle=True, generator=generator)
        validation_loader = DataLoader(validation, batch_size=self.batch_size)
        self.model = GraphWaveNet(len(data.sensor_ids), hidden_channels=self.hidden_channels).to(self.device)
        optimizer = torch.optim.Adam(self.model.parameters(), lr=0.001, weight_decay=0.0001)
        sensor = data.sensor_position(sensor_id)
        best_loss, best_state = float("inf"), None
        self.history = []
        for epoch in range(self.epochs):
            self.model.train()
            total_loss, count = 0.0, 0
            for history, future, valid in loader:
                history, future, valid = [value.to(self.device) for value in (history, future, valid)]
                if not valid.any():
                    continue
                optimizer.zero_grad()
                prediction = self.model(history)
                loss = ((prediction - future)[valid] ** 2).mean()
                loss.backward()
                nn.utils.clip_grad_norm_(self.model.parameters(), 5.0)
                optimizer.step()
                total_loss += loss.item() * int(valid.sum())
                count += int(valid.sum())
            self.model.eval()
            validation_loss, validation_count = 0.0, 0
            with torch.no_grad():
                for history, future, valid in validation_loader:
                    prediction = self.model(history.to(self.device)).cpu()[:, [0, 5], sensor]
                    observed = future[:, [0, 5], sensor]
                    usable = valid[:, [0, 5], sensor]
                    validation_loss += ((prediction - observed)[usable] ** 2).sum().item()
                    validation_count += int(usable.sum())
            if count == 0 or validation_count == 0:
                raise ValueError("No valid graph training or validation targets")
            score = validation_loss / validation_count
            self.history.append({"epoch": epoch + 1, "training_mse": total_loss / count,
                                 "validation_mse": score})
            logging.info("Graph epoch %s: %s", epoch + 1, self.history[-1])
            if score < best_loss:
                best_loss, best_state = score, deepcopy(self.model.state_dict())
                if checkpoint is not None:
                    # Keep a usable selected epoch even if a long run is interrupted.
                    torch.save({"state_dict": best_state, "center": self.center.tolist(),
                                "scale": self.scale.tolist(), "sensor_ids": data.sensor_ids,
                                "context": self.context, "hidden_channels": self.hidden_channels,
                                "history": self.history}, checkpoint)
        self.model.load_state_dict(best_state)
        self.model.eval()
        self.sensor_ids = data.sensor_ids.copy()
        if checkpoint is not None:
            torch.save({"state_dict": best_state, "center": self.center.tolist(),
                        "scale": self.scale.tolist(), "sensor_ids": self.sensor_ids,
                        "context": self.context, "hidden_channels": self.hidden_channels,
                        "history": self.history}, checkpoint)
        return self

    @timed
    def predict(self, data: ForecastData, origins: np.ndarray, *, sensor_id: str = "147831"):
        """Predict from saved scaling and past context."""
        origins = validate_prediction_origins(data, origins, context=self.context)
        if data.sensor_ids != self.sensor_ids:
            raise ValueError("Graph sensor order differs from training")
        values = np.concatenate([data.pm25[:, :, None], data.environment], axis=-1)
        normalized = np.nan_to_num((values - self.center) / self.scale, nan=0)
        inputs = np.concatenate([normalized, np.isfinite(values)], axis=-1).astype(np.float32)
        sensor = data.sensor_position(sensor_id)
        results = []
        self.model.eval()
        with torch.no_grad():
            for start in range(0, len(origins), self.batch_size):
                batch_origins = origins[start:start + self.batch_size]
                history = np.stack([
                    inputs[origin - self.context + 1:origin + 1].transpose(2, 1, 0)
                    for origin in batch_origins
                ])
                predicted = self.model(torch.from_numpy(history).to(self.device)).cpu().numpy()
                results.append(predicted[:, [horizon - 1 for horizon in HORIZONS], sensor])
        return np.concatenate(results) * self.scale[0] + self.center[0]


def download_chronos(revision="29ec3766d36d6f73f0696f85560a422f50e8498c"):
    """Download a pinned revision and record it."""
    from huggingface_hub import HfApi, snapshot_download
    info = HfApi().model_info("amazon/chronos-2", revision=revision, token=False)
    destination = LOCAL_FOLDER / "checkpoints/chronos-2"
    snapshot_download("amazon/chronos-2", revision=info.sha, local_dir=destination,
                      allow_patterns=["config.json", "*.safetensors"], token=False)
    (destination / "checkpoint_revision.json").write_text(json.dumps(
        {"repo_id": "amazon/chronos-2", "revision": info.sha}, indent=2,
    ))
    print(f"Downloaded amazon/chronos-2 at {info.sha} to {destination}")
