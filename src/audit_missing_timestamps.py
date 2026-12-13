"""Audit missing values, event timestamps and orders without item records.

Raw CSVs are never modified. Aggregate reports are suitable for the repository;
record-level investigation files are written under the Git-ignored interim path.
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
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}
ORDER_TIMES = [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
]


def missing_mask(values: pd.Series) -> pd.Series:
    """Count null, empty and whitespace-only cells; retain literal NA labels."""
    return values.isna() | values.str.strip().eq("").fillna(False)


def parse_time(values: pd.Series) -> pd.Series:
    """Parse source wall-clock timestamps without assuming a timezone."""
    return pd.to_datetime(
        values.mask(missing_mask(values)),
        format="%Y-%m-%d %H:%M:%S",
        errors="coerce",
    )


def profile_missing(table: str, data: pd.DataFrame) -> list[dict]:
    result = []
    for column in data.columns:
        count = int(missing_mask(data[column]).sum())
        result.append({
            "table": table, "column": column, "rows": len(data),
            "missing_count": count,
            "missing_pct": round(100 * count / len(data), 4) if len(data) else None,
        })
    return result


def describe_time(table, column, values, parsed):
    missing = missing_mask(values)
    return {
        "table": table, "column": column, "rows": len(values),
        "source_missing_count": int(missing.sum()),
        "parse_failure_count": int((~missing & parsed.isna()).sum()),
        "parsed_count": int(parsed.notna().sum()),
        "minimum_timestamp": parsed.min(), "maximum_timestamp": parsed.max(),
    }


def build_reports(raw: Path):
    missing_rows, tables = [], {}
    for name, filename in FILES.items():
        # Preserve raw strings. In particular, do not interpret literal NA text
        # as missing or replace dates in the original source files.
        frame = pd.read_csv(raw / filename, dtype="string", keep_default_na=False)
        missing_rows.extend(profile_missing(name, frame))
        if name in {"orders", "items", "payments", "reviews"}:
            tables[name] = frame

    orders, items = tables["orders"], tables["items"]
    if missing_mask(orders["order_id"]).any() or orders["order_id"].duplicated().any():
        raise ValueError("Orders must have non-missing, unique order_id values. Run the key audit first.")
    parsed = pd.DataFrame({column: parse_time(orders[column]) for column in ORDER_TIMES})
    shipping_time = parse_time(items["shipping_limit_date"])
    parse_rows = [describe_time("orders", column, orders[column], parsed[column]) for column in ORDER_TIMES]
    parse_rows.append(describe_time("items", "shipping_limit_date", items["shipping_limit_date"], shipping_time))

    status_rows = []
    for status, group in orders.groupby("order_status", dropna=False):
        for column in ORDER_TIMES:
            raw_missing = missing_mask(group[column])
            parsed_group = parsed.loc[group.index, column]
            count = int(raw_missing.sum())
            status_rows.append({
                "order_status": status, "column": column, "orders": len(group),
                "source_missing_count": count,
                "missing_pct_within_status": round(100 * count / len(group), 4),
                "parse_failure_count": int((~raw_missing & parsed_group.isna()).sum()),
            })

    rule_rows, exception_frames = [], []

    def check_rule(name, start, end, identifiers, date_only=False):
        # Missing/unparseable values cannot prove or disprove chronology.
        left = start.dt.normalize() if date_only else start
        right = end.dt.normalize() if date_only else end
        eligible = left.notna() & right.notna()
        issues = eligible & right.lt(left)
        evaluated = int(eligible.sum())
        issue_count = int(issues.sum())
        rule_rows.append({
            "check": name, "rows": len(start), "evaluated_rows": evaluated,
            "not_evaluated_rows": int((~eligible).sum()), "issue_count": issue_count,
            "issue_pct_of_evaluated": round(100 * issue_count / evaluated, 4) if evaluated else None,
            "status": "REVIEW" if issue_count else ("NO_ISSUES_OBSERVED" if evaluated else "NOT_EVALUATED"),
        })
        if issue_count:
            detail = identifiers.loc[issues].copy()
            detail["check"] = name
            detail["start_timestamp"] = start.loc[issues]
            detail["end_timestamp"] = end.loc[issues]
            exception_frames.append(detail)

    pairs = [
        ("approval_before_purchase", "order_purchase_timestamp", "order_approved_at"),
        ("handover_before_purchase", "order_purchase_timestamp", "order_delivered_carrier_date"),
        ("handover_before_approval", "order_approved_at", "order_delivered_carrier_date"),
        ("delivery_before_purchase", "order_purchase_timestamp", "order_delivered_customer_date"),
        ("delivery_before_approval", "order_approved_at", "order_delivered_customer_date"),
        ("delivery_before_handover", "order_delivered_carrier_date", "order_delivered_customer_date"),
    ]
    identifiers = orders[["order_id", "order_status"]]
    for name, start, end in pairs:
        check_rule(name, parsed[start], parsed[end], identifiers)
    check_rule(
        "promised_date_before_purchase_date",
        parsed["order_purchase_timestamp"], parsed["order_estimated_delivery_date"],
        identifiers, date_only=True,
    )

    # The order-level handover timestamp is not assigned to individual items.
    item_dates = items[["order_id", "order_item_id"]].copy()
    item_dates["shipping_limit_date"] = shipping_time
    parent_dates = pd.concat([orders[["order_id", "order_status"]], parsed], axis=1)
    item_dates = item_dates.merge(parent_dates, on="order_id", how="left", validate="many_to_one")
    check_rule(
        "shipping_limit_before_purchase",
        item_dates["order_purchase_timestamp"], item_dates["shipping_limit_date"],
        item_dates[["order_id", "order_item_id", "order_status"]],
    )

    without_items = ~orders["order_id"].isin(items["order_id"].dropna())
    missing_orders = orders.loc[without_items].copy()
    all_status = orders.groupby("order_status").size().rename("total_orders_in_status")
    no_item_status = missing_orders.groupby("order_status").size().rename("orders_without_items")
    no_item_report = all_status.to_frame().join(no_item_status).fillna({"orders_without_items": 0})
    no_item_report["orders_without_items"] = no_item_report["orders_without_items"].astype(int)
    no_item_report["without_items_pct_within_status"] = (
        100 * no_item_report["orders_without_items"] / no_item_report["total_orders_in_status"]
    ).round(4)
    total_missing = len(missing_orders)
    no_item_report["share_of_without_items_pct"] = (
        (100 * no_item_report["orders_without_items"] / total_missing).round(4) if total_missing else 0.0
    )
    missing_parsed = parsed.loc[without_items]
    summary = pd.DataFrame([
        {"metric": "orders_without_items", "count": total_missing},
        {"metric": "without_items_with_parsed_approval_time", "count": int(missing_parsed["order_approved_at"].notna().sum())},
        {"metric": "without_items_with_parsed_handover_time", "count": int(missing_parsed["order_delivered_carrier_date"].notna().sum())},
        {"metric": "without_items_with_parsed_delivery_time", "count": int(missing_parsed["order_delivered_customer_date"].notna().sum())},
        {"metric": "without_items_with_payment_record", "count": int(missing_orders["order_id"].isin(tables["payments"]["order_id"]).sum())},
        {"metric": "without_items_with_review_record", "count": int(missing_orders["order_id"].isin(tables["reviews"]["order_id"]).sum())},
    ])
    exceptions = pd.concat(exception_frames, ignore_index=True) if exception_frames else pd.DataFrame(
        columns=["order_id", "order_item_id", "order_status", "check", "start_timestamp", "end_timestamp"]
    )
    reports = {
        "missing_by_column": pd.DataFrame(missing_rows).sort_values(["table", "missing_pct"], ascending=[True, False]),
        "timestamp_parse": pd.DataFrame(parse_rows),
        "timestamp_missing_by_status": pd.DataFrame(status_rows),
        "timestamp_rules": pd.DataFrame(rule_rows),
        "orders_without_items_by_status": no_item_report.reset_index(),
        "orders_without_items_summary": summary,
    }
    return reports, exceptions, missing_orders


def main():
    reports, exceptions, missing_orders = build_reports(ROOT / "data" / "raw")
    output, interim = ROOT / "outputs" / "quality", ROOT / "data" / "interim"
    output.mkdir(parents=True, exist_ok=True)
    interim.mkdir(parents=True, exist_ok=True)
    for name, report in reports.items():
        report.to_csv(output / f"{name}.csv", index=False)
    exceptions.to_csv(interim / "timestamp_exceptions.csv", index=False)
    missing_orders.to_csv(interim / "orders_without_items.csv", index=False)
    for name in ["timestamp_parse", "timestamp_rules", "orders_without_items_by_status", "orders_without_items_summary"]:
        print(f"\n{name.upper()}\n{reports[name].to_string(index=False)}")
    print(f"\nSaved {len(reports)} aggregate reports to {output}")
    print(f"Investigation files saved to {interim}; these are excluded from Git.")
    print("Audit complete. Raw data unchanged. Review flags are not automatic deletion rules.")


if __name__ == "__main__":
    main()
