-- Checks that foreign keys alone do not guarantee. Every count should be 0.
-- Check 1: feedback must belong to the customer who placed the order
SELECT 'feedback customer differs from order' AS check_name, count(*) AS problems
-- Join feedback to its order
FROM source.customer_feedback f JOIN source.orders o USING (order_id)
-- Count the mismatches
WHERE f.customer_id <> o.customer_id
-- Stack the next check under the previous one
UNION ALL
-- Check 2: the same for support tickets
SELECT 'ticket customer differs from order', count(*)
-- Join tickets to orders
FROM source.support_tickets t JOIN source.orders o USING (order_id)
-- Count the mismatches
WHERE t.customer_id <> o.customer_id
UNION ALL
-- Check 3: a response event and its message must name the same customer
SELECT 'event customer differs from delivery', count(*)
-- Join events to messages
FROM source.response_events e JOIN source.campaign_deliveries d USING (delivery_id)
-- Count the mismatches
WHERE e.customer_id <> d.customer_id
UNION ALL
-- Check 4: the same for marketing orders
SELECT 'marketing order customer differs from delivery', count(*)
-- Join them to messages
FROM source.marketing_orders m JOIN source.campaign_deliveries d USING (delivery_id)
-- Count the mismatches
WHERE m.customer_id <> d.customer_id
UNION ALL
-- Check 5: an order should have at most one delivery
SELECT 'order with more than one delivery', count(*)
-- Count orders that have more
FROM (SELECT order_id FROM source.deliveries GROUP BY order_id HAVING count(*) > 1) a
UNION ALL
-- Check 6: every order should have items
SELECT 'order with no items', count(*)
-- Look at all orders
FROM source.orders o
-- Keep those with no matching item row
WHERE NOT EXISTS (SELECT 1 FROM source.order_items i WHERE i.order_id = o.order_id)
UNION ALL
-- Check 7: every policy should point to an existing document
SELECT 'policy pointing to missing document', count(*)
-- LEFT JOIN keeps policies even when no document matches
FROM source.campaign_policies p LEFT JOIN source.documents d ON d.doc_id = p.source_doc_id
-- Those are the problems
WHERE d.doc_id IS NULL;