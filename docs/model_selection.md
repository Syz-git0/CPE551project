# Forecast Model Selection — Brief

Shengyong Zhang · Group 21 · 2026-11-20

**Goal:** Compare three model families for 1-hour and 6-hour PM2.5 forecasts.
Train supervised models across all 112 sensors; evaluate sensor **147831**.
Use uncorrected `pm2.5_atm` and persistence as the baseline.

**Data:** PurpleAirSF-1H, 13,633 hourly positions per sensor and 19 variables.
The assumed October 2021–April 2023 timeline remains provisional.

## Selected models

| Family | Model | Approach |
|---|---|---|
| Global gradient boosting | HistGradientBoosting | Pool sensor-hour samples; use local and neighbor history. |
| Time series foundation model | Chronos-2 | Start with frozen weights and zero-shot forecasts; test historical covariates. |
| Spatiotemporal graph neural network | Graph WaveNet | Train on aligned station windows and learn spatial dependencies. |

Graph WaveNet is a classical 2019 reference; Chronos-2 provides the newer
pretrained-model comparison. All three have local validation results. The
public workflow currently exposes the tree backend; see [forecasting](forecasting.md).

## Inputs and evaluation

- **Local inputs:** current PM2.5, 1/3/6/24-hour lags, 6/24-hour rolling statistics,
  and available sensor temperature, humidity and pressure.
- **Spatial inputs:** coordinates and the five nearest sensors' historical PM2.5.
  Adapt these inputs to each model's supported format.
- **Time split:** January–August 2022 training, September–October validation,
  November–December testing. Every station uses the same boundaries.
- **Fair comparison:** inputs end at the forecast origin; report MAE, RMSE,
  high-concentration detection, coverage and runtime on matched target hours.
  Select settings on validation data; preserve the final test period.

## Build order

Persistence and shared output records → global tree → Chronos-2 → Graph WaveNet.
For the tree, compare single-station, global and global-plus-neighbor variants.
Choose the final model from measured validation results.

**Status:** Local experiments complete; formal tree validation connected.
The final test period remains unused.
Detailed rules remain in [evaluation.md](evaluation.md).

**References:** [HistGradientBoosting](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingRegressor.html),
[Chronos-2](https://huggingface.co/amazon/chronos-2),
[Graph WaveNet](https://arxiv.org/abs/1906.00121).
