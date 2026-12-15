# Order Delivery Mart Contract

## Grain and scope

`mart.order_delivery` retains one row for every row in the source orders table. Item counts must reconcile with raw item rows. Items are aggregated before joining. Customer and single-seller metadata are joined through verified unique keys. Orders without items and multi-seller orders remain present.

`has_single_seller` means exactly one seller is identified and linked to seller metadata. It is an attribution-scope flag, separate from KPI eligibility. Platform-level KPI reporting may include multi-seller orders; initial seller diagnosis additionally filters on `has_single_seller`.

## Join model

```mermaid
flowchart LR
    O["Orders: 1 row/order"] --> D["order_delivery: 1 row/order"]
    C["Customers: 1 row/customer_id"] --> D
    I["Items: many rows/order"] --> IS["Item count + seller summary: 1 row/order"]
    IS --> D
    S["Sellers: 1 row/seller_id"] --> D
    I --> IT["Products + category translation → item totals: 1 row/order"]
    P["Payments: many rows/order"] --> PT["Payment totals: 1 row/order"]
    R["Reviews: potentially many rows/order"] --> RT["Review count + first review: 1 row/order"]
    D --> E["order_enriched: 99,441 rows"]
    IT --> E
    PT --> E
    RT --> E
```

Order tables form the base; metadata and order summaries are left-joined using a unique key on the right. Aggregation occurs before item, payment and review summaries meet; joining their detail rows directly would multiply counts and monetary values. Seller metadata is attached only for the single-seller summary. Full item-category, payment and review evidence still remains available for enrichment.

## Timestamp fields

`purchase_at`, `approved_at`, `handover_at`, `delivered_at` and `promised_at` are parsed source timestamps. Source fields remain unchanged in the raw schema. No timezone conversion or missing-date imputation is performed. Chronology diagnostics may be NULL when a required endpoint is absent; NULL does not mean a chronology check passed.

## Metric-specific eligibility

All three initial flags use the final delivered cohort for retrospective reporting. Each flag must be a non-null boolean.

| Flag | Required evidence | Metric |
| --- | --- | --- |
| eligible_lateness | Purchase, actual delivery and promise present; actual delivery not before purchase; promised date not before purchase date | is_late: actual calendar date strictly after promised calendar date |
| eligible_preparation | Purchase, approval and handover present; purchase <= approval <= handover | preparation_hours: recorded approval-to-carrier-handover interval |
| eligible_transit | Purchase, handover and actual delivery present; purchase <= handover <= delivery | transit_hours: recorded carrier-handover-to-delivery interval |

The preparation interval is a process proxy, not a direct measurement of seller labour time or causal responsibility. A problem in one stage does not automatically invalidate every other KPI.

Metrics are NULL when their eligibility flag is false. In particular, an unknown lateness outcome must not be replaced with false. Same-day delivery is on time even when the promised timestamp is midnight. Durations use timestamp precision and must be nonnegative.

## Denominators

For platform delivered-order lateness, use `eligible_lateness`. For the initial seller analysis, use `eligible_lateness AND has_single_seller`. Report the excluded share and do not divide late orders by all source orders. Preparation and transit have their own denominators; a global drop-missing filter is not appropriate.

## Reproduction and checks

`scripts/build_order_mart.py` creates the table transactionally from `sql/02_order_mart.sql`. It checks row preservation, unique order IDs, item reconciliation, eligibility nullability and consistency between flags and computed metrics. Failed validation rolls back the table replacement. Aggregate build checks and coverage are exported under `outputs/mart/`; the database remains excluded from Git.

`tests/test_order_mart.py` checks business boundaries including same-day deadlines, missing handover, missing approval, invalid stage chronology, unknown delivery outcomes, canceled orders and preservation of out-of-scope orders.

## Point-in-time boundary

These flags describe historical completed records using final status. They must not be copied directly into at-order-time features or used to establish a seller's eligibility at a past decision date. The later snapshot layer must reconstruct event availability at each cutoff and report the limitations of the source snapshot.
