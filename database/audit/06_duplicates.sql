-- A. Before and after removing repeated sessions.
-- All rows in the export
SELECT count(*) AS export_rows,
       -- Different session IDs
       count(DISTINCT session_id) AS logical_sessions,
       -- Rows that are repeats
       count(*) - count(DISTINCT session_id) AS extra_rows,
       -- Cart adds counting every row
       sum(add_to_cart_events) AS cart_adds_raw,
       -- Cart adds counting each session once:
       (SELECT sum(add_to_cart_events) FROM (
            -- keep one row per session ID
            SELECT DISTINCT ON (session_id) add_to_cart_events
            -- from the sessions table
            FROM source.app_sessions
            -- choosing the first export row
            ORDER BY session_id, session_export_id) d) AS cart_adds_deduped
-- Data source for the totals
FROM source.app_sessions;

-- B. Are the repeats exact copies?
-- How many IDs repeat
SELECT count(*) AS repeated_ids,
       -- and how many of those repeats differ in any value
       count(*) FILTER (WHERE versions > 1) AS ids_with_different_values
-- Inner step: one line per repeated session ID
FROM (
    -- The session ID
    SELECT session_id,
           -- Count the different versions of its values
           count(DISTINCT (customer_id, started_at, device_type, traffic_source,
                           -- the values compared
                           pages_viewed, product_views, add_to_cart_events,
                           -- and the last of them
                           duration_seconds)) AS versions
    -- From the sessions table
    FROM source.app_sessions
    -- Group rows by session ID
    GROUP BY session_id
    -- Keep only IDs that appear more than once
    HAVING count(*) > 1
) x;