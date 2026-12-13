-- Aggregate each one-to-many source independently before joining to the mart.
WITH typed_items AS (
    SELECT i.order_id, i.order_item_id,
        TRY_CAST(i.price AS DECIMAL(18,2)) AS price,
        TRY_CAST(i.freight_value AS DECIMAL(18,2)) AS freight,
        COALESCE(t.product_category_name_english,
            CASE p.product_category_name
                WHEN 'pc_gamer' THEN 'gaming_pcs'
                WHEN 'portateis_cozinha_e_preparadores_de_alimentos' THEN 'portable_kitchen_and_food_preparation'
            END, 'unknown') AS category
    FROM raw.items AS i
    LEFT JOIN raw.products AS p ON i.product_id = p.product_id
    LEFT JOIN raw.category_translation AS t ON p.product_category_name = t.product_category_name
),
item_totals AS (
    SELECT order_id,
        SUM(CASE WHEN price IS NULL OR price < 0 OR freight IS NULL OR freight < 0 THEN 1 ELSE 0 END) AS invalid_item_money_rows,
        CASE WHEN COUNT(price) = COUNT(*) AND MIN(price) >= 0 THEN SUM(price) END AS merchandise_value,
        CASE WHEN COUNT(freight) = COUNT(*) AND MIN(freight) >= 0 THEN SUM(freight) END AS freight_charged,
        COUNT(DISTINCT category) AS category_count
    FROM typed_items GROUP BY order_id
),
category_totals AS (
    SELECT order_id, category, SUM(price) AS value, COUNT(*) AS item_rows
    FROM typed_items GROUP BY order_id, category
),
dominant AS (
    SELECT order_id, category AS dominant_category
    FROM category_totals
    QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY value DESC NULLS LAST, item_rows DESC, category) = 1
),
payment_totals AS (
    SELECT order_id, COUNT(*) AS payment_rows,
        SUM(CASE WHEN TRY_CAST(payment_value AS DECIMAL(18,2)) IS NULL
            OR TRY_CAST(payment_value AS DECIMAL(18,2)) < 0 THEN 1 ELSE 0 END) AS invalid_payment_money_rows,
        CASE WHEN COUNT(TRY_CAST(payment_value AS DECIMAL(18,2))) = COUNT(*)
            AND MIN(TRY_CAST(payment_value AS DECIMAL(18,2))) >= 0
            THEN SUM(TRY_CAST(payment_value AS DECIMAL(18,2))) END AS payment_value
    FROM raw.payments GROUP BY order_id
),
review_totals AS (
    SELECT order_id, COUNT(*) AS review_rows FROM raw.reviews GROUP BY order_id
),
first_review AS (
    SELECT order_id,
        CASE WHEN TRY_CAST(review_score AS INTEGER) BETWEEN 1 AND 5
            THEN TRY_CAST(review_score AS INTEGER) END AS review_score,
        TRY_CAST(review_answer_timestamp AS TIMESTAMP) AS review_answer_at
    FROM raw.reviews
    QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id
        ORDER BY TRY_CAST(review_answer_timestamp AS TIMESTAMP) NULLS LAST, review_id, review_score) = 1
)
SELECT m.*, d.dominant_category, i.category_count, i.merchandise_value, i.freight_charged,
    COALESCE(i.invalid_item_money_rows,0) AS invalid_item_money_rows,
    COALESCE(p.payment_rows,0) AS payment_rows, p.payment_value,
    COALESCE(p.invalid_payment_money_rows,0) AS invalid_payment_money_rows,
    CASE WHEN i.merchandise_value IS NOT NULL AND i.freight_charged IS NOT NULL
        AND p.payment_value IS NOT NULL
        THEN p.payment_value - i.merchandise_value - i.freight_charged END AS payment_minus_items_and_freight,
    COALESCE(r.review_rows,0) AS review_rows, f.review_score, f.review_answer_at,
    COALESCE(m.seller_state = m.customer_state, FALSE) AS same_state
FROM mart.order_delivery AS m
LEFT JOIN item_totals AS i ON m.order_id = i.order_id
LEFT JOIN dominant AS d ON m.order_id = d.order_id
LEFT JOIN payment_totals AS p ON m.order_id = p.order_id
LEFT JOIN review_totals AS r ON m.order_id = r.order_id
LEFT JOIN first_review AS f ON m.order_id = f.order_id;
