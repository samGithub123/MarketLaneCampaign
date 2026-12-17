-- Risk 1: joining orders to sessions multiplies order value.
-- First, the true total value of all order lines
WITH correct AS (
    -- Sum of line totals
    SELECT sum(line_total_inr::numeric) AS v FROM source.order_items
),
-- Then the total after a careless join
inflated AS (
    -- Same sum
    SELECT sum(i.line_total_inr::numeric) AS v
    -- starting from orders
    FROM source.orders o
    -- joined to their lines
    JOIN source.order_items i USING (order_id)
    -- and to every session of the customer, which repeats each line
    JOIN source.app_sessions s ON s.customer_id = o.customer_id
)
-- Show the true value
SELECT round(correct.v, 2) AS correct_value,
       -- the inflated value
       round(inflated.v, 2) AS inflated_value,
       -- and how many times too big it is
       round(inflated.v / correct.v, 1) AS times_too_big
-- Put the two results side by side
FROM correct, inflated;

-- Risk 2: order statuses that were not known at the cutoff.
-- Count orders per status and their share of all orders
SELECT order_status, count(*) AS orders,
       -- OVER () gives the total across all groups
       round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS percent
-- From the orders table
FROM source.orders
-- One row per status
GROUP BY order_status
-- Most common first
ORDER BY orders DESC;

-- Risk 3: an inner join drops customers who never ordered.
-- All registered customers
SELECT (SELECT count(*) FROM source.customers) AS all_customers,
       -- Customers that an inner join with orders would keep
       (SELECT count(DISTINCT customer_id) FROM source.orders) AS kept_by_inner_join,
       -- Customers who would be dropped:
       (SELECT count(*) FROM source.customers c WHERE NOT EXISTS (
            -- those with no order at all
            SELECT 1 FROM source.orders o WHERE o.customer_id = c.customer_id)) AS lost;