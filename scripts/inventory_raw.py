"""Describe original CSVs without cleaning, joining or changing their contents."""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

from download_data import EXPECTED_FILES, RAW, ROOT, sha256


def main() -> None:
    missing = sorted(name for name in EXPECTED_FILES if not (RAW / name).is_file())
    if missing:
        raise SystemExit("Missing original CSVs. First run scripts/download_data.py.\n" + "\n".join(missing))
    manifest_path = ROOT / "outputs" / "source_manifest.json"
    if not manifest_path.is_file():
        raise SystemExit("Source manifest missing. Import the original ZIP using scripts/download_data.py.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    original_hashes = {item["name"]: item["sha256"] for item in manifest["files"]}
    inventory = []
    for name in sorted(EXPECTED_FILES):
        path = RAW / name
        digest = sha256(path)
        if digest != original_hashes.get(name):
            raise SystemExit(f"Original file checksum changed: {name}. No inventory written.")
        row_count = 0
        malformed_rows = 0
        min_purchase = max_purchase = None
        invalid_purchase_dates = 0
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle)
            columns = next(reader)
            purchase_index = columns.index("order_purchase_timestamp") if "order_purchase_timestamp" in columns else None
            for row in reader:
                row_count += 1
                if len(row) != len(columns):
                    malformed_rows += 1
                    continue
                if purchase_index is not None:
                    try:
                        timestamp = datetime.fromisoformat(row[purchase_index])
                    except ValueError:
                        invalid_purchase_dates += 1
                        continue
                    min_purchase = timestamp if min_purchase is None else min(min_purchase, timestamp)
                    max_purchase = timestamp if max_purchase is None else max(max_purchase, timestamp)
        inventory.append({
            "file": name, "rows": row_count, "column_count": len(columns),
            "columns": " | ".join(columns), "malformed_rows": malformed_rows,
            "purchase_min": min_purchase.isoformat(sep=" ") if min_purchase else "",
            "purchase_max": max_purchase.isoformat(sep=" ") if max_purchase else "",
            "invalid_purchase_dates": invalid_purchase_dates if purchase_index is not None else "",
            "sha256": digest,
        })
        print(f"{name}: {row_count:,} rows, {len(columns)} columns, {malformed_rows} malformed rows")
    output = ROOT / "outputs" / "raw_inventory.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(inventory[0]))
        writer.writeheader()
        writer.writerows(inventory)
    print(f"Saved {output}")
    print("Inventory complete. This is not yet a data-quality approval.")


if __name__ == "__main__":
    main()
