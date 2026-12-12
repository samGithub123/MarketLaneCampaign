-- Checks that foreign keys alone do not guarantee. Every count should be 0.
SELECT 'feedback customer differs from order' AS check_name, count(*) AS problems
FROM source.customer_feedback f JOIN source.orders o USING (order_id)
WHERE f.customer_id <> o.customer_id
UNION ALL
SELECT 'ticket customer differs from order', count(*)
FROM source.support_tickets t JOIN source.orders o USING (order_id)
WHERE t.customer_id <> o.customer_id
UNION ALL
SELECT 'event customer differs from delivery', count(*)
FROM source.response_events e JOIN source.campaign_deliveries d USING (delivery_id)
WHERE e.customer_id <> d.customer_id
UNION ALL
SELECT 'marketing order customer differs from delivery', count(*)
FROM source.marketing_orders m JOIN source.campaign_deliveries d USING (delivery_id)
WHERE m.customer_id <> d.customer_id
UNION ALL
SELECT 'order with more than one delivery', count(*)
FROM (SELECT order_id FROM source.deliveries GROUP BY order_id HAVING count(*) > 1) a
UNION ALL
SELECT 'order with no items', count(*)
FROM source.orders o
WHERE NOT EXISTS (SELECT 1 FROM source.order_items i WHERE i.order_id = o.order_id)
UNION ALL
SELECT 'policy pointing to missing document', count(*)
FROM source.campaign_policies p LEFT JOIN source.documents d ON d.doc_id = p.source_doc_id
WHERE d.doc_id IS NULL;