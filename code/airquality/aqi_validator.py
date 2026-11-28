"""Daily PM2.5 comparison through composition with AirQualityDataset.

Author: Christina Bennett
Group: 21, CPE551

Uses the existing hourly alignment and daily comparison functions.
PurpleAir-dependent comparisons remain provisional because its source
timestamps have not been independently confirmed.
"""

import pandas as pd

from .aqi import AQI_BREAKPOINT_VERSION
from .dataset import AirQualityDataset
from .preprocessing import (
    prepare_hourly_comparison,
    daily_concentrations,
    compare_daily_pm25,
)


class AQIValidator:
    """Contain a dataset and daily references and produce comparison records.

    The dataset instance is retained directly, demonstrating composition.
    Reference records are copied so validation does not modify caller data.
    """

    def __init__(
        self,
        dataset,
        reference_daily,
        *,
        sensor_id,
        feature,
        sample_duration,
        pollutant_standard,
        event_type,
        site_id="06-075-0005",
        poc="3",
    ):
        """Initialize the dataset, reference records, and matching settings.

        Args:
            dataset: Loaded PurpleAir AirQualityDataset instance.
            reference_daily: EPA daily measurement DataFrame.
            sensor_id: Target PurpleAir sensor identifier.
            feature: Selected PurpleAir PM2.5 feature.
            sample_duration: Exact EPA daily sample-duration label.
            pollutant_standard: Exact standard label, or None for missing.
            event_type: Exact event label, or None for missing.
            site_id: EPA reference station identifier.
            poc: EPA reference instrument identifier.

        None selects missing metadata in the existing comparison function;
        it does not mean all standards or all event types.
        """
        if not isinstance(dataset, AirQualityDataset):
            raise TypeError("dataset must be an AirQualityDataset instance.")
        if not isinstance(reference_daily, pd.DataFrame):
            raise TypeError("reference_daily must be a pandas DataFrame.")

        required_columns = {
            "State Code", "County Code", "Site Num", "POC",
            "Parameter Code", "Units of Measure", "Date Local",
            "Sample Duration", "Pollutant Standard", "Event Type",
            "Arithmetic Mean", "AQI",
        }
        missing = required_columns.difference(reference_daily.columns)
        if missing:
            raise ValueError(
                f"Daily reference is missing columns: {sorted(missing)}"
            )

        if feature not in {"pm2.5_alt", "pm2.5_atm", "pm2.5_cf_1"}:
            raise ValueError("Select a supported PurpleAir PM2.5 feature.")
        dataset.sensor_index(sensor_id)
        dataset.feature_index(feature)
        if dataset.units[feature] != "ug/m3":
            raise ValueError("The PurpleAir feature must use ug/m3.")

        for name, value in (
            ("sample_duration", sample_duration),
            ("site_id", site_id),
            ("poc", poc),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a nonempty string.")

        for name, value in (
            ("pollutant_standard", pollutant_standard),
            ("event_type", event_type),
        ):
            if value is not None and not isinstance(value, str):
                raise TypeError(f"{name} must be a string or None.")

        self.dataset = dataset
        self.reference_daily = reference_daily.copy(deep=True)
        self.sensor_id = str(sensor_id)
        self.feature = feature
        self.site_id = site_id
        self.poc = poc
        self.sample_duration = sample_duration
        self.pollutant_standard = pollutant_standard
        self.event_type = event_type

        # The project's initial daily policy requires all 24 valid hours.
        self.min_valid_hours = 24
        self.local_standard_offset_hours = -8
        self.aqi_version = AQI_BREAKPOINT_VERSION

        self.hourly_records = None
        self.daily_records = None
        self.comparison_records = None

    def prepare_daily(self, epa_hourly):
        """Align loaded EPA hours and aggregate fixed UTC-08 standard days.

        The supplied EPA DataFrame must be the output of the existing
        hourly loader, including its UTC and measurement metadata columns.
        """
        if not isinstance(epa_hourly, pd.DataFrame):
            raise TypeError("epa_hourly must be a pandas DataFrame.")

        self.hourly_records = prepare_hourly_comparison(
            self.dataset,
            epa_hourly,
            sensor_id=self.sensor_id,
            feature=self.feature,
            site_id=self.site_id,
            poc=self.poc,
        )
        self.daily_records = daily_concentrations(
            self.hourly_records,
            local_standard_offset_hours=self.local_standard_offset_hours,
            min_valid_hours=self.min_valid_hours,
        )
        # A new preparation invalidates any earlier comparison results.
        self.comparison_records = None
        return self.daily_records.copy(deep=True)

    def compare(self):
        """Match prepared daily records to the selected EPA daily stream.

        Source-reported AQI and project-derived AQI remain separate.
        This method does not treat overall county AQI as a PM2.5 reference.
        """
        if self.daily_records is None:
            raise ValueError("Call prepare_daily(epa_hourly) before compare().")

        result = compare_daily_pm25(
            self.daily_records,
            self.reference_daily,
            sample_duration=self.sample_duration,
            pollutant_standard=self.pollutant_standard,
            event_type=self.event_type,
            site_id=self.site_id,
            poc=self.poc,
        )

        # Retain daily rows even when no selected reference record matches.
        result = result.reindex(self.daily_records.index)
        for column in self.daily_records.columns:
            result[column] = self.daily_records[column]

        # Store identifiers in columns so they survive CSV export.
        result["sensor_id"] = self.sensor_id
        result["purpleair_feature"] = self.feature
        result["reference_site_id"] = self.site_id
        result["reference_poc"] = self.poc
        result["parameter_code"] = "88101"
        result["sample_duration"] = self.sample_duration
        result["pollutant_standard"] = self.pollutant_standard
        result["event_type"] = self.event_type
        result["concentration_units"] = "ug/m3"
        result["aqi_version"] = self.aqi_version
        result["timestamp_status"] = "provisional"
        result["reference_aqi_basis"] = "unverified"

        result.attrs.update(self.daily_records.attrs)
        self.comparison_records = result
        return result.copy(deep=True)

    def __str__(self):
        """Identify the contained dataset and selected reference stream."""
        return (
            f"AQIValidator(dataset={self.dataset.source}, "
            f"sensor={self.sensor_id}, feature={self.feature}, "
            f"reference={self.site_id}, POC={self.poc})"
        )