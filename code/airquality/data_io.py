"""Export tables, metadata and checksums."""

import hashlib
import json
from pathlib import Path

import pandas as pd


def file_digest(path: Path) -> str:
    """Hash a file in blocks."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_table(frame: pd.DataFrame, path: Path, *, index: bool = True) -> dict:
    """Save rows and metadata; never overwrite source files."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=index)
    info = {"rows": len(frame), "columns": list(frame.columns),
            "index_names": list(frame.index.names) if index else [],
            "attributes": frame.attrs, "sha256": file_digest(path),
            "null_policy": "blank CSV fields are missing; never filled"}
    path.with_suffix(".metadata.json").write_text(json.dumps(info, indent=2, default=str) + "\n")
    return info


def source_inventory(data_folder: Path) -> dict:
    """List packaged inputs and their checksums."""
    folder = Path(data_folder)
    purpleair = folder / "PurpleAirSF-1H"
    files = [purpleair / name for name in ("data.npz", "IDs.json", "sensor_loc.csv")]
    files += sorted((folder / "epa").glob("*.zip"), key=lambda path: path.name)
    if len(files) != 11:
        raise FileNotFoundError("Expected three PurpleAir inputs and eight packaged EPA ZIPs")
    return {"algorithm": "sha256", "files": [
        {"path": path.relative_to(folder).as_posix(), "bytes": path.stat().st_size,
         "sha256": file_digest(path)} for path in files
    ]}


def export_prepared_tables(hourly, daily, comparison, output_folder: Path) -> dict:
    """Export aligned and daily tables."""
    folder = Path(output_folder)
    return {name: write_table(frame, folder / f"{name}.csv") for name, frame in (
        ("hourly_aligned", hourly), ("daily_concentrations", daily),
        ("daily_reference_comparison", comparison),
    )}


def verify_sources(folder: Path):
    """Reject missing, added or changed packaged inputs."""
    expected = json.loads((folder / "source_manifest.json").read_text())["inventory"]
    actual = source_inventory(folder)
    expected_files = [{**entry, "path": entry["path"].replace("\\", "/")} for entry in expected["files"]]
    if (expected["algorithm"] != actual["algorithm"]
            or sorted(expected_files, key=lambda entry: entry["path"])
            != sorted(actual["files"], key=lambda entry: entry["path"])):
        raise ValueError("Packaged data differs from data/source_manifest.json")
    print(f"Verified {len(actual['files'])} packaged real-data files (SHA-256)")
