-- One row per order. Final-status flags are retrospective reporting flags,
-- not point-in-time features for future seller prioritisation.
WITH item_summary AS (
    SELECT
        order_id,
        COUNT(*) AS item_count,
        COUNT(DISTINCT seller_id) AS seller_count,
        CASE WHEN COUNT(DISTINCT seller_id) = 1 THEN MIN(seller_id) END AS single_seller_id
    FROM raw.items
    GROUP BY order_id
),
base AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.order_status,
        c.customer_state,
        COALESCE(i.item_count, 0) AS item_count,
        COALESCE(i.seller_count, 0) AS seller_count,
        i.single_seller_id,
        s.seller_state,
        COALESCE(i.seller_count = 1 AND s.seller_id IS NOT NULL, FALSE) AS has_single_seller,
        TRY_CAST(o.order_purchase_timestamp AS TIMESTAMP) AS purchase_at,
        TRY_CAST(o.order_approved_at AS TIMESTAMP) AS approved_at,
        TRY_CAST(o.order_delivered_carrier_date AS TIMESTAMP) AS handover_at,
        TRY_CAST(o.order_delivered_customer_date AS TIMESTAMP) AS delivered_at,
        TRY_CAST(o.order_estimated_delivery_date AS TIMESTAMP) AS promised_at
    FROM raw.orders AS o
    LEFT JOIN item_summary AS i ON o.order_id = i.order_id
    LEFT JOIN raw.customers AS c ON o.customer_id = c.customer_id
    LEFT JOIN raw.sellers AS s ON i.single_seller_id = s.seller_id
),
diagnostics AS (
    SELECT *,
        item_count = 0 AS has_no_items,
        handover_at < purchase_at AS flag_handover_before_purchase,
        handover_at < approved_at AS flag_handover_before_approval,
        delivered_at < handover_at AS flag_delivery_before_handover,
        delivered_at < approved_at AS flag_delivery_before_approval
    FROM base
),
eligibility AS (
    SELECT *,
        COALESCE(
    order_status = 'delivered'
    AND purchase_at IS NOT NULL
    AND delivered_at IS NOT NULL
    AND promised_at IS NOT NULL
    AND delivered_at >= purchase_at
    AND CAST(promised_at AS DATE) >= CAST(purchase_at AS DATE),
    FALSE
) AS eligible_lateness,

COALESCE(
    order_status = 'delivered'
    AND purchase_at IS NOT NULL
    AND approved_at IS NOT NULL
    AND handover_at IS NOT NULL
    AND approved_at >= purchase_at
    AND handover_at >= approved_at,
    FALSE
) AS eligible_preparation,

COALESCE(
    order_status = 'delivered'
    AND purchase_at IS NOT NULL
    AND handover_at IS NOT NULL
    AND delivered_at IS NOT NULL
    AND handover_at >= purchase_at
    AND delivered_at >= handover_at,
    FALSE
) AS eligible_transit
    FROM diagnostics
)
SELECT *,
    CASE WHEN eligible_lateness
        THEN CAST(delivered_at AS DATE) > CAST(promised_at AS DATE)
    END AS is_late,
    CASE WHEN eligible_preparation
        THEN date_diff('second', approved_at, handover_at) / 3600.0
    END AS preparation_hours,
    CASE WHEN eligible_transit
        THEN date_diff('second', handover_at, delivered_at) / 3600.0
    END AS transit_hours
FROM eligibility;
