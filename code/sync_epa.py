"""Validate the eight EPA ZIPs supplied under data/epa/, without downloading copies."""

from pathlib import Path
import zipfile

from airquality import SchemaError
from airquality.epa_files import read_epa_file_names


def check_epa_zip(path: Path, csv_name: str) -> None:
    """Check the internal filename without extracting the CSV."""
    with zipfile.ZipFile(path) as archive:
        if archive.namelist() != [csv_name]:
            raise SchemaError(f"{path.name} must contain only {csv_name}")


def sync_epa_files(data_folder: Path, inventory_path: Path) -> None:
    """Check packaged data; missing files must be obtained by pulling the repo."""
    for csv_name, archive_name in read_epa_file_names(inventory_path).items():
        path = data_folder / "epa" / archive_name
        if not path.is_file():
            raise FileNotFoundError(f"Missing {path}; pull the latest repository data/epa/ files")
        check_epa_zip(path, csv_name)
        print(f"Available: {archive_name}")


if __name__ == "__main__":
    project_folder = Path(__file__).resolve().parents[1]
    sync_epa_files(project_folder / "data", project_folder / "epa_inventory/epa_source_inventory.md")
