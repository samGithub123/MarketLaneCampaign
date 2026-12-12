-- Risk 1: joining orders to sessions multiplies order value.
WITH correct AS (
    SELECT sum(line_total_inr::numeric) AS v FROM source.order_items
),
inflated AS (
    SELECT sum(i.line_total_inr::numeric) AS v
    FROM source.orders o
    JOIN source.order_items i USING (order_id)
    JOIN source.app_sessions s ON s.customer_id = o.customer_id
)
SELECT round(correct.v, 2) AS correct_value,
       round(inflated.v, 2) AS inflated_value,
       round(inflated.v / correct.v, 1) AS times_too_big
FROM correct, inflated;

-- Risk 2: order statuses that were not known at the cutoff.
SELECT order_status, count(*) AS orders,
       round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS percent
FROM source.orders
GROUP BY order_status
ORDER BY orders DESC;

-- Risk 3: an inner join drops customers who never ordered.
SELECT (SELECT count(*) FROM source.customers) AS all_customers,
       (SELECT count(DISTINCT customer_id) FROM source.orders) AS kept_by_inner_join,
       (SELECT count(*) FROM source.customers c WHERE NOT EXISTS (
            SELECT 1 FROM source.orders o WHERE o.customer_id = c.customer_id)) AS lost;