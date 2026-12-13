# Data Quality Findings and Working Rules

These findings describe the source snapshot identified in `outputs/source_manifest.json`. They are based on the saved audit reports, not hypothetical examples. Working rules below define how upcoming analytical tables should use fields; they do not modify the raw data.

## Keys and relationships

Five core candidate-key checks and four core foreign-key checks passed. This supports the proposed join contracts for those tables; it does not establish that every field or relationship is valid.

## Missing events and metric-specific eligibility

There are 2,965 orders without actual delivery timestamps across all statuses. Among orders marked delivered, 8 lack actual delivery time, 2 lack handover time and 14 lack approval time.

- Do not classify a missing actual delivery time as an on-time delivery.
- Delivery-lateness analysis requires valid purchase, promised and actual delivery dates, with chronology checks relevant to those dates.
- Stage-duration metrics additionally require the corresponding endpoints in a valid order. Missing or contradictory handover timestamps need not invalidate an otherwise usable lateness label.
- Keep quality flags and measure excluded coverage for each KPI. Do not apply a global complete-case filter.
- Review text and title availability do not control eligibility for delivery analysis.

## Timestamp interpretation

All six audited timestamp fields have zero non-empty parse failures. Missing timestamps and chronology anomalies still exist.

The audit found 166 handovers before purchase, 1,359 handovers before approval, 61 deliveries before approval and 23 deliveries before handover. These sets overlap. They are investigation signals, not proof of seller responsibility or automatic deletion rules.

The latest shipping-limit value falls in 2020 although purchase records end in 2018. Preserve the source value and investigate it before using shipping limits as features. Do not reinterpret this as evidence of 2020 purchases or automatically change its year.

## Orders without items

The 775 orders without item records comprise 603 unavailable, 164 canceled, 5 created, 2 invoiced and 1 shipped orders. No delivered order lacks items in this snapshot. All 775 have a payment record and 756 have a review record; those records alone do not establish successful payment, realised revenue or delivery.

- Preserve all orders in the base order table using a LEFT JOIN to an order-level item summary.
- Keep item count and seller count explicit; flag orders without item records.
- Exclude orders that cannot be linked to exactly one seller from the initial seller-level diagnosis, while retaining them in coverage reporting.
- Investigate the shipped order without items separately; do not invent its seller or products.

## Implemented analytical handling

Items, payments and reviews have been independently aggregated and joined to all source orders. The delivery mart has KPI-specific flags; the enriched mart reconciles row counts and monetary totals. Snapshots use events before each cutoff and report unresolved outcomes separately. See `methodology.md` for cohort selection and evidence thresholds.
