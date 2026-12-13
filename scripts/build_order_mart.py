"""Build the order mart, enforce grain contracts and report KPI coverage."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
KPIS = ["lateness", "preparation", "transit"]


def scalar(connection, query):
    return connection.execute(query).fetchall()[0][0]


def validate_mart(connection):
    """Verify row preservation, scope consistency and null-safe KPI outputs."""
    checks = []

    def equal(name, actual, expected):
        checks.append({"check": name, "observed": actual, "expected": expected,
                       "status": "PASS" if actual == expected else "FAIL"})

    equal("order_rows_preserved", scalar(connection, "SELECT COUNT(*) FROM mart.order_delivery"),
          scalar(connection, "SELECT COUNT(*) FROM raw.orders"))
    equal("null_or_duplicate_order_ids", scalar(connection,
          "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM mart.order_delivery"), 0)
    equal("item_rows_reconciled", scalar(connection, "SELECT SUM(item_count) FROM mart.order_delivery"),
          scalar(connection, "SELECT COUNT(*) FROM raw.items"))
    equal("single_seller_scope_consistent", scalar(connection,
          "SELECT COUNT(*) FROM mart.order_delivery WHERE has_single_seller AND "
          "(seller_count <> 1 OR single_seller_id IS NULL)"), 0)
    for kpi in KPIS:
        equal(f"{kpi}_eligibility_not_null", scalar(connection,
              f"SELECT COUNT(*) FROM mart.order_delivery WHERE eligible_{kpi} IS NULL"), 0)
        equal(f"{kpi}_scope_is_delivered", scalar(connection,
              f"SELECT COUNT(*) FROM mart.order_delivery WHERE eligible_{kpi} "
              "AND order_status IS DISTINCT FROM 'delivered'"), 0)
    for kpi, metric in [("lateness", "is_late"), ("preparation", "preparation_hours"), ("transit", "transit_hours")]:
        equal(f"{metric}_null_matches_eligibility", scalar(connection,
              f"SELECT COUNT(*) FROM mart.order_delivery WHERE "
              f"(eligible_{kpi} AND {metric} IS NULL) OR (NOT eligible_{kpi} AND {metric} IS NOT NULL)"), 0)
    for metric in ["preparation_hours", "transit_hours"]:
        equal(f"{metric}_nonnegative", scalar(connection,
              f"SELECT COUNT(*) FROM mart.order_delivery WHERE {metric} < 0"), 0)
    report = pd.DataFrame(checks)
    if report["status"].ne("PASS").any():
        raise ValueError("Mart validation failed; transaction will be rolled back.\n" + report.to_string(index=False))
    return report


def coverage_report(connection):
    total = scalar(connection, "SELECT COUNT(*) FROM mart.order_delivery")
    delivered = scalar(connection, "SELECT COUNT(*) FROM mart.order_delivery WHERE order_status = 'delivered'")
    rows = []
    for kpi in KPIS:
        eligible = scalar(connection, f"SELECT COUNT(*) FROM mart.order_delivery WHERE eligible_{kpi}")
        single = scalar(connection, f"SELECT COUNT(*) FROM mart.order_delivery WHERE eligible_{kpi} AND has_single_seller")
        rows.append({"kpi": kpi, "all_orders": total, "delivered_orders": delivered,
                     "eligible_orders": eligible, "eligible_single_seller_orders": single,
                     "ineligible_delivered_orders": delivered - eligible,
                     "eligible_pct_of_delivered": round(100 * eligible / delivered, 4) if delivered else None})
    return pd.DataFrame(rows)


def project_path(path):
    return path if path.is_absolute() else ROOT / path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=Path("data/processed/olist.duckdb"))
    parser.add_argument("--sql-file", type=Path, default=Path("sql/02_order_mart.sql"))
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/mart"))
    args = parser.parse_args()
    database, sql_file, output = map(project_path, [args.database, args.sql_file, args.output_dir])
    if not database.is_file():
        raise SystemExit("Database missing. Run scripts/build_database.py first.")
    sql = sql_file.read_text(encoding="utf-8").strip().rstrip(";")
    if "CAST(NULL AS BOOLEAN) AS eligible_" in sql:
        raise SystemExit("Complete the three eligibility expressions in the learner block before building the mart.")
    connection = duckdb.connect(str(database))
    try:
        connection.execute("BEGIN TRANSACTION").fetchall()
        connection.execute("CREATE SCHEMA IF NOT EXISTS mart").fetchall()
        connection.execute("CREATE OR REPLACE TABLE mart.order_delivery AS " + sql).fetchall()
        checks = validate_mart(connection)
        coverage = coverage_report(connection)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    output.mkdir(parents=True, exist_ok=True)
    checks.to_csv(output / "order_mart_checks.csv", index=False)
    coverage.to_csv(output / "kpi_coverage.csv", index=False)
    manifest = {"built_at_utc": datetime.now(timezone.utc).isoformat(),
                "sql_sha256": hashlib.sha256(sql.encode()).hexdigest(),
                "table": "mart.order_delivery", "rows": int(coverage.iloc[0]["all_orders"])}
    (output / "build_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(checks.to_string(index=False))
    print("\nKPI COVERAGE\n" + coverage.to_string(index=False))
    print(f"\nOrder mart ready: mart.order_delivery. Reports saved to {output}")
    print("Eligibility flags use final status for retrospective reporting; rebuild as-of features separately.")


if __name__ == "__main__":
    main()
