-- One row per logical session. The repeated export rows are exact copies, so keep the first.
CREATE VIEW features.v_sessions AS
SELECT DISTINCT ON (session_id)
       session_id,
       customer_id,
       started_at::timestamp AS started_at,   -- Asia/Kolkata local time
       COALESCE(NULLIF(device_type, ''), 'UNKNOWN')    AS device_type,
       COALESCE(NULLIF(traffic_source, ''), 'UNKNOWN') AS traffic_source,
       pages_viewed,
       product_views,
       add_to_cart_events,
       duration_seconds
FROM source.app_sessions
ORDER BY session_id, session_export_id;