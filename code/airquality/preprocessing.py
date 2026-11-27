"""Prepare provisional hourly and local-standard-day PM2.5 comparisons.

Keep raw hourly observations. Select one EPA monitor stream explicitly and
reuse Christina's concentration averaging and 2024 AQI conversion functions.
"""

from datetime import timedelta, timezone

import numpy as np
import pandas as pd

from .aqi import AQI_BREAKPOINT_VERSION, calculate_window_average, convert_pm25_to_aqi
from .dataset import AirQualityDataset, EPA_UNIT_TEXT, SchemaError


def hourly_overlap_summary(
    purpleair: AirQualityDataset, epa: pd.DataFrame, *, feature: str,
) -> dict:
    """Count current-file overlap and inspect shifts against nearby sensor medians.

    For the clock diagnostic, use twelve nearest sensors and 0–500 ug/m3 values.
    Correlation supports a provisional clock check and cannot confirm its origin.
    """
    selected = prepare_epa_hourly(epa)
    positions = purpleair.feature_index(feature)
    coordinates = epa.loc[(epa["State Code"] == "06") & (epa["County Code"] == "075")
                          & (epa["Site Num"] == "0005") & (epa["POC"] == "3")].iloc[0]
    latitude, longitude = float(coordinates["Latitude"]), float(coordinates["Longitude"])
    distance = ((purpleair.latitudes - latitude) ** 2
                + ((purpleair.longitudes - longitude) * np.cos(np.radians(latitude))) ** 2)
    nearest = np.argsort(distance)[:12]
    values = purpleair.values[nearest, :, positions].T
    valid = np.isfinite(values) & (values >= 0) & (values <= 500)
    median = pd.DataFrame(np.where(valid, values, np.nan)).median(axis=1)
    reference = selected.reindex(purpleair.timestamps)
    shifts = {}
    for offset in range(-8, 9):
        shifted = selected["epa_concentration"].reindex(
            purpleair.timestamps + pd.Timedelta(hours=offset),
        ).to_numpy()
        shifts[offset] = float(median.corr(pd.Series(shifted)))
    common = purpleair.timestamps.intersection(pd.DatetimeIndex(epa["utc"]))
    return {
        "feature": feature, "sensor_id": purpleair.sensor_ids[int(nearest[0])],
        "diagnostic_sensor_ids": [purpleair.sensor_ids[int(position)] for position in nearest],
        "purpleair_hours": len(purpleair.timestamps),
        "overlapping_epa_timestamps": len(common),
        "epa_valid_hours": int(reference["epa_valid"].fillna(False).sum()),
        "paired_median_hours": int((median.notna().to_numpy() & reference["epa_concentration"].notna().to_numpy()).sum()),
        "start": str(common.min()), "end": str(common.max()),
        "correlations_by_epa_shift_hours": shifts,
        "provisional_timestamps": True,
    }


def prepare_epa_hourly(
    frame: pd.DataFrame, *, site_id: str = "06-075-0005", poc: str = "3",
) -> pd.DataFrame:
    """Select a PM2.5 stream and expose raw values, quality flags and UTC gaps.

    Finite nonnegative unqualified readings are valid under this initial policy.
    Duplicate or off-hour timestamps require an explicit preprocessing decision.
    """
    sites = frame["State Code"] + "-" + frame["County Code"] + "-" + frame["Site Num"]
    selected = frame.loc[(sites == site_id) & (frame["POC"] == poc)].copy()
    if selected.empty:
        raise SchemaError(f"No EPA observations for {site_id}, POC {poc}")
    if set(selected["Parameter Code"]) != {"88101"} or set(selected["Units of Measure"]) != {EPA_UNIT_TEXT}:
        raise SchemaError("EPA hourly comparison requires parameter 88101 and local-condition mass units")
    times = pd.DatetimeIndex(selected["utc"])
    if str(times.tz) != "UTC" or times.isna().any():
        raise SchemaError("EPA comparison timestamps must be valid UTC times")
    if times.has_duplicates:
        raise SchemaError("Duplicate EPA timestamps require instrument or method selection")
    if not times.equals(times.floor("h")):
        raise SchemaError("Off-hour EPA observations require an explicit alignment rule")
    selected.index = times
    selected = selected.sort_index()
    raw = pd.to_numeric(selected["Sample Measurement"], errors="raise")
    qualifiers = selected["Qualifier"].fillna("").str.strip()
    result = pd.DataFrame({"epa_raw": raw, "epa_flagged": qualifiers.ne("")})
    result["epa_valid"] = np.isfinite(raw) & raw.ge(0) & ~result["epa_flagged"]
    result["epa_concentration"] = raw.where(result["epa_valid"])
    result = result.reindex(pd.date_range(times.min(), times.max(), freq="h", name="utc"))
    result[["epa_valid", "epa_flagged"]] = result[["epa_valid", "epa_flagged"]].fillna(False).astype(bool)
    result.attrs.update(site_id=site_id, poc=poc, units=EPA_UNIT_TEXT)
    return result


def prepare_hourly_comparison(
    purpleair: AirQualityDataset, epa: pd.DataFrame, *, sensor_id: str,
    feature: str, site_id: str = "06-075-0005", poc: str = "3",
) -> pd.DataFrame:
    """Retain each PurpleAir hour and attach the selected EPA UTC observation.

    The caller selects the sensor and PM2.5 measurement definition. Pairing is
    provisional while the PurpleAir timeline remains unconfirmed.
    """
    if feature not in {"pm2.5_alt", "pm2.5_atm", "pm2.5_cf_1"} or purpleair.units[feature] != "ug/m3":
        raise SchemaError("Select a PurpleAir PM2.5 mass feature in ug/m3")
    times = purpleair.timestamps
    if not times.equals(times.floor("h")):
        raise SchemaError("PurpleAir comparison requires observations on UTC hours")
    raw = purpleair.series(sensor_id, feature)
    result = pd.DataFrame({"purpleair_raw": raw})
    result.index.name = "utc"
    result["purpleair_valid"] = np.isfinite(raw) & raw.ge(0)
    result["purpleair_concentration"] = raw.where(result["purpleair_valid"])
    # Preserve supported environmental fields in their original source units.
    for name in ("humidity", "temperature", "pressure"):
        if name not in purpleair.feature_names:
            continue
        readings = purpleair.series(sensor_id, name)
        valid = np.isfinite(readings)
        if name == "humidity":
            valid &= readings.between(0, 100)
        elif name == "pressure":
            valid &= readings.gt(0)
        elif name == "temperature":
            valid &= readings.ge(-459.67)
        result[f"{name}_raw"] = readings
        result[f"{name}_valid"] = valid
        result[name] = readings.where(valid)
    result = result.join(prepare_epa_hourly(epa, site_id=site_id, poc=poc))
    result[["epa_valid", "epa_flagged"]] = result[["epa_valid", "epa_flagged"]].fillna(False).astype(bool)
    result["paired_valid"] = result["purpleair_valid"] & result["epa_valid"]
    result.attrs.update(sensor_id=str(sensor_id), feature=feature, site_id=site_id,
                        poc=poc, provisional_timestamps=True)
    result.attrs["environmental_units"] = {
        name: purpleair.units[name] for name in ("humidity", "temperature", "pressure")
        if name in purpleair.feature_names
    }
    return result


def daily_concentrations(
    hourly: pd.DataFrame, *, local_standard_offset_hours: int = -8,
    min_valid_hours: int = 24,
) -> pd.DataFrame:
    """Summarize each fixed-offset standard day with explicit valid-hour counts.

    The initial SF policy uses UTC-08 throughout the year and 24 valid hours.
    A caller may choose another completeness threshold from 1 to 24.
    """
    if isinstance(min_valid_hours, bool) or not isinstance(min_valid_hours, int) or not 1 <= min_valid_hours <= 24:
        raise ValueError("min_valid_hours must be an integer from 1 to 24")
    times = pd.DatetimeIndex(hourly.index)
    if str(times.tz) != "UTC" or times.isna().any() or times.has_duplicates or not times.is_monotonic_increasing:
        raise SchemaError("Daily aggregation requires unique ordered UTC observations")
    if not times.equals(times.floor("h")):
        raise SchemaError("Daily aggregation requires observations on hourly boundaries")
    local_zone = timezone(timedelta(hours=local_standard_offset_hours))
    local_dates = times.tz_convert(local_zone).tz_localize(None).normalize()
    rows = []
    for date, group in hourly.groupby(local_dates):
        row = {"local_date": date}
        for source in ("purpleair", "epa"):
            values = group[f"{source}_concentration"]
            values = values.where(group[f"{source}_valid"])
            values = values[np.isfinite(values) & values.ge(0)].tolist()
            count = len(values)
            row[f"{source}_valid_hours"] = count
            mean = np.nan
            if count >= min_valid_hours:
                mean = calculate_window_average(values, count)
            row[f"{source}_daily_mean"] = mean
            row[f"{source}_aqi_2024"] = convert_pm25_to_aqi(mean) if np.isfinite(mean) else np.nan
        rows.append(row)
    columns = ["local_date", "purpleair_valid_hours", "purpleair_daily_mean", "purpleair_aqi_2024",
               "epa_valid_hours", "epa_daily_mean", "epa_aqi_2024"]
    result = pd.DataFrame(rows, columns=columns).set_index("local_date")
    if len(result):
        dates = pd.date_range(result.index.min(), result.index.max(), freq="D", name="local_date")
        result = result.reindex(dates)
        counts = ["purpleair_valid_hours", "epa_valid_hours"]
        result[counts] = result[counts].fillna(0).astype(int)
    result.attrs.update(hourly.attrs)
    result.attrs.update(min_valid_hours=min_valid_hours,
                        local_standard_offset_hours=local_standard_offset_hours,
                        aqi_version=AQI_BREAKPOINT_VERSION)
    return result


def compare_daily_pm25(
    summaries: pd.DataFrame, reference: pd.DataFrame, *, sample_duration: str,
    pollutant_standard: str | None, event_type: str | None = None,
    site_id: str = "06-075-0005", poc: str = "3",
) -> pd.DataFrame:
    """Join daily concentrations to one explicitly selected EPA summary type.

    Report source AQI alongside the labelled project 2024 AQI. Source AQI's
    breakpoint basis requires verification before interpreting AQI differences.
    """
    sites = reference["State Code"] + "-" + reference["County Code"] + "-" + reference["Site Num"]
    selected = reference.loc[(sites == site_id) & (reference["POC"] == poc)
                             & reference["Sample Duration"].eq(sample_duration)].copy()
    for column, value in (("Pollutant Standard", pollutant_standard), ("Event Type", event_type)):
        mask = selected[column].isna() if value is None else selected[column].eq(value)
        selected = selected.loc[mask]
    if not selected.empty:
        if set(selected["Parameter Code"]) != {"88101"} or set(selected["Units of Measure"]) != {EPA_UNIT_TEXT}:
            raise SchemaError("Daily PM2.5 comparison requires parameter 88101 and compatible mass units")
    dates = pd.to_datetime(selected["Date Local"])
    if dates.dt.tz is not None or dates.isna().any() or not dates.equals(dates.dt.normalize()):
        raise SchemaError("EPA daily reference must contain local calendar dates")
    if dates.duplicated().any():
        raise SchemaError("Multiple daily records remain after selecting standards, durations and events")
    selected.index = pd.DatetimeIndex(dates, name="local_date")
    result = summaries.join(selected[["Arithmetic Mean", "AQI"]].rename(columns={
        "Arithmetic Mean": "epa_reference_mean", "AQI": "epa_reported_aqi",
    }), how="inner")
    result["epa_reference_mean_raw"] = result["epa_reference_mean"]
    result["epa_reference_valid"] = np.isfinite(result["epa_reference_mean"]) & result["epa_reference_mean"].ge(0)
    result["epa_reference_mean"] = result["epa_reference_mean"].where(result["epa_reference_valid"])
    result["purpleair_reference_difference"] = result["purpleair_daily_mean"] - result["epa_reference_mean"]
    result["epa_reference_difference"] = result["epa_daily_mean"] - result["epa_reference_mean"]
    result.attrs.update(summaries.attrs)
    result.attrs.update(sample_duration=sample_duration, pollutant_standard=pollutant_standard,
                        event_type=event_type, reference_aqi_basis="unverified")
    return result
