"""Check daily matching exclusions and independently calculated errors."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from airquality.aqi import AQI_BREAKPOINT_VERSION
from airquality.reference_agreement import (
    error_summary,
    export_reference_agreement,
)


def example_validator():
    """Controlled inputs for checking arithmetic, not observed study data."""
    dates = pd.date_range("2022-01-01", periods=4, name="local_date")

    records = pd.DataFrame({
        "purpleair_daily_mean": [10.0, 20.0, np.nan, 30.0],
        "epa_reference_mean": [12.0, 16.0, 5.0, 40.0],
        "purpleair_valid_hours": [24, 24, 0, 23],
        "sensor_id": "147831",
        "purpleair_feature": "pm2.5_atm",
        "reference_site_id": "06-075-0005",
        "reference_poc": "3",
        "parameter_code": "88101",
        "sample_duration": "24-HR BLK AVG",
        "concentration_units": "ug/m3",
        "aqi_version": AQI_BREAKPOINT_VERSION,
        "timestamp_status": "provisional",
    }, index=dates)

    reference = pd.DataFrame({
        "State Code": "06",
        "County Code": "075",
        "Site Num": "0005",
        "POC": "3",
        "Sample Duration": "24-HR BLK AVG",
        "Pollutant Standard": "PM25 24-hour 2012",
        "Event Type": None,
        "Date Local": dates,
    })

    return SimpleNamespace(
        min_valid_hours=24,
        local_standard_offset_hours=-8,
        sensor_id="147831",
        feature="pm2.5_atm",
        site_id="06-075-0005",
        poc="3",
        sample_duration="24-HR BLK AVG",
        pollutant_standard="PM25 24-hour 2012",
        event_type=None,
        reference_daily=reference,
        compare=lambda: records.copy(),
        test_records=records,
    )


class ReferenceAgreementTests(unittest.TestCase):
    def test_known_errors(self):
        # Differences are -2 and 4: MAE=3, RMSE=sqrt(10), bias=1.
        result = error_summary([10, 20], [12, 16])
        self.assertEqual(result["paired_days"], 2)
        self.assertEqual(result["mae"], 3.0)
        self.assertAlmostEqual(result["rmse"], np.sqrt(10))
        self.assertEqual(result["bias"], 1.0)

    def test_exclusions_and_exported_records(self):
        with tempfile.TemporaryDirectory() as directory:
            records, summary = export_reference_agreement(
                example_validator(), directory
            )

            self.assertEqual(
                records["agreement_eligible"].tolist(),
                [True, True, False, False],
            )
            self.assertEqual(summary["paired_days"].tolist(), [2, 2])
            self.assertTrue(
                summary["timestamp_status"].eq("provisional").all()
            )
            self.assertEqual(
                records["period_start_utc"].iloc[0].hour, 8
            )

            saved = pd.read_csv(
                Path(directory) / "daily_agreement_summary.csv"
            )
            self.assertEqual(saved.loc[0, "mae"], 3.0)

            excluded = pd.read_csv(
                Path(directory) / "excluded_daily_records.csv"
            )
            self.assertEqual(len(excluded), 2)
            self.assertTrue(excluded["exclusion_reason"].notna().all())

    def test_duplicate_dates_rejected(self):
        validator = example_validator()
        validator.test_records.index = pd.to_datetime(
            ["2022-01-01"] * 4
        )

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "unique"):
                export_reference_agreement(validator, directory)

    def test_incompatible_units_rejected(self):
        validator = example_validator()
        validator.test_records["concentration_units"] = "ppm"

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "concentration_units"):
                export_reference_agreement(validator, directory)


def test_source_aqi_survives_missing_partner():
    """Retain the target AQI when its reference date is absent."""
    validator = example_validator()
    # Remove an interior reference date while retaining the period endpoints.
    validator.reference_daily = validator.reference_daily.drop(index=1)

    with tempfile.TemporaryDirectory() as directory:
        records, _ = export_reference_agreement(validator, directory)

    day = records.index[1]
    assert pd.notna(records.loc[day, "purpleair_aqi_2024"])
    assert pd.isna(records.loc[day, "epa_reference_aqi_2024"])
    assert pd.isna(records.loc[day, "pm25_aqi_difference_2024"])
    assert not records.loc[day, "agreement_eligible"]


def test_no_eligible_daily_pairs_reports_coverage_error(tmp_path):
    """Explain why agreement cannot be calculated with incomplete days."""
    validator = example_validator()
    validator.test_records["purpleair_valid_hours"] = 23
    with pytest.raises(ValueError, match="No eligible daily PurpleAir/EPA pairs"):
        export_reference_agreement(validator, tmp_path)


def test_aqi_boundaries_and_invalid_inputs():
    from airquality.aqi import (
        calculate_window_average,
        convert_pm25_to_aqi,
    )

    assert convert_pm25_to_aqi(9.0) == 50
    assert convert_pm25_to_aqi(9.1) == 51
    assert convert_pm25_to_aqi(35.4) == 100
    assert convert_pm25_to_aqi(35.5) == 101
    assert convert_pm25_to_aqi(35.4999) == 100
    assert calculate_window_average([15.9] * 24, 24) == 15.9

    with pytest.raises(ValueError):
        calculate_window_average([15.9] * 23, 24)
    with pytest.raises(ValueError):
        convert_pm25_to_aqi(-0.4)
    with pytest.raises(ValueError):
        convert_pm25_to_aqi(float("nan"))
    with pytest.raises(TypeError):
        convert_pm25_to_aqi("15.9")


if __name__ == "__main__":
    unittest.main()
