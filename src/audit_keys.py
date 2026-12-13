"""Audit table grain, candidate keys and core foreign-key relationships.

This script reads the source files without modifying or cleaning them.
"""

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "orders": "olist_orders_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "products": "olist_products_dataset.csv",
}
KEYS = {
    "orders": ["order_id"],
    "items": ["order_id", "order_item_id"],
    "customers": ["customer_id"],
    "sellers": ["seller_id"],
    "products": ["product_id"],
}
GRAINS = {
    "orders": "One order",
    "items": "One item record within an order",
    "customers": "One order-associated customer record; not a unique person",
    "sellers": "One seller",
    "products": "One product",
}


def audit_key(table: str, data: pd.DataFrame, keys: list[str]) -> dict:
    missing = int(data[keys].isna().any(axis=1).sum())
    # keep=False counts every row involved in a duplicated key.
    duplicates = int(data.duplicated(subset=keys, keep=False).sum())
    return {
        "table": table,
        "candidate_key": " + ".join(keys),
        "rows": len(data),
        "rows_with_missing_key": missing,
        "rows_in_duplicate_keys": duplicates,
        "status": "PASS" if missing == 0 and duplicates == 0 else "FAIL",
    }


def audit_reference(child_name, child, child_key, parent_name, parent, parent_key):
    values = child[child_key]
    missing = int(values.isna().sum())
    # Check missing child keys separately from non-null unmatched keys.
    unmatched = int((values.notna() & ~values.isin(parent[parent_key].dropna())).sum())
    return {
        "relationship": f"{child_name}.{child_key} -> {parent_name}.{parent_key}",
        "child_rows": len(child),
        "missing_child_key_rows": missing,
        "unmatched_child_rows": unmatched,
        "status": "PASS" if missing == 0 and unmatched == 0 else "FAIL",
    }


def build_reports(raw: Path) -> dict[str, pd.DataFrame]:
    tables = {name: pd.read_csv(raw / filename, dtype="string") for name, filename in FILES.items()}
    grain = pd.DataFrame([
        {"table": name, "expected_grain": GRAINS[name], "rows": len(data), "columns": len(data.columns)}
        for name, data in tables.items()
    ])
    keys = pd.DataFrame([audit_key(name, tables[name], columns) for name, columns in KEYS.items()])
    relationships = [
        ("orders", "customer_id", "customers", "customer_id"),
        ("items", "order_id", "orders", "order_id"),
        ("items", "seller_id", "sellers", "seller_id"),
        ("items", "product_id", "products", "product_id"),
    ]
    references = pd.DataFrame([
        audit_reference(child, tables[child], child_key, parent, tables[parent], parent_key)
        for child, child_key, parent, parent_key in relationships
    ])
    orders, items = tables["orders"], tables["items"]
    linked_items = items.loc[items["order_id"].isin(orders["order_id"].dropna())]
    seller_counts = linked_items.groupby("order_id")["seller_id"].nunique()
    coverage = pd.DataFrame([
        {"metric": "order_rows", "count": len(orders)},
        {"metric": "item_rows", "count": len(items)},
        {"metric": "distinct_order_ids_in_items", "count": items["order_id"].nunique()},
        {"metric": "order_rows_without_items", "count": int((~orders["order_id"].isin(items["order_id"].dropna())).sum())},
        {"metric": "linked_orders_with_one_known_seller", "count": int(seller_counts.eq(1).sum())},
        {"metric": "linked_orders_with_multiple_known_sellers", "count": int(seller_counts.gt(1).sum())},
        {"metric": "linked_orders_without_known_seller", "count": int(seller_counts.eq(0).sum())},
    ])
    return {"table_grain": grain, "primary_keys": keys, "foreign_keys": references, "order_structure": coverage}


def main() -> None:
    reports = build_reports(ROOT / "data" / "raw")
    output = ROOT / "outputs" / "quality"
    output.mkdir(parents=True, exist_ok=True)
    failed = False
    for name, report in reports.items():
        report.to_csv(output / f"{name}.csv", index=False)
        print(f"\n{name.upper()}")
        print(report.to_string(index=False))
        if "status" in report and report["status"].ne("PASS").any():
            failed = True
    print(f"\nReports saved to {output}")
    if failed:
        raise SystemExit("Key or reference violations found. Inspect reports before building joins.")
    print("Core key checks passed. Missingness and timestamp audits are still required.")


if __name__ == "__main__":
    main()
