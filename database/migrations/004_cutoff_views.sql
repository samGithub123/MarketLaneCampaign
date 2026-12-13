-- One definition of the cutoff, read from the dataset metadata.
CREATE FUNCTION features.cutoff() RETURNS timestamp
LANGUAGE sql STABLE AS
$$ SELECT value::timestamp FROM source.metadata WHERE key = 'feature_cutoff_exclusive' $$;

CREATE OR REPLACE VIEW features.v_sessions AS
SELECT DISTINCT ON (session_id)
       session_id, customer_id, started_at::timestamp AS started_at,
       COALESCE(NULLIF(device_type, ''), 'UNKNOWN')    AS device_type,
       COALESCE(NULLIF(traffic_source, ''), 'UNKNOWN') AS traffic_source,
       pages_viewed, product_views, add_to_cart_events, duration_seconds
FROM source.app_sessions
WHERE started_at::timestamp < features.cutoff()
ORDER BY session_id, session_export_id;

-- A status changed on or after the cutoff is not known: keep it UNKNOWN_ASOF.
CREATE VIEW features.v_orders AS
SELECT order_id, customer_id, placed_at::timestamp AS placed_at, warehouse_id, channel,
       CASE WHEN NULLIF(status_updated_at, '')::timestamp < features.cutoff()
            THEN order_status ELSE 'UNKNOWN_ASOF' END AS order_status,
       CASE WHEN NULLIF(status_updated_at, '')::timestamp < features.cutoff()
            THEN status_updated_at::timestamp END AS status_updated_at,
       shipping_fee_inr, payment_method
FROM source.orders
WHERE placed_at::timestamp < features.cutoff();

-- A resolution on or after the cutoff had not happened yet: the ticket counts as open.
CREATE VIEW features.v_support_tickets AS
SELECT ticket_id, customer_id, order_id, opened_at::timestamp AS opened_at, issue_type, priority,
       CASE WHEN NULLIF(resolved_at, '')::timestamp < features.cutoff()
            THEN resolved_at::timestamp END AS resolved_at,
       CASE WHEN NULLIF(resolved_at, '')::timestamp < features.cutoff()
            THEN resolution_status ELSE 'OPEN' END AS resolution_status
FROM source.support_tickets
WHERE opened_at::timestamp < features.cutoff();

CREATE VIEW features.v_feedback AS
SELECT feedback_id, order_id, customer_id, submitted_at::timestamp AS submitted_at, rating_1_to_5
FROM source.customer_feedback
WHERE submitted_at::timestamp < features.cutoff();

CREATE VIEW features.v_service_outreach AS
SELECT outreach_id, customer_id, contacted_at::timestamp AS contacted_at, reason, channel, contact_result
FROM source.service_outreach
WHERE contacted_at::timestamp < features.cutoff();

CREATE VIEW features.v_campaign_contacts AS
SELECT delivery_id, campaign_id, variant_id, customer_id,
       assigned_at::timestamp AS assigned_at, NULLIF(sent_at, '')::timestamp AS sent_at,
       provider_status, contact_cost_inr
FROM source.campaign_deliveries
WHERE assigned_at::timestamp < features.cutoff();

CREATE VIEW features.v_response_events AS
SELECT event_id, delivery_id, customer_id, event_type, event_time::timestamp AS event_time
FROM source.response_events
WHERE event_time::timestamp < features.cutoff();

CREATE VIEW features.v_preferences AS
SELECT customer_id, declared_category, preferred_language, preferred_channel,
       preferred_send_hour, quiet_start_hour, quiet_end_hour, declared_budget_band,
       updated_at::timestamp AS updated_at
FROM source.customer_preferences
WHERE updated_at::timestamp < features.cutoff();
