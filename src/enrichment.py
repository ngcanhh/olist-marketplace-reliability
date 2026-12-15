"""Reconcile enrichment sources and export descriptive, non-causal evidence."""

from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def run():
    checks = []
    with duckdb.connect(str(ROOT / 'data/processed/olist.duckdb')) as con:
        def scalar(sql):
            return con.execute(sql).fetchall()[0][0]

        def check(name, actual, expected):
            checks.append(dict(check=name, observed=float(actual), expected=float(expected),
                               status='PASS' if abs(float(actual) - float(expected)) < 0.005 else 'FAIL'))

        for table, key in [('products','product_id'),('category_translation','product_category_name')]:
            if scalar(f'SELECT COUNT(*) - COUNT(DISTINCT {key}) FROM raw.{table}'):
                raise ValueError(f'Duplicate/null enrichment key: {table}.{key}')
        for table in ['payments','reviews']:
            if scalar(f'SELECT COUNT(*) FROM raw.{table} x LEFT JOIN raw.orders o USING(order_id) WHERE o.order_id IS NULL'):
                raise ValueError(f'Orphan order references in {table}')
        con.execute('BEGIN').fetchall()
        try:
            sql=(ROOT/'sql/03_order_enrichment.sql').read_text().strip().rstrip(';')
            con.execute('CREATE OR REPLACE TABLE mart.order_enriched AS '+sql).fetchall()
            check('rows_preserved',scalar('SELECT COUNT(*) FROM mart.order_enriched'),scalar('SELECT COUNT(*) FROM raw.orders'))
            check('unique_order_ids',scalar('SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM mart.order_enriched'),0)
            for field, source in [('merchandise_value','SELECT SUM(TRY_CAST(price AS DECIMAL(18,2))) FROM raw.items'),
                                  ('freight_charged','SELECT SUM(TRY_CAST(freight_value AS DECIMAL(18,2))) FROM raw.items'),
                                  ('payment_value','SELECT SUM(TRY_CAST(payment_value AS DECIMAL(18,2))) FROM raw.payments')]:
                check(field+'_reconciled',scalar(f'SELECT SUM({field}) FROM mart.order_enriched'),scalar(source))
            for field in ['invalid_item_money_rows','invalid_payment_money_rows']:
                check(field,scalar(f'SELECT SUM({field}) FROM mart.order_enriched'),0)
            if any(row['status']!='PASS' for row in checks):
                raise ValueError(f'Enrichment reconciliation failed: {checks}')
            con.commit()
        except Exception:
            con.rollback()
            raise
        output=ROOT/'outputs/enrichment'
        output.mkdir(parents=True,exist_ok=True)
        pd.DataFrame(checks).to_csv(output/'reconciliation.csv',index=False)
        queries={
            'money_differences': '''SELECT order_status, COUNT(*) AS orders,
                COUNT(payment_minus_items_and_freight) AS comparable_orders,
                SUM(CASE WHEN ABS(payment_minus_items_and_freight)>0.01 THEN 1 ELSE 0 END) AS difference_above_001,
                SUM(payment_minus_items_and_freight) AS signed_difference
                FROM mart.order_enriched GROUP BY order_status ORDER BY order_status''',
            'scope': '''SELECT order_status, COUNT(*) AS orders,
                SUM(CASE WHEN has_single_seller THEN 1 ELSE 0 END) AS single_seller_orders,
                SUM(CASE WHEN eligible_lateness AND has_single_seller THEN 1 ELSE 0 END) AS lateness_eligible_single_seller,
                SUM(CASE WHEN dominant_category='unknown' THEN 1 ELSE 0 END) AS unknown_category_orders
                FROM mart.order_enriched GROUP BY order_status ORDER BY order_status''',
            'monthly_delivery': '''SELECT strftime(purchase_at,'%Y-%m') AS purchase_month,
                COUNT(*) AS eligible_orders, SUM(CASE WHEN is_late THEN 1 ELSE 0 END) AS late_orders,
                AVG(CASE WHEN is_late THEN 1.0 ELSE 0.0 END) AS late_rate,
                MEDIAN(preparation_hours) AS median_preparation_hours,
                MEDIAN(transit_hours) AS median_transit_hours
                FROM mart.order_enriched WHERE has_single_seller AND eligible_lateness
                GROUP BY purchase_month ORDER BY purchase_month''',
            'category_delivery': '''SELECT dominant_category, COUNT(*) AS eligible_orders,
                SUM(CASE WHEN is_late THEN 1 ELSE 0 END) AS late_orders,
                AVG(CASE WHEN is_late THEN 1.0 ELSE 0.0 END) AS late_rate
                FROM mart.order_enriched WHERE has_single_seller AND eligible_lateness
                GROUP BY dominant_category ORDER BY eligible_orders DESC, dominant_category''',
            'review_association': '''SELECT is_late, COUNT(*) AS eligible_orders,
                COUNT(review_score) AS rated_orders,
                SUM(CASE WHEN review_score<=2 THEN 1 ELSE 0 END) AS low_reviews,
                AVG(CASE WHEN review_score IS NULL THEN NULL WHEN review_score<=2 THEN 1.0 ELSE 0.0 END) AS low_review_rate_among_rated
                FROM mart.order_enriched WHERE has_single_seller AND eligible_lateness
                GROUP BY is_late ORDER BY is_late''',
            'stage_durations': '''SELECT 'preparation' AS stage, COUNT(*) AS eligible_orders,
                MEDIAN(preparation_hours) AS median_hours, QUANTILE_CONT(preparation_hours,0.9) AS p90_hours
                FROM mart.order_enriched WHERE has_single_seller AND eligible_preparation
                UNION ALL SELECT 'transit', COUNT(*), MEDIAN(transit_hours), QUANTILE_CONT(transit_hours,0.9)
                FROM mart.order_enriched WHERE has_single_seller AND eligible_transit''',
        }
        analysis=ROOT/'outputs/analysis'
        analysis.mkdir(parents=True,exist_ok=True)
        for name,query in queries.items():
            con.execute(query).df().to_csv(analysis/f'{name}.csv',index=False)
    print('Enriched order mart reconciled; descriptive reports exported.')


if __name__=='__main__':
    run()
