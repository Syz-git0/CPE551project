# Feature Timing and Forecast-Target Alignment

Christina Bennett · Group 21

## Information available at the forecast origin

Each feature row identifies a target sensor and a UTC forecast origin t.

Features use target-sensor and eligible-neighbor observations at:
t, t−1h, t−2h, t−3h, t−6h, t−12h, and t−24h.

Lag 0 assumes the origin reading is available when issuing the forecast.
PurpleAir timestamps, hour-label meaning, and reporting delays remain
unverified; dependent results remain provisional.

Exact timestamps are reindexed. Missing hours remain NaN rather than being
replaced with older observations. Completeness indicators identify
unavailable histories.

## Neighbor features

Neighbor selection uses coordinates and configured distance/count limits.
The target sensor and invalid coordinates are excluded.

At each historical timestamp, valid available neighbor concentrations
receive inverse-distance weights, using a 0.001 km denominator floor.
Weights are renormalized over available neighbors.

An aggregate remains unavailable when the minimum valid-neighbor
requirement is not met. Future concentrations and prediction performance
are not used to select neighbors.

## Forecast-origin and target pairing

Both horizons use the same feature snapshot with information cutoff t.

| Horizon | Target timestamp | Observed label |
|---|---|---|
| 1 hour | t + 1 hour | Target-sensor PM2.5 at that timestamp |
| 6 hours | t + 6 hours | Target-sensor PM2.5 at that timestamp |

These are endpoint concentrations, not averages across the future interval.

Target labels are stored separately from features. Missing future labels
remain NaN. Concentrations use ug/m3; these hourly targets are not daily AQI.

Downstream chronological splits must account for target timestamps as well
as forecast origins, preventing targets from crossing split boundaries.

## Verification

Both tests in tests/test_feature_causality.py passed:

- Changing future observations leaves earlier features unchanged.
- Origins pair with the correct sensor and exact 1-hour/6-hour targets,
  with labels excluded from the feature table.
