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
    in_period = (records.index >= start) & (records.index <= end)

    target = pd.to_numeric(records["purpleair_daily_mean"], errors="raise")
    ref = pd.to_numeric(records["epa_reference_mean"], errors="raise")

    target_ok = (
        np.isfinite(target)
        & target.ge(0)
        & records["purpleair_valid_hours"].eq(24)
    )
    ref_ok = np.isfinite(ref) & ref.ge(0)

    records["agreement_eligible"] = in_period & target_ok & ref_ok

    # Preserve every applicable exclusion reason.
    records["exclusion_reason"] = [
        "; ".join(
            reason
            for failed, reason in (
                (
                    not period,
                    "Outside the available reference/target period",
                ),
                (
                    not target_valid,
                    "Target lacks 24 valid hourly concentrations",
                ),
                (
                    not reference_valid,
                    "Missing or invalid compatible EPA daily mean",
                ),
            )
            if failed
        )
        for period, target_valid, reference_valid
        in zip(in_period, target_ok, ref_ok)
    ]

    records["period_start_utc"] = (
        records.index.tz_localize("UTC") + pd.Timedelta(hours=8)
    )
    records["period_end_utc_exclusive"] = (
        records["period_start_utc"] + pd.Timedelta(hours=24)
    )

    records["county_aqi_role"] = "context_only"
    records["reference_completeness_basis"] = (
        "Source daily mean; source completeness not independently certified"
    )
    records["epa_reported_aqi_basis"] = "Not independently established"
    records["reference_aqi_basis"] = (
        "Recalculated from daily concentration using project breakpoints"
    )

    eligible = records["agreement_eligible"]

    if not eligible.any():
        raise ValueError(
            "No eligible daily pairs; no agreement summary can be calculated."
        )

    # Apply the same conversion function and breakpoint version to both sources.
    for concentration, column in (
        (target, "purpleair_aqi_2024"),
        (ref, "epa_reference_aqi_2024"),
    ):
        records[column] = pd.Series(
            pd.NA, index=records.index, dtype="Int64"
        )
        records.loc[eligible, column] = list(
            map(convert_pm25_to_aqi, concentration.loc[eligible])
        )

    records["concentration_difference"] = (target - ref).where(eligible)
    records["pm25_aqi_difference_2024"] = (
        records["purpleair_aqi_2024"]
        - records["epa_reference_aqi_2024"]
    )

    pairs = records.loc[eligible]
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
                records["reference_completeness_basis"].iloc[0]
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
    )
    records.loc[~eligible].to_csv(
        folder / "excluded_daily_records.csv",
        index_label="local_date",
    )
    summary.to_csv(
        folder / "daily_agreement_summary.csv",
        index=False,
    )

    print("\nDaily reference agreement:", flush=True)
    print(summary.to_string(index=False))
    print(f"Saved comparison records and summaries to: {folder.resolve()}")

    return records, summary