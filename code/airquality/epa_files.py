"""Read archive names from Christina's EPA source inventory."""

from pathlib import Path
import re

from .dataset import SchemaError

INVENTORY_PATH = Path(__file__).resolve().parents[2] / "epa_inventory" / "epa_source_inventory.md"


def read_epa_file_names(path: str | Path = INVENTORY_PATH) -> dict[str, str]:
    """Map supplied CSV names to ZIP names, excluding national hourly sources."""
    text = Path(path).read_text(encoding="utf-8").split("## 2.", 1)[0]
    pattern = r"\[\d+\]\s*`\s*([^`]+?\.zip)\s*`[^\n]*?`\s*([^`]+?\.csv)\s*`"
    file_names = {}
    for archive_name, csv_name in re.findall(pattern, text):
        archive_name, csv_name = archive_name.strip(), csv_name.strip()
        if Path(archive_name).name != archive_name or Path(csv_name).name != csv_name:
            raise SchemaError("EPA inventory filenames must not include directories")
        if csv_name in file_names or archive_name in file_names.values():
            raise SchemaError("EPA inventory contains duplicate filenames")
        file_names[csv_name] = archive_name
    if not file_names:
        raise SchemaError("EPA inventory section 1 has no ZIP/CSV filename pairs")
    # Nationwide hourly sources document provenance; load only supplied SF subsets.
    return {csv: archive for csv, archive in file_names.items()
            if not csv.startswith("hourly_") or csv.endswith("_sf.csv")}
