-- A. Before and after removing repeated sessions.
SELECT count(*) AS export_rows,
       count(DISTINCT session_id) AS logical_sessions,
       count(*) - count(DISTINCT session_id) AS extra_rows,
       sum(add_to_cart_events) AS cart_adds_raw,
       (SELECT sum(add_to_cart_events) FROM (
            SELECT DISTINCT ON (session_id) add_to_cart_events
            FROM source.app_sessions
            ORDER BY session_id, session_export_id) d) AS cart_adds_deduped
FROM source.app_sessions;

-- B. Are the repeats exact copies?
SELECT count(*) AS repeated_ids,
       count(*) FILTER (WHERE versions > 1) AS ids_with_different_values
FROM (
    SELECT session_id,
           count(DISTINCT (customer_id, started_at, device_type, traffic_source,
                           pages_viewed, product_views, add_to_cart_events,
                           duration_seconds)) AS versions
    FROM source.app_sessions
    GROUP BY session_id
    HAVING count(*) > 1
) x;