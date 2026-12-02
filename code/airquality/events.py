"""Evaluate high-concentration hours and episodes."""

import numpy as np
import pandas as pd

from .model_data import ForecastData, HORIZONS, nearest_neighbors
from .forecast_schema import validate_rows


def observed_episodes(observed: pd.Series, threshold: float) -> pd.DataFrame:
    """Find high-concentration runs before forecast filtering."""
    if not np.isfinite(threshold) or threshold < 0:
        raise ValueError("Event threshold must be finite and nonnegative")
    times = observed.index
    if (not isinstance(times, pd.DatetimeIndex) or str(times.tz) != "UTC"
            or times.hasnans or times.has_duplicates or not times.is_monotonic_increasing
            or not times.equals(times.floor("h"))):
        raise ValueError("Episodes require unique chronological UTC hours")
    columns = ["event_id", "onset", "last_high_hour", "duration_hours", "peak_pm25",
               "peak_time", "onset_uncertain", "end_uncertain"]
    if observed.empty:
        return pd.DataFrame(columns=columns)
    observed = observed.asfreq("h")
    values = observed.to_numpy(dtype=float)
    valid = np.isfinite(values) & (values >= 0)
    high = valid & (values > threshold)
    starts = np.flatnonzero(high & ~np.r_[False, high[:-1]])
    ends = np.flatnonzero(high & ~np.r_[high[1:], False])
    rows = []
    for event_id, (start, end) in enumerate(zip(starts, ends), 1):
        peak = start + int(np.argmax(values[start:end + 1]))
        rows.append({
            "event_id": event_id, "onset": observed.index[start],
            "last_high_hour": observed.index[end], "duration_hours": int(end - start + 1),
            "peak_pm25": float(values[peak]), "peak_time": observed.index[peak],
            "onset_uncertain": bool(start == 0 or not valid[start - 1]),
            "end_uncertain": bool(end == len(values) - 1 or not valid[end + 1]),
        })
    return pd.DataFrame(rows, columns=columns)


def hourly_cases(data: ForecastData, records: pd.DataFrame, threshold: float,
                 *, sensor_id: str = "147831") -> pd.DataFrame:
    """Classify shared hours and retain issuance context."""
    records = records.copy()
    validate_rows(records.loc[~records.duplicated(["sensor_id", "forecast_origin", "target_time", "horizon_hours"])],
                  value_column="observed")
    for name in ("sensor_id", "split", "target_feature", "units", "correction_status"):
        if records[name].nunique(dropna=False) != 1:
            raise ValueError(f"Analyze one {name} at a time")
    if (records.units.iloc[0] != "ug/m3" or records.target_feature.iloc[0] != "pm2.5_atm"
            or records.correction_status.iloc[0] != "uncorrected"):
        raise ValueError("Event study requires uncorrected pm2.5_atm in ug/m3")
    if str(records.sensor_id.iloc[0]) != str(sensor_id):
        raise ValueError("Prediction sensor differs from the selected sensor")
    if not np.isfinite(threshold) or threshold < 0:
        raise ValueError("Event threshold must be finite and nonnegative")
    expected = records.forecast_origin + pd.to_timedelta(records.horizon_hours, unit="h")
    if not expected.equals(records.target_time):
        raise ValueError("Target time must equal origin plus horizon")
    keys = ["horizon_hours", "target_time"]
    if records.duplicated([*keys, "model_name"]).any():
        raise ValueError("Duplicate model forecasts for a target hour")
    for name in ("observed", "baseline_prediction", "forecast_origin"):
        if (records.groupby(keys)[name].nunique(dropna=False) != 1).any():
            raise ValueError("Methods must share observations, origins and baseline")
    wide = records.pivot(index=keys, columns="model_name", values="model_prediction")
    metadata = records.drop_duplicates(keys).set_index(keys).loc[wide.index]
    origins = data.times.get_indexer(pd.DatetimeIndex(metadata.forecast_origin))
    targets = data.times.get_indexer(pd.DatetimeIndex(wide.index.get_level_values("target_time")))
    if (origins < 1).any() or (targets < 0).any():
        raise ValueError("Prediction times are outside the observation/context grid")
    sensor = data.sensor_position(sensor_id)
    actual = metadata.observed.to_numpy(dtype=float)
    baseline = metadata.baseline_prediction.to_numpy(dtype=float)
    if (not np.allclose(actual, data.pm25[targets, sensor], equal_nan=True, rtol=1e-12)
            or not np.allclose(baseline, data.pm25[origins, sensor], equal_nan=True, rtol=1e-12)):
        raise ValueError("Forecast records disagree with the source observations")
    common = (np.isfinite(actual) & (actual >= 0) & np.isfinite(baseline)
              & np.isfinite(wide.to_numpy()).all(axis=1))
    neighbors = nearest_neighbors(data)[sensor]
    nearby = data.pm25[origins][:, neighbors]
    counts = np.isfinite(nearby).sum(axis=1)
    neighbor_mean = np.divide(np.nansum(nearby, axis=1), counts,
                              out=np.full(len(origins), np.nan), where=counts > 0)
    methods = [("persistence", baseline)] + [(name, wide[name].to_numpy()) for name in wide.columns]
    parts = []
    for name, predicted in methods:
        high_actual, high_predicted = actual > threshold, predicted > threshold
        outcome = np.full(len(actual), "unavailable", dtype=object)
        outcome[common & high_actual & high_predicted] = "true_positive"
        outcome[common & high_actual & ~high_predicted] = "false_negative"
        outcome[common & ~high_actual & high_predicted] = "false_positive"
        outcome[common & ~high_actual & ~high_predicted] = "true_negative"
        parts.append(pd.DataFrame({
            "model_name": name, "horizon_hours": wide.index.get_level_values("horizon_hours"),
            "forecast_origin": metadata.forecast_origin.to_numpy(),
            "target_time": wide.index.get_level_values("target_time"),
            "observed": actual, "prediction": predicted, "persistence_prediction": baseline,
            "error": predicted - actual, "classification": outcome, "common_eligible": common,
            "origin_pm25": baseline, "origin_change_1h": baseline - data.pm25[origins - 1, sensor],
            "neighbor_mean_at_origin": neighbor_mean, "neighbor_valid_count": counts,
            "rise_from_below_threshold": high_actual & np.isfinite(baseline) & (baseline <= threshold),
            "event_threshold": threshold,
        }))
    return pd.concat(parts, ignore_index=True)


def assess_episodes(episodes: pd.DataFrame, cases: pd.DataFrame) -> pd.DataFrame:
    """Count hits/misses only for fully assessable episodes."""
    columns = [*episodes.columns, "model_name", "horizon_hours", "covered_high_hours",
               "status", "detected_high_hours", "missed_high_hours", "detection_extent",
               "lead_time_hours", "early_detection"]
    rows = []
    for horizon in HORIZONS:
        selected = cases.loc[cases.horizon_hours == horizon]
        if selected.empty:
            continue
        for model_name, method in selected.groupby("model_name", sort=True):
            method = method.set_index("target_time")
            for event in episodes.to_dict("records"):
                hours = pd.date_range(event["onset"], event["last_high_hour"], freq="h")
                coverage = method.common_eligible.reindex(hours, fill_value=False).astype(bool)
                covered_count = int(coverage.sum())
                status, lead = "unavailable", np.nan
                extent, detected_hours, missed_hours = "unavailable", 0, np.nan
                if covered_count == len(hours):
                    forecast = method.reindex(hours)
                    alerts = forecast.loc[forecast.prediction > forecast.event_threshold]
                    detected_hours = len(alerts)
                    missed_hours = len(hours) - detected_hours
                    status = "missed" if alerts.empty else "detected"
                    extent = "missed" if alerts.empty else ("full" if missed_hours == 0 else "partial")
                    if status == "detected" and not event["onset_uncertain"]:
                        lead = (event["onset"] - alerts.forecast_origin.min()).total_seconds() / 3600
                rows.append({**event, "model_name": model_name, "horizon_hours": horizon,
                             "covered_high_hours": covered_count, "status": status,
                             "detected_high_hours": detected_hours if status != "unavailable" else np.nan,
                             "missed_high_hours": missed_hours, "detection_extent": extent,
                             "lead_time_hours": lead,
                             "early_detection": bool(np.isfinite(lead) and lead > 0)})
    return pd.DataFrame(rows, columns=columns)


def event_summary(assessment: pd.DataFrame, cases: pd.DataFrame) -> pd.DataFrame:
    """Summarize episode detection and hourly errors."""
    rows = []
    for (model_name, horizon), hours in cases.groupby(["model_name", "horizon_hours"]):
        selected = assessment.loc[(assessment.model_name == model_name)
                                  & (assessment.horizon_hours == horizon)]
        assessable = selected.status.isin(["detected", "missed"])
        detected = selected.status.eq("detected")
        fn = hours.classification.eq("false_negative")
        tp = hours.classification.eq("true_positive")
        high_count = int((fn | tp).sum())
        rows.append({
            "model_name": model_name, "horizon_hours": horizon,
            "observed_episodes": len(selected), "assessable_episodes": int(assessable.sum()),
            "detected_episodes": int(detected.sum()), "missed_episodes": int(selected.status.eq("missed").sum()),
            "fully_detected_episodes": int(selected.detection_extent.eq("full").sum()),
            "partially_detected_episodes": int(selected.detection_extent.eq("partial").sum()),
            "unavailable_episodes": int(selected.status.eq("unavailable").sum()),
            "episode_recall": float(detected.sum() / assessable.sum()) if assessable.any() else np.nan,
            "early_detected_episodes": int(selected.early_detection.sum()),
            "uncertain_onset_episodes": int(selected.onset_uncertain.sum()),
            "median_signed_lead_hours": selected.loc[detected, "lead_time_hours"].median(),
            "false_positive_hours": int(hours.classification.eq("false_positive").sum()),
            "false_negative_hours": int(fn.sum()),
            "hour_recall": float(tp.sum() / high_count) if high_count else np.nan,
            "missed_rise_hours": int((fn & hours.rise_from_below_threshold).sum()),
            "missed_already_high_hours": int((fn & ~hours.rise_from_below_threshold).sum()),
        })
    return pd.DataFrame(rows)
