"""Test optional neural."""
from copy import deepcopy
import numpy as np
import pytest
from airquality.model_data import positions

pytestmark = pytest.mark.neural

def setup_module():
    """Load optional neural dependencies and limit CPU threads."""
    global torch, ChronosForecaster, context_inputs, GraphForecaster, GraphWaveNet, GraphWindows, graph_inputs
    torch = pytest.importorskip("torch", reason="Install the optional neural packages in requirements.txt")
    from optional.neural_models import ChronosForecaster, context_inputs
    from optional.neural_models import GraphForecaster, GraphWaveNet, GraphWindows, graph_inputs
    torch.set_num_threads(2)

def test_graph_scaling_uses_training_observations_only(data):
    """Derive graph scaling statistics exclusively from training observations."""
    _, _, center, scale = graph_inputs(data)
    changed = deepcopy(data)
    changed.pm25[changed.times >= "2022-09-01"] += 9999
    changed.environment[changed.times >= "2022-09-01"] += 9999
    _, _, changed_center, changed_scale = graph_inputs(changed)
    np.testing.assert_equal(center, changed_center)
    np.testing.assert_equal(scale, changed_scale)


def test_chronos_context_cannot_see_future(data):
    """Exclude observations after issuance from the Chronos context."""
    origin = positions(data, "validation", context=32)[0]
    tasks = context_inputs(data, np.array([origin]), sensor_id="147831", context=32)
    changed = deepcopy(data)
    changed.pm25[origin + 1:] = 8888
    changed.environment[origin + 1:] = 8888
    other = context_inputs(changed, np.array([origin]), sensor_id="147831", context=32)
    assert "future_covariates" not in tasks[0]
    np.testing.assert_equal(tasks[0]["target"], other[0]["target"])
    assert tasks[0]["target"][-1] == data.pm25[origin, 0]
    for name in tasks[0]["past_covariates"]:
        np.testing.assert_equal(tasks[0]["past_covariates"][name], other[0]["past_covariates"][name])


def test_chronos_adapter_selects_horizons_without_cross_origin_learning(data):
    """Select the requested quantiles and horizons independently for each origin."""
    class ContractPipeline:
        """Stand in for the Chronos pipeline with deterministic quantiles."""
        def predict_quantiles(self, inputs, **kwargs):
            """Check prediction options and return deterministic horizon values."""
            assert kwargs["cross_learning"] is False
            assert kwargs["quantile_levels"] == [0.5]
            return [torch.arange(1., 7.).reshape(1, 6, 1) for _ in inputs], []
    model = ChronosForecaster(context=32)
    model.pipeline = ContractPipeline()
    origins = positions(data, "validation", limit=3)
    np.testing.assert_equal(model.predict(data, origins), [[1, 6], [1, 6], [1, 6]])


def test_graph_output_shape_and_adjacency_are_learnable():
    """Check graph output dimensions and gradient flow through learned edges."""
    torch.manual_seed(1)
    model = GraphWaveNet(3, hidden_channels=4, dropout=0)
    inputs = torch.randn(2, 8, 3, 24)
    result = model(inputs)
    assert result.shape == (2, 6, 3)
    torch.testing.assert_close(model.adjacency().sum(dim=1), torch.ones(3))
    result.square().mean().backward()
    assert model.node_left.grad is not None and model.node_left.grad.abs().sum() > 0
    assert model.blocks[0].filter.weight.grad.abs().sum() > 0


def test_graph_windows_keep_masks_and_actual_training_works(data, tmp_path):
    """Fit and reload a small graph model while preserving missing-data masks."""
    origins = positions(data, "train", limit=8)
    data.pm25[origins[0] + 1, 1] = np.nan
    inputs, targets, _, _ = graph_inputs(data)
    windows = GraphWindows(inputs, targets, origins, 24)
    history, future, valid = windows[0]
    assert history.shape == (8, 3, 24)
    assert not valid[0, 1] and future[0, 1] == 0
    model = GraphForecaster(epochs=2, hidden_channels=4, batch_size=4)
    model.fit(data, train_limit=8, validation_limit=4, checkpoint=tmp_path / "graph.pt")
    evaluation = positions(data, "validation", limit=3)
    predicted = model.predict(data, evaluation)
    assert predicted.shape == (3, 2) and np.isfinite(predicted).all()
    assert len(model.history) == 2 and (tmp_path / "graph.pt").is_file()
    restored = GraphForecaster.load(tmp_path / "graph.pt")
    np.testing.assert_allclose(restored.predict(data, evaluation), predicted)
    changed = deepcopy(data)
    changed.pm25[evaluation[0] + 1:] = 999
    np.testing.assert_allclose(model.predict(changed, evaluation[:1]), predicted[:1])
