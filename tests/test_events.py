"""Test events."""

import numpy as np
import pandas as pd
import pytest

from airquality.model_data import positions, prediction_records
from airquality.events import assess_episodes, event_summary, hourly_cases, observed_episodes


def series(values):
    """Index the given values by consecutive UTC observation hours."""
    return pd.Series(values, index=pd.date_range("2022-09-01", periods=len(values), freq="h", tz="UTC"))


def test_strict_threshold_and_missing_values_define_runs():
    """Split episodes at missing values and require strict threshold exceedance."""
    episodes = observed_episodes(series([10, 20, 21, 10, np.nan, 22, 23, 10]), 20)
    assert episodes.duration_hours.tolist() == [1, 2]
    assert episodes.peak_pm25.tolist() == [21, 23]
    assert episodes.onset_uncertain.tolist() == [False, True]
    assert episodes.end_uncertain.tolist() == [False, False]
    censored = observed_episodes(series([21, 22]), 20).iloc[0]
    assert censored.onset_uncertain and censored.end_uncertain


def test_missing_timestamp_splits_events_without_joining_over_gap():
    """Use missing hours to separate otherwise consecutive high readings."""
    observed = series([10, 21, 0, 22, 10]).drop(series([1, 2, 3, 4, 5]).index[2])
    episodes = observed_episodes(observed, 20)
    assert episodes.duration_hours.tolist() == [1, 1]
    assert episodes.end_uncertain.tolist() == [True, False]
    assert episodes.onset_uncertain.tolist() == [False, True]


def test_lead_time_is_relative_to_onset_not_target_time():
    """Measure signed warning lead relative to observed episode onset."""
    observed = series([10] * 7 + [21, 22, 23] + [10])
    episodes = observed_episodes(observed, 20)
    rows = []
    for horizon in (1, 6):
        for name, flags in (("first_hour", [True, False, False]),
                            ("last_hour", [False, False, True]), ("missed", [False] * 3)):
            for target, high in zip(observed.index[7:10], flags):
                rows.append({"model_name": name, "horizon_hours": horizon, "target_time": target,
                             "forecast_origin": target - pd.Timedelta(hours=horizon),
                             "prediction": 25 if high else 10, "event_threshold": 20,
                             "common_eligible": True})
    assessed = assess_episodes(episodes, pd.DataFrame(rows)).set_index(["model_name", "horizon_hours"])
    assert assessed.loc[("first_hour", 6), "lead_time_hours"] == 6
    assert assessed.loc[("last_hour", 6), "lead_time_hours"] == 4
    assert assessed.loc[("last_hour", 1), "lead_time_hours"] == -1
    assert assessed.loc[("missed", 6), "status"] == "missed"
    assert np.isnan(assessed.loc[("missed", 6), "lead_time_hours"])


def episode_example(data, *, missing_prediction=False):
    """Build an observed episode with configurable forecast availability."""
    origin = positions(data, "validation")[0]
    data.pm25[origin:origin + 4, 0] = [10, 21, 22, 10]
    origins = np.array([origin, origin + 1])
    prediction = np.full((2, 2), 10.)
    first = prediction_records(data, origins, prediction, "low_model", split="validation")
    other_prediction = prediction.copy()
    if missing_prediction:
        other_prediction[0, 0] = np.nan
    second = prediction_records(data, origins, other_prediction, "other", split="validation")
    records = pd.concat([first, second], ignore_index=True)
    observed = pd.Series(data.pm25[origin:origin + 4, 0], index=data.times[origin:origin + 4])
    return records, observed_episodes(observed, 20)


def test_missing_forecast_does_not_split_event_or_count_as_miss(data):
    """Retain an observed episode when some forecast hours are unavailable."""
    records, episodes = episode_example(data, missing_prediction=True)
    cases = hourly_cases(data, records, 20)
    assessed = assess_episodes(episodes, cases)
    first_horizon = assessed.loc[assessed.horizon_hours == 1]
    assert len(episodes) == 1 and episodes.duration_hours.iloc[0] == 2
    assert set(first_horizon.status) == {"unavailable"}
    assert set(first_horizon.covered_high_hours) == {1}
    assert cases.loc[(cases.horizon_hours == 1) & (cases.target_time == episodes.onset.iloc[0]),
                     "classification"].eq("unavailable").all()


def test_whole_miss_and_rising_vs_already_high_hours(data):
    """Distinguish missed onsets from misses after concentrations are already high."""
    records, episodes = episode_example(data)
    cases = hourly_cases(data, records, 20)
    assessed = assess_episodes(episodes, cases)
    summary = event_summary(assessed, cases)
    low = summary.loc[(summary.model_name == "low_model") & (summary.horizon_hours == 1)].iloc[0]
    assert low.missed_episodes == 1 and low.detected_episodes == 0
    assert low.false_negative_hours == 2 and low.missed_rise_hours == 1
    assert low.missed_already_high_hours == 1
    persistence = assessed.loc[(assessed.model_name == "persistence") & (assessed.horizon_hours == 1)].iloc[0]
    assert persistence.status == "detected" and persistence.lead_time_hours == 0
    assert persistence.detection_extent == "partial"
    assert persistence.detected_high_hours == 1 and persistence.missed_high_hours == 1


def test_uncertain_onset_has_no_reported_warning_lead(data):
    """Suppress lead-time estimates when episode onset is uncertain."""
    records, episodes = episode_example(data)
    episodes["onset_uncertain"] = True
    assessed = assess_episodes(episodes, hourly_cases(data, records, 20))
    assert assessed.lead_time_hours.isna().all()
    assert not assessed.early_detection.any()


def test_no_observed_events_produces_unavailable_recall(data):
    """Leave recall undefined when there are no observed episodes."""
    records, _ = episode_example(data)
    cases = hourly_cases(data, records, 100)
    empty = observed_episodes(series([10, 11, 12]), 100)
    summary = event_summary(assess_episodes(empty, cases), cases)
    assert summary.observed_episodes.eq(0).all()
    assert summary.episode_recall.isna().all()


@pytest.mark.parametrize("problem", ["duplicate", "time", "source"])
def test_inconsistent_prediction_records_are_rejected(data, problem):
    """Reject contradictory forecast records before evaluating alerts."""
    records, _ = episode_example(data)
    if problem == "duplicate":
        records = pd.concat([records, records.iloc[:1]], ignore_index=True)
    elif problem == "time":
        records["target_time"] += pd.Timedelta(hours=1)
    else:
        records["observed"] += 999
    with pytest.raises(ValueError):
        hourly_cases(data, records, 20)


def test_ambiguous_observation_order_and_threshold_are_rejected():
    """Reject ambiguous observation ordering and invalid thresholds."""
    with pytest.raises(ValueError, match="chronological"):
        observed_episodes(series([10, 20]).iloc[::-1], 15)
    with pytest.raises(ValueError, match="threshold"):
        observed_episodes(series([10, 20]), np.nan)
