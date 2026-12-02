"""Plot concentrations, errors and simulated events."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def save_forecast_figures(records, scores, events, output_folder: Path) -> list[Path]:
    """Plot concentrations, errors and events by horizon."""
    folder = Path(output_folder)
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    figure, axes = plt.subplots(2, 1, figsize=(13, 7), sharex=True, layout="constrained")
    for axis, horizon in zip(axes, (1, 6)):
        selected = records.loc[(records.horizon_hours == horizon)
                               & records.evaluation_status.eq("eligible")]
        actual = selected.drop_duplicates("target_time").sort_values("target_time")
        axis.plot(actual.target_time, actual.observed, color="black", lw=1, label="Observed")
        axis.plot(actual.target_time, actual.baseline_prediction, lw=.7, alpha=.7, label="Persistence")
        for name, method in selected.groupby("model_name"):
            method = method.sort_values("target_time")
            axis.plot(method.target_time, method.model_prediction, lw=.7, alpha=.7, label=name)
        axis.set_title(f"{horizon} h ahead · historical simulation · provisional times")
        axis.set_ylabel("PM2.5 (ug/m3)")
        axis.legend(fontsize=7, ncols=3)
    axes[-1].set_xlabel("Target hour (UTC)")
    path = folder / "actual_predictions.png"
    figure.savefig(path, dpi=160)
    plt.close(figure)
    paths.append(path)

    figure, axes = plt.subplots(1, 2, figsize=(12, 5), layout="constrained")
    for axis, metric in zip(axes, ("mae", "rmse")):
        scores.pivot(index="model_name", columns="horizon_hours", values=metric).plot.bar(ax=axis)
        axis.set_ylabel(f"{metric.upper()} (ug/m3)")
        axis.set_xlabel("")
        axis.tick_params(axis="x", labelrotation=25, labelsize=8)
        axis.set_title("Matched observations for every method")
    path = folder / "forecast_errors.png"
    figure.savefig(path, dpi=160)
    plt.close(figure)
    paths.append(path)

    figure, axes = plt.subplots(1, 2, figsize=(12, 5), layout="constrained")
    for axis, horizon in zip(axes, (1, 6)):
        events.loc[events.horizon_hours == horizon].set_index("model_name")[[
            "detected_episodes", "missed_episodes", "unavailable_episodes",
        ]].plot.bar(stacked=True, ax=axis)
        axis.set_title(f"{horizon} h · simulated high-concentration episodes")
        axis.set_ylabel("Observed episodes")
        axis.set_xlabel("")
        axis.tick_params(axis="x", labelrotation=25, labelsize=8)
        axis.legend(fontsize=7)
    path = folder / "event_results.png"
    figure.savefig(path, dpi=160)
    plt.close(figure)
    paths.append(path)
    return paths
