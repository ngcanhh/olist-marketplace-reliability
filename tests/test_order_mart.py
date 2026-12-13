"""Business-boundary tests for metric-specific order eligibility."""

import os
import unittest
from pathlib import Path

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


class OrderMartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(os.environ.get("OLIST_MART_SQL", str(ROOT / "sql/02_order_mart.sql")))
        sql = path.read_text().strip().rstrip(";")
        if "CAST(NULL AS BOOLEAN) AS eligible_" in sql:
            raise RuntimeError("Complete the eligibility learner block before running mart tests.")
        rows = []
        names = ["same_day", "missing_handover", "negative_preparation", "negative_transit",
                 "missing_delivery", "missing_promise", "canceled", "multi_seller", "no_items", "missing_approval"]
        for name in names:
            row = {"order_id": name, "customer_id": name, "order_status": "delivered",
                   "order_purchase_timestamp": "2018-01-01 09:00:00",
                   "order_approved_at": "2018-01-01 10:00:00",
                   "order_delivered_carrier_date": "2018-01-02 10:00:00",
                   "order_delivered_customer_date": "2018-01-04 18:00:00",
                   "order_estimated_delivery_date": "2018-01-03 00:00:00"}
            if name == "same_day":
                row["order_delivered_customer_date"] = "2018-01-03 23:59:59"
            elif name == "missing_handover":
                row["order_delivered_carrier_date"] = None
            elif name == "negative_preparation":
                row["order_approved_at"] = "2018-01-03 10:00:00"
            elif name == "negative_transit":
                row["order_delivered_carrier_date"] = "2018-01-05 10:00:00"
            elif name == "missing_delivery":
                row["order_delivered_customer_date"] = None
            elif name == "missing_promise":
                row["order_estimated_delivery_date"] = None
            elif name == "canceled":
                row["order_status"] = "canceled"
            elif name == "missing_approval":
                row["order_approved_at"] = None
            rows.append(row)
        items = [{"order_id": name, "seller_id": "seller_a"} for name in names if name != "no_items"]
        items.append({"order_id": "multi_seller", "seller_id": "seller_b"})
        frames = {
            "orders": pd.DataFrame(rows, dtype="string"),
            "items": pd.DataFrame(items, dtype="string"),
            "customers": pd.DataFrame({"customer_id": names, "customer_state": ["SP"] * len(names)}, dtype="string"),
            "sellers": pd.DataFrame({"seller_id": ["seller_a", "seller_b"], "seller_state": ["SP", "RJ"]}, dtype="string"),
        }
        with duckdb.connect(":memory:") as connection:
            connection.execute("CREATE SCHEMA raw").fetchall()
            for name, frame in frames.items():
                connection.register("input_frame", frame)
                connection.execute(f"CREATE TABLE raw.{name} AS SELECT * FROM input_frame").fetchall()
                connection.unregister("input_frame")
            cls.result = connection.execute(sql).df().set_index("order_id")

    def test_same_calendar_day_is_not_late(self):
        self.assertTrue(self.result.loc["same_day", "eligible_lateness"])
        self.assertFalse(self.result.loc["same_day", "is_late"])

    def test_missing_handover_does_not_remove_lateness_label(self):
        row = self.result.loc["missing_handover"]
        self.assertTrue(row.eligible_lateness)
        self.assertTrue(row.is_late)
        self.assertFalse(row.eligible_preparation)
        self.assertFalse(row.eligible_transit)
        self.assertTrue(pd.isna(row.transit_hours))

    def test_stage_chronology_is_metric_specific(self):
        preparation = self.result.loc["negative_preparation"]
        transit = self.result.loc["negative_transit"]
        self.assertFalse(preparation.eligible_preparation)
        self.assertTrue(preparation.eligible_lateness)
        self.assertTrue(preparation.eligible_transit)
        self.assertFalse(transit.eligible_transit)
        self.assertTrue(transit.eligible_lateness)
        self.assertTrue(transit.eligible_preparation)

    def test_missing_delivery_or_promise_remains_unknown(self):
        for name in ["missing_delivery", "missing_promise"]:
            with self.subTest(name=name):
                self.assertFalse(self.result.loc[name, "eligible_lateness"])
                self.assertTrue(pd.isna(self.result.loc[name, "is_late"]))
        self.assertTrue(self.result.loc["missing_promise", "eligible_transit"])

    def test_canceled_is_outside_delivered_cohort(self):
        row = self.result.loc["canceled"]
        for metric in ["lateness", "preparation", "transit"]:
            self.assertFalse(row[f"eligible_{metric}"])
        self.assertTrue(pd.isna(row.is_late))

    def test_scope_filter_does_not_drop_orders(self):
        self.assertEqual(len(self.result), 10)
        for name in ["multi_seller", "no_items"]:
            self.assertFalse(self.result.loc[name, "has_single_seller"])
            self.assertTrue(pd.isna(self.result.loc[name, "single_seller_id"]))
        self.assertEqual(self.result.loc["no_items", "item_count"], 0)

    def test_missing_approval_does_not_remove_transit(self):
        row = self.result.loc["missing_approval"]
        self.assertFalse(row.eligible_preparation)
        self.assertTrue(row.eligible_transit)
        self.assertTrue(row.eligible_lateness)


if __name__ == "__main__":
    unittest.main()
