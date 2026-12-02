"""Test preprocessing."""

import numpy as np
import pandas as pd
import pytest

from airquality import AirQualityDataset, SchemaError
from airquality.aqi import convert_pm25_to_aqi
from airquality.preprocessing import (
    compare_daily_pm25, daily_concentrations, prepare_epa_hourly, prepare_hourly_comparison,
)


def examples(start="2022-06-01 08:00", hours=24):
    """Create paired PurpleAir and EPA fixtures on a shared hourly grid."""
    times = pd.date_range(start, periods=hours, freq="h", tz="UTC")
    dataset = AirQualityDataset(
        np.full((1, hours, 1), 12.5), ["100"], [37.77], [-122.4], times,
        ["pm2.5_atm"], {"pm2.5_atm": "ug/m3"}, "test",
    )
    epa = pd.DataFrame({
        "State Code": "06", "County Code": "075", "Site Num": "0005", "POC": "3",
        "Parameter Code": "88101", "Units of Measure": "Micrograms/cubic meter (LC)",
        "Sample Measurement": 9.0, "Qualifier": "", "utc": times,
    })
    return dataset, epa


def test_hourly_keeps_raw_spikes_and_masks_invalid_values_without_mutation():
    """Retain source spikes, flag invalid readings and preserve the original inputs."""
    pa, epa = examples(hours=3)
    pa.values[0, :, 0] = [800, -1, 12.5]
    epa.loc[0, "Sample Measurement"] = -2
    epa.loc[2, "Qualifier"] = "V"
    original = epa.copy(deep=True)
    result = prepare_hourly_comparison(pa, epa, sensor_id="100", feature="pm2.5_atm")
    assert result["purpleair_raw"].tolist() == [800, -1, 12.5]
    assert result["purpleair_concentration"].iloc[0] == 800
    assert np.isnan(result["purpleair_concentration"].iloc[1])
    assert result["epa_raw"].iloc[0] == -2
    assert result["epa_valid"].tolist() == [False, True, False]
    assert result["epa_flagged"].tolist() == [False, False, True]
    assert result.attrs["provisional_timestamps"]
    pd.testing.assert_frame_equal(epa, original)


def test_missing_hours_are_visible():
    """Represent absent hourly observations on the aligned timeline."""
    pa, epa = examples(hours=3)
    result = prepare_hourly_comparison(pa, epa.drop(index=1), sensor_id="100", feature="pm2.5_atm")
    assert len(result) == 3
    assert result["paired_valid"].tolist() == [True, False, True]
    assert np.isnan(result["epa_raw"].iloc[1])


def test_environmental_fields_keep_raw_values_units_and_missingness():
    """Keep raw environmental values alongside units and validity flags."""
    base, epa = examples(hours=3)
    values = np.array([[[12.5, -233, 65, 1000], [13, 50, np.nan, -1], [14, 101, 68, 1010]]])
    dataset = AirQualityDataset(
        values, base.sensor_ids, base.latitudes, base.longitudes, base.timestamps,
        ["pm2.5_atm", "humidity", "temperature", "pressure"],
        {"pm2.5_atm": "ug/m3", "humidity": "percent", "temperature": "degF", "pressure": "millibar"},
        "test",
    )
    result = prepare_hourly_comparison(dataset, epa, sensor_id="100", feature="pm2.5_atm")
    assert result["humidity_raw"].tolist() == [-233, 50, 101]
    assert result["humidity_valid"].tolist() == [False, True, False]
    assert result["humidity"].iloc[1] == 50
    assert np.isnan(result["temperature"].iloc[1])
    assert not result["pressure_valid"].iloc[1]
    assert result.attrs["environmental_units"]["temperature"] == "degF"
    np.testing.assert_array_equal(dataset.values, values)


@pytest.mark.parametrize("problem", ["duplicate", "off_hour", "unit"])
def test_ambiguous_or_incompatible_hourly_inputs_are_rejected(problem):
    """Reject duplicate keys, incompatible streams and misaligned timestamps."""
    _, epa = examples(hours=2)
    if problem == "duplicate":
        epa.loc[1, "utc"] = epa.loc[0, "utc"]
    elif problem == "off_hour":
        epa["utc"] += pd.Timedelta(minutes=26)
    else:
        epa["Units of Measure"] = "Parts per billion"
    with pytest.raises(SchemaError):
        prepare_epa_hourly(epa)


def test_daily_summer_uses_fixed_standard_time_and_christina_aqi():
    """Use fixed UTC-08 summer days and the project's daily AQI conversion."""
    pa, epa = examples()
    hourly = prepare_hourly_comparison(pa, epa, sensor_id="100", feature="pm2.5_atm")
    result = daily_concentrations(hourly)
    assert result.index.tolist() == [pd.Timestamp("2022-06-01")]
    assert result["purpleair_valid_hours"].iloc[0] == 24
    assert result["purpleair_daily_mean"].iloc[0] == 12.5
    assert result["purpleair_aqi_2024"].iloc[0] == convert_pm25_to_aqi(12.5)
    assert result["epa_aqi_2024"].iloc[0] == 50
    assert result.attrs["local_standard_offset_hours"] == -8


def test_incomplete_daily_windows_have_counts_and_missing_means():
    """Keep daily coverage counts and withhold incomplete daily means."""
    pa, epa = examples()
    hourly = prepare_hourly_comparison(pa, epa.iloc[:-1], sensor_id="100", feature="pm2.5_atm")
    daily = daily_concentrations(hourly)
    assert daily["epa_valid_hours"].iloc[0] == 23
    assert np.isnan(daily["epa_daily_mean"].iloc[0])
    assert np.isnan(daily["epa_aqi_2024"].iloc[0])
    assert daily["purpleair_daily_mean"].iloc[0] == 12.5
    assert daily_concentrations(hourly, min_valid_hours=23)["epa_daily_mean"].iloc[0] == 9


def test_daily_reference_selection_keeps_standards_separate():
    """Select one compatible reference standard for daily comparison."""
    pa, epa = examples()
    daily = daily_concentrations(prepare_hourly_comparison(pa, epa, sensor_id="100", feature="pm2.5_atm"))
    reference = pd.DataFrame({
        "State Code": ["06", "06"], "County Code": "075", "Site Num": "0005", "POC": "3",
        "Parameter Code": "88101", "Units of Measure": "Micrograms/cubic meter (LC)",
        "Sample Duration": ["24-HR BLK AVG", "1 HOUR"],
        "Pollutant Standard": ["PM25 24-hour 2012", None], "Event Type": None,
        "Date Local": pd.Timestamp("2022-06-01"), "Arithmetic Mean": [9.0, 99.0], "AQI": [50, 150],
    })
    result = compare_daily_pm25(daily, reference, sample_duration="24-HR BLK AVG",
                               pollutant_standard="PM25 24-hour 2012")
    assert len(result) == 1
    assert result["epa_reference_mean"].iloc[0] == 9
    assert result["purpleair_reference_difference"].iloc[0] == 3.5
    assert result.attrs["reference_aqi_basis"] == "unverified"
    with pytest.raises(SchemaError, match="Multiple daily"):
        compare_daily_pm25(daily, pd.concat([reference, reference]), sample_duration="24-HR BLK AVG",
                           pollutant_standard="PM25 24-hour 2012")
    reference.loc[0, "Arithmetic Mean"] = -2
    result = compare_daily_pm25(daily, reference, sample_duration="24-HR BLK AVG",
                               pollutant_standard="PM25 24-hour 2012")
    assert result["epa_reference_mean_raw"].iloc[0] == -2
    assert not result["epa_reference_valid"].iloc[0]
    assert np.isnan(result["purpleair_reference_difference"].iloc[0])
