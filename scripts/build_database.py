"""Load checksum-verified source CSVs into reproducible DuckDB raw tables."""

import csv
import json
from pathlib import Path

import duckdb

from download_data import ROOT, sha256


FILES = {
    "orders": "olist_orders_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}


def main():
    manifest = json.loads((ROOT / "outputs/source_manifest.json").read_text())
    expected_hashes = {row["name"]: row["sha256"] for row in manifest["files"]}
    with (ROOT / "outputs/raw_inventory.csv").open(newline="") as handle:
        expected_rows = {row["file"]: int(row["rows"]) for row in csv.DictReader(handle)}
    for filename in FILES.values():
        if sha256(ROOT / "data/raw" / filename) != expected_hashes[filename]:
            raise ValueError(f"Source checksum changed: {filename}")

    database = ROOT / "data/processed/olist.duckdb"
    database.parent.mkdir(parents=True, exist_ok=True)
    counts = []
    connection = duckdb.connect(str(database))
    try:
        connection.execute("BEGIN TRANSACTION").fetchall()
        connection.execute("CREATE SCHEMA IF NOT EXISTS raw").fetchall()
        for name, filename in FILES.items():
            # Identifiers come only from the fixed mapping above. Bind paths as
            # values, and preserve source types until explicit transformation.
            connection.execute(
                f'CREATE OR REPLACE TABLE raw."{name}" AS '
                "SELECT * FROM read_csv(?, header=true, all_varchar=true, "
                "nullstr='', sample_size=-1, strict_mode=true, ignore_errors=false)",
                [str(ROOT / "data/raw" / filename)],
            ).fetchall()
            actual = connection.execute(f'SELECT COUNT(*) FROM raw."{name}"').fetchall()[0][0]
            expected = expected_rows[filename]
            if actual != expected:
                raise ValueError(f"Row reconciliation failed for {name}: {actual} != {expected}")
            counts.append({"table": f"raw.{name}", "rows": actual, "source_rows": expected, "status": "PASS"})
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    output = ROOT / "outputs/staging_table_counts.csv"
    with output.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["table", "rows", "source_rows", "status"])
        writer.writeheader()
        writer.writerows(counts)
    for row in counts:
        print(f"{row['table']}: {row['rows']:,} rows, {row['status']}")
    print(f"Database ready: {database}")
    print("Raw files unchanged. Raw database columns remain VARCHAR; empty CSV cells become NULL.")


if __name__ == "__main__":
    main()
