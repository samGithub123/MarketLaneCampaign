-- One row per customer, using only data known before the cutoff. Version v1.
CREATE TABLE features.customer_features_v1 AS
WITH valid_orders AS (          -- cancelled orders do not count
    SELECT order_id, customer_id, placed_at, order_status
    FROM features.v_orders
    WHERE order_status <> 'CANCELLED'
),
order_value AS (                -- one row per order
    SELECT order_id, sum(line_total_inr::numeric) AS value
    FROM source.order_items
    GROUP BY order_id
),
order_stats AS (
    SELECT o.customer_id,
           features.cutoff()::date - max(o.placed_at)::date AS days_since_last_order,
           count(*) AS orders_24m,
           count(*) FILTER (WHERE o.placed_at >= features.cutoff() - interval '90 days') AS orders_90d,
           sum(v.value) AS ordered_value_inr,
           COALESCE(sum(v.value) FILTER (WHERE o.order_status = 'DELIVERED'), 0) AS kept_value_inr
    FROM valid_orders o
    JOIN order_value v USING (order_id)
    GROUP BY o.customer_id
),
category_value AS (             -- one row per customer and category
    SELECT o.customer_id, p.category, sum(i.line_total_inr::numeric) AS value
    FROM valid_orders o
    JOIN source.order_items i USING (order_id)
    JOIN source.products p USING (sku)
    GROUP BY o.customer_id, p.category
),
category_stats AS (
    SELECT customer_id,
           count(*) AS categories_bought,
           (array_agg(category ORDER BY value DESC, category))[1] AS top_category
    FROM category_value
    GROUP BY customer_id
),
session_stats AS (
    SELECT customer_id,
           count(*) AS sessions_90d,
           sum(add_to_cart_events) AS cart_adds_90d
    FROM features.v_sessions
    WHERE started_at >= features.cutoff() - interval '90 days'
    GROUP BY customer_id
),
ticket_stats AS (
    SELECT customer_id,
           count(*) AS tickets_total,
           count(*) FILTER (WHERE resolved_at IS NULL) AS tickets_open
    FROM features.v_support_tickets
    GROUP BY customer_id
),
feedback_stats AS (
    SELECT customer_id, round(avg(rating_1_to_5), 2) AS avg_rating
    FROM features.v_feedback
    GROUP BY customer_id
),
outreach_stats AS (
    SELECT customer_id, count(*) AS service_contacts
    FROM features.v_service_outreach
    GROUP BY customer_id
),
message_stats AS (
    SELECT customer_id, count(*) AS past_messages
    FROM features.v_campaign_contacts
    GROUP BY customer_id
),
click_stats AS (
    SELECT customer_id, count(DISTINCT delivery_id) AS past_clicked_messages
    FROM features.v_response_events
    WHERE event_type = 'CLICKED'
    GROUP BY customer_id
)
SELECT c.customer_id,
       features.cutoff()::date - c.registered_at::date AS days_since_registered,
       os.days_since_last_order,
       COALESCE(os.orders_24m, 0)        AS orders_24m,
       COALESCE(os.orders_90d, 0)        AS orders_90d,
       COALESCE(os.ordered_value_inr, 0) AS ordered_value_inr,
       COALESCE(os.kept_value_inr, 0)    AS kept_value_inr,
       COALESCE(cs.categories_bought, 0) AS categories_bought,
       cs.top_category,
       pr.declared_category,
       COALESCE(ss.sessions_90d, 0)      AS sessions_90d,
       COALESCE(ss.cart_adds_90d, 0)     AS cart_adds_90d,
       COALESCE(ts.tickets_open, 0)      AS tickets_open,
       COALESCE(ts.tickets_total, 0)     AS tickets_total,
       fs.avg_rating,
       COALESCE(ms.past_messages, 0)          AS past_messages,
       COALESCE(ks.past_clicked_messages, 0)  AS past_clicked_messages,
       COALESCE(sv.service_contacts, 0)       AS service_contacts,
       pr.preferred_language,
       pr.preferred_channel,
       pr.declared_budget_band,
       'v1'::text                AS feature_version,
       features.cutoff()::text   AS cutoff_exclusive,
       now()                     AS built_at
FROM source.customers c
LEFT JOIN order_stats    os USING (customer_id)
LEFT JOIN category_stats cs USING (customer_id)
LEFT JOIN session_stats  ss USING (customer_id)
LEFT JOIN ticket_stats   ts USING (customer_id)
LEFT JOIN feedback_stats fs USING (customer_id)
LEFT JOIN outreach_stats sv USING (customer_id)
LEFT JOIN message_stats  ms USING (customer_id)
LEFT JOIN click_stats    ks USING (customer_id)
LEFT JOIN features.v_preferences pr USING (customer_id)
WHERE c.registered_at::date < features.cutoff()::date;

ALTER TABLE features.customer_features_v1 ADD PRIMARY KEY (customer_id);
