"""Check exported missing values, metadata and source preservation."""

import hashlib
import json

import numpy as np
import pandas as pd

from airquality.data_io import export_prepared_tables


def test_prepared_exports_preserve_missing_values_and_metadata(tmp_path):
    """Round-trip exported tables and inspect nulls and their metadata."""
    times = pd.date_range("2022-01-01", periods=2, freq="h", tz="UTC", name="utc")
    hourly = pd.DataFrame({"concentration": [10., np.nan]}, index=times)
    hourly.attrs.update(units="ug/m3", timestamp_status="provisional")
    original = hourly.copy(deep=True)
    daily = hourly.iloc[:1].copy()
    comparison = daily.assign(reference=11.)
    output = tmp_path / "prepared"

    report = export_prepared_tables(hourly, daily, comparison, output)

    assert set(report) == {"hourly_aligned", "daily_concentrations", "daily_reference_comparison"}
    restored = pd.read_csv(output / "hourly_aligned.csv", index_col="utc", parse_dates=["utc"])
    pd.testing.assert_frame_equal(restored, original, check_freq=False)
    pd.testing.assert_frame_equal(hourly, original)
    for name, rows in (("hourly_aligned", 2), ("daily_concentrations", 1),
                       ("daily_reference_comparison", 1)):
        metadata = json.loads((output / f"{name}.metadata.json").read_text())
        assert metadata["rows"] == rows
        assert metadata["attributes"] == hourly.attrs
        assert metadata["sha256"] == hashlib.sha256((output / f"{name}.csv").read_bytes()).hexdigest()
