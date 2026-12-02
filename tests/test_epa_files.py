"""Test epa files."""

import zipfile

import pytest

from airquality import SchemaError, read_epa_file_names
from sync_epa import sync_epa_files


def write_inventory(path, archive_name="AQI by County 2022.zip") -> None:
    """Write a minimal EPA source inventory for filename tests."""
    path.write_text(
        "## 1. [Exact Archive/ Internal File Names]\n"
        f"[1] ` {archive_name} ` the contents within this zip are ` daily_aqi_by_county_2022.csv `\n"
        "## 2. [Sizes]\n"
        "[1] ` unrelated.zip ` contains ` unrelated.csv `\n"
    )


def test_inventory_uses_authoritative_archive_names():
    """Resolve supplied CSV names to the ZIP names in the source inventory."""
    file_names = read_epa_file_names()
    assert len(file_names) == 8
    assert file_names["daily_aqi_by_county_2022.csv"] == "AQI by County 2022.zip"
    assert file_names["hourly_88101_2023_sf.csv"] == "hourly_88101_2023_sf.zip"


def test_inventory_only_reads_filename_section(tmp_path):
    """Ignore filename mentions outside the inventory section."""
    path = tmp_path / "inventory.md"
    write_inventory(path)
    assert read_epa_file_names(path) == {
        "daily_aqi_by_county_2022.csv": "AQI by County 2022.zip",
    }


def test_inventory_rejects_missing_names(tmp_path):
    """Reject inventory text without usable archive and member names."""
    path = tmp_path / "inventory.md"
    path.write_text("No file list yet")
    with pytest.raises(SchemaError, match="no ZIP/CSV"):
        read_epa_file_names(path)


def test_packaged_validation_is_repeatable(tmp_path):
    """Verify the existing data package twice with the same result."""
    inventory = tmp_path / "inventory.md"
    write_inventory(inventory)
    folder = tmp_path / "data" / "epa"
    folder.mkdir(parents=True)
    path = folder / "AQI by County 2022.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("daily_aqi_by_county_2022.csv", "Date,AQI\n2022-01-01,23\n")
    original_bytes = path.read_bytes()
    sync_epa_files(tmp_path / "data", inventory)
    sync_epa_files(tmp_path / "data", inventory)
    assert path.read_bytes() == original_bytes
    assert not list(folder.glob("*.csv"))


def test_missing_package_does_not_download_or_create_files(tmp_path):
    """Report absent archives without fabricating local replacements."""
    inventory = tmp_path / "inventory.md"
    write_inventory(inventory)
    with pytest.raises(FileNotFoundError, match="pull the latest"):
        sync_epa_files(tmp_path / "data", inventory)
    assert not (tmp_path / "data").exists()


def test_original_hourly_sources_are_not_loaded_alongside_subsets(tmp_path):
    """Use the packaged county subsets without also loading national hourly files."""
    path = tmp_path / "inventory.md"
    path.write_text(
        "## 1. Files\n"
        "[1] ` hourly_88101_2022.zip ` contains ` hourly_88101_2022.csv `\n"
        "[2] ` hourly_88101_2022_sf.zip ` contains ` hourly_88101_2022_sf.csv `\n"
        "## 2. Sizes\n"
    )
    assert read_epa_file_names(path) == {
        "hourly_88101_2022_sf.csv": "hourly_88101_2022_sf.zip",
    }
