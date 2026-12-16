"""Check exported missing values, metadata and source preservation."""

import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from airquality.data_io import export_prepared_tables, source_inventory, verify_sources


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


def test_verify_sources_uses_portable_paths_and_ignores_manifest_order(tmp_path):
    """Verify POSIX paths and byte checksums regardless of manifest order."""
    paths = ["PurpleAirSF-1H/data.npz", "PurpleAirSF-1H/IDs.json", "PurpleAirSF-1H/sensor_loc.csv"]
    paths += [f"epa/{name}.zip" for name in ("AQI", "hourly", "PM2.5", "PMc", "a", "b", "c", "d")]
    for name in paths:
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(name.encode())

    inventory = source_inventory(tmp_path)
    assert [entry["path"] for entry in inventory["files"]] == paths[:3] + sorted(paths[3:])
    inventory["files"].reverse()
    (tmp_path / "source_manifest.json").write_text(json.dumps({"inventory": inventory}))
    verify_sources(tmp_path)

    (tmp_path / "epa/AQI.zip").write_bytes(b"epa/aqi.zip")
    with pytest.raises(ValueError, match="Packaged data differs"):
        verify_sources(tmp_path)
