"""Run studies, verify data, freeze validation or execute the notebook."""

import argparse
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from airquality.model_data import PROJECT_ROOT
from airquality.study import DEFAULT_MODELS, FOLDER, freeze_selection, run_study, validate_frozen_selection


def parse_args():
    """Validate options and require frozen settings for test."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", choices=DEFAULT_MODELS + ["chronos", "graph"],
                        default=DEFAULT_MODELS.copy())
    parser.add_argument("--sensor-id", default="147831")
    parser.add_argument("--split", choices=["validation", "test"], default="validation")
    parser.add_argument("--variant", choices=["single", "global", "neighbors"], default="neighbors")
    parser.add_argument("--data-folder", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--device", choices=["cpu", "mps", "cuda"], default="cpu")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--ridge-alpha", type=float, default=1.0)
    parser.add_argument("--forest-trees", type=int, default=100)
    parser.add_argument("--forest-depth", type=int, default=16)
    parser.add_argument("--forest-min-leaf", type=int, default=20)
    parser.add_argument("--forest-max-samples", type=float, default=0.25)
    parser.add_argument("--tree-iterations", type=int, default=100)
    parser.add_argument("--graph-epochs", type=int, default=10)
    parser.add_argument("--graph-context", type=int, default=24)
    parser.add_argument("--graph-channels", type=int, default=16)
    parser.add_argument("--chronos-context", type=int, default=256)
    parser.add_argument("--chronos-no-covariates", action="store_true")
    parser.add_argument("--max-train-origins", type=int)
    parser.add_argument("--max-origins", type=int)
    parser.add_argument("--stride", type=int, default=1)
    parser.add_argument("--selection", type=Path, default=FOLDER / "week3_compact_selection.json")
    parser.add_argument("--quick", action="store_true", help="Small real-data integration check, not final scores")
    args = parser.parse_args()
    for name in ("forest_trees", "forest_depth", "forest_min_leaf", "threads", "tree_iterations", "graph_epochs", "graph_context", "graph_channels",
                 "chronos_context", "stride", "max_train_origins", "max_origins"):
        value = getattr(args, name)
        if value is not None and value < 1:
            parser.error(f"--{name.replace('_', '-')} must be positive")
    if not np.isfinite(args.ridge_alpha) or args.ridge_alpha <= 0:
        parser.error("--ridge-alpha must be finite and positive")
    if not 0 < args.forest_max_samples <= 1:
        parser.error("--forest-max-samples must be in (0, 1]")
    if len(args.models) != len(set(args.models)):
        parser.error("Model names must not be repeated")
    if args.quick:
        args.max_train_origins = args.max_train_origins or 96
        args.max_origins = args.max_origins or 8
        args.forest_trees = min(args.forest_trees, 5)
        args.tree_iterations = min(args.tree_iterations, 15)
        args.graph_epochs = min(args.graph_epochs, 2)
        args.graph_channels = min(args.graph_channels, 8)
    if args.split == "test":
        if args.quick or args.models != DEFAULT_MODELS or args.max_train_origins or args.max_origins or args.stride != 1:
            parser.error("Final test requires all models and the full origin schedule")
        validate_frozen_selection(args)
    return args


def execute_notebook():
    """Execute cells; preserve concurrent notebook edits."""
    from jupyter_client import KernelManager
    from nbclient import NotebookClient
    import nbformat

    root = PROJECT_ROOT
    path = root / "main.ipynb"
    original = path.read_bytes()
    notebook = nbformat.reads(original.decode(), as_version=4)
    manager = KernelManager()
    manager.kernel_spec.argv = [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"]
    client = NotebookClient(notebook, km=manager, timeout=1800,
                            resources={"metadata": {"path": str(root)}})
    start = perf_counter()
    client.execute()
    if path.read_bytes() != original:
        destination = root / "outputs/main.executed.ipynb"
        nbformat.write(notebook, destination)
        raise RuntimeError(f"Notebook changed during execution; saved executed copy to {destination}")
    nbformat.write(notebook, path)
    print(f"Executed {sum(cell.cell_type == 'code' for cell in notebook.cells)} code cells in {perf_counter() - start:.1f} seconds")


def main():
    """Keep experiment options and utility commands in one entry point."""
    commands = {"check-data", "freeze", "notebook", "download"}
    if len(sys.argv) < 2 or sys.argv[1] not in commands:
        run_study(parse_args())
        return
    command = sys.argv[1]
    parser = argparse.ArgumentParser(prog=f"{sys.argv[0]} {command}")
    if command == "freeze":
        parser.add_argument("validation_folder", type=Path)
        parser.add_argument("--output", type=Path, default=FOLDER / "week3_compact_selection.json")
    elif command == "download":
        parser.add_argument("--revision", default="29ec3766d36d6f73f0696f85560a422f50e8498c")
    args = parser.parse_args(sys.argv[2:])
    if command == "check-data":
        from airquality.data_io import verify_sources
        verify_sources(PROJECT_ROOT / "data")
    elif command == "freeze":
        selection = freeze_selection(args.validation_folder, args.output)
        print(f"Frozen primary model: {selection['selected_model']}; {args.output}")
    elif command == "notebook":
        execute_notebook()
    else:
        from optional.neural_models import download_chronos
        download_chronos(args.revision)


if __name__ == "__main__":
    main()
