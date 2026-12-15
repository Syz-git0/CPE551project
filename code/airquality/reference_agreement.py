"""Verify and export daily PurpleAir/EPA agreement using AQIValidator."""

from pathlib import Path

import numpy as np
import pandas as pd

from .aqi import AQI_BREAKPOINT_VERSION, convert_pm25_to_aqi


def error_summary(observed, reference):
    """Return errors with signed bias defined as observed minus reference."""
    observed = np.asarray(observed, dtype=float)
    reference = np.asarray(reference, dtype=float)

    if observed.ndim != 1 or observed.shape != reference.shape or not observed.size:
        raise ValueError("Error summaries require equally sized, nonempty vectors.")

    if not np.isfinite(observed).all() or not np.isfinite(reference).all():
        raise ValueError("Error summaries require finite paired values.")

    difference = observed - reference

    return {
        "paired_days": len(difference),
        "mae": float(np.abs(difference).mean()),
        "rmse": float(np.sqrt(np.square(difference).mean())),
        "bias": float(difference.mean()),
    }


def export_reference_agreement(validator, destination):
    """Check the prepared comparison, summarize eligible pairs, and export.

    Uses the validator's selected EPA stream and existing daily policy.
    Timestamp status is retained; this does not establish missing source dates.
    """
    if validator.min_valid_hours != 24 or validator.local_standard_offset_hours != -8:
        raise ValueError("This comparison requires 24 valid hours per UTC-08 day.")

    if validator.sample_duration not in {"24-HR BLK AVG", "24 HOUR"}:
        raise ValueError("Select a compatible 24-hour EPA daily reference.")

    records = validator.compare().copy(deep=True)

    if records.empty:
        raise ValueError("No prepared daily records are available.")

    dates = pd.DatetimeIndex(records.index)

    if dates.tz is not None or dates.has_duplicates or dates.isna().any():
        raise ValueError("Daily records require unique, valid local calendar dates.")

    if not dates.equals(dates.normalize()):
        raise ValueError("Daily record dates must be normalized to midnight.")

    records.index = dates.rename("local_date")
    records = records.sort_index()

    # Check the identifiers and conventions attached by the existing validator.
    expected = {
        "sensor_id": str(validator.sensor_id),
        "purpleair_feature": validator.feature,
        "reference_site_id": validator.site_id,
        "reference_poc": str(validator.poc),
        "parameter_code": "88101",
        "sample_duration": validator.sample_duration,
        "concentration_units": "ug/m3",
        "aqi_version": AQI_BREAKPOINT_VERSION,
    }

    for column, value in expected.items():
        if column not in records or not records[column].astype(str).eq(value).all():
            raise ValueError(f"Incompatible or missing comparison metadata: {column}")

    if "timestamp_status" not in records or records["timestamp_status"].isna().any():
        raise ValueError("Comparison records must retain their timestamp status.")

    # Derive reference coverage from the actual selected station/instrument.
    reference = validator.reference_daily
    sites = (
        reference["State Code"] + "-"
        + reference["County Code"] + "-"
        + reference["Site Num"]
    )

    mask = sites.eq(validator.site_id) & reference["POC"].eq(validator.poc)
    mask &= reference["Sample Duration"].eq(validator.sample_duration)

    for column, value in (
        ("Pollutant Standard", validator.pollutant_standard),
        ("Event Type", validator.event_type),
    ):
        mask &= (
            reference[column].isna()
            if value is None
            else reference[column].eq(value)
        )

    selected = reference.loc[mask]

    if selected.empty:
        raise ValueError("No EPA reference records match the configured stream.")

    reference_dates = pd.DatetimeIndex(
        pd.to_datetime(selected["Date Local"], errors="raise")
    )

    start = max(records.index.min(), reference_dates.min())
    end = min(records.index.max(), reference_dates.max())
 # Export only dates within the selected reference and target period.
    records = records.loc[
        (records.index >= start) & (records.index <= end)
    ].copy()
    if records.empty:
        raise ValueError("The target and reference periods do not overlap.")

    in_period = np.ones(len(records), dtype=bool)

    # Use the source daily record so a recorded negative mean stays visible.
    selected = selected.copy()
    selected.index = pd.DatetimeIndex(
        pd.to_datetime(selected["Date Local"], errors="raise")
    )
    if selected.index.has_duplicates:
        raise ValueError("Duplicate selected EPA daily reference dates.")

    present = pd.Series(records.index.isin(selected.index), index=records.index)

    if "Arithmetic Mean" in selected.columns:
        reference_mean = pd.to_numeric(
            selected["Arithmetic Mean"], errors="raise"
        ).reindex(records.index)
    else:
        # Keeps the existing controlled test fixture usable.
        reference_mean = pd.to_numeric(
            records["epa_reference_mean"], errors="raise"
        ).where(present)

    target_mean = pd.to_numeric(
        records["purpleair_daily_mean"], errors="raise"
    )
    valid_hours = pd.to_numeric(
        records["purpleair_valid_hours"], errors="raise"
    )

    target_valid = (
        np.isfinite(target_mean)
        & target_mean.ge(0)
        & valid_hours.eq(24)
    )
    reference_valid = (
        present
        & np.isfinite(reference_mean)
        & reference_mean.ge(0)
    )
    eligible = target_valid & reference_valid

    records["epa_reference_record_present"] = present
    records["epa_reference_mean_raw"] = reference_mean
    records["epa_reference_mean"] = reference_mean
    records["agreement_eligible"] = eligible

    records["purpleair_daily_status"] = np.where(
        target_valid,
        "complete_24_valid_hours",
        "incomplete_or_invalid_daily_concentration",
    )
    records["epa_reference_status"] = np.select(
        [
            ~present,
            reference_mean.lt(0),
            ~np.isfinite(reference_mean),
        ],
        [
            "record_absent",
            "negative_recorded_mean_excluded_by_project_policy",
            "nonfinite_recorded_mean",
        ],
        default="available",
    )

    records["exclusion_reason"] = [
        "; ".join(
            reason
            for failed, reason in (
                (
                    not target_ok,
                    f"PurpleAir: {int(hours)} valid hours; 24 required",
                ),
                (
                    not reference_ok,
                    f"EPA: {epa_status}",
                ),
            )
            if failed
        ) or "not_excluded"
        for target_ok, reference_ok, hours, epa_status in zip(
            target_valid,
            reference_valid,
            valid_hours,
            records["epa_reference_status"],
        )
    ]

    # Preserve each available source AQI even when its partner is absent.
    for concentration, available, column in (
        (target_mean, target_valid, "purpleair_aqi_2024"),
        (reference_mean, reference_valid, "epa_reference_aqi_2024"),
    ):
        records[column] = pd.Series(
            pd.NA, index=records.index, dtype="Int64"
        )
        records.loc[available, column] = list(
            map(convert_pm25_to_aqi, concentration.loc[available])
        )

    records["concentration_difference"] = (
        target_mean - reference_mean
    ).where(eligible)
    records["pm25_aqi_difference_2024"] = (
        records["purpleair_aqi_2024"]
        - records["epa_reference_aqi_2024"]
    ).where(eligible)

    records["period_start_utc"] = (
        records.index.tz_localize("UTC") + pd.Timedelta(hours=8)
    )
    records["period_end_utc_exclusive"] = (
        records["period_start_utc"] + pd.Timedelta(hours=24)
    )
    records["purpleair_timestamp_status"] = records["timestamp_status"]
    records["epa_timestamp_status"] = "source_recorded_local_date"
    records["county_aqi_role"] = "context_only"

    pairs = records.loc[eligible]
    if pairs.empty:
        raise ValueError(
            f"No eligible daily PurpleAir/EPA pairs from {start.date()} to {end.date()}. "
            "Check the PurpleAir hourly coverage and EPA reference dates."
        )
    summaries = []

    for measure, left, right, units in (
        (
            "PM2.5 concentration",
            "purpleair_daily_mean",
            "epa_reference_mean",
            "ug/m3",
        ),
        (
            "PM2.5 AQI sub-index",
            "purpleair_aqi_2024",
            "epa_reference_aqi_2024",
            "AQI points",
        ),
    ):
        summaries.append({
            **expected,
            "measure": measure,
            "error_units": units,
            "period_start": start.date().isoformat(),
            "period_end": end.date().isoformat(),
            "first_paired_date": pairs.index.min().date().isoformat(),
            "last_paired_date": pairs.index.max().date().isoformat(),
            "candidate_days": int(in_period.sum()),
            "excluded_days_in_period": int(in_period.sum() - len(pairs)),
            "timestamp_status": "; ".join(
                sorted(pairs["timestamp_status"].unique())
            ),
            "comparison_scope": (
                "Uncorrected PurpleAir sensor versus EPA station"
            ),
            "reference_completeness_basis": (
                "Source daily mean; source completeness not independently certified"
            ),
            **error_summary(pairs[left], pairs[right]),
        })

    summary = pd.DataFrame(summaries)

    # Create the destination automatically when the program runs.
    folder = Path(destination)
    folder.mkdir(parents=True, exist_ok=True)

    records.to_csv(
        folder / "daily_comparison_records.csv",
        index_label="local_date",
        na_rep="NA",
    )
    records.loc[~eligible].to_csv(
        folder / "excluded_daily_records.csv",
        index_label="local_date",
        na_rep="NA",
    )
    summary.to_csv(
        folder / "daily_agreement_summary.csv",
        index=False,
        na_rep="NA",
    )

    print("\nDaily reference agreement:", flush=True)
    print(summary.to_string(index=False))
    print(f"Saved comparison records and summaries to: {folder.resolve()}")

    return records, summary
