
WITH item_summary AS (
    SELECT
        order_id,
        COUNT(*) AS item_count,
        COUNT(DISTINCT seller_id) AS seller_count
    FROM raw.items
    GROUP BY order_id
)
SELECT
    CASE
        WHEN i.order_id IS NULL THEN 'no_items'
        WHEN i.seller_count = 1 THEN 'single_seller'
        ELSE 'multi_seller'
    END AS order_group,
    COUNT(*) AS order_count,
    CAST(SUM(COALESCE(i.item_count, 0)) AS BIGINT) AS item_count
FROM raw.orders AS o
LEFT JOIN item_summary AS i
    ON o.order_id = i.order_id
GROUP BY order_group
ORDER BY order_group;