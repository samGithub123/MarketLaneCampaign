# MarketLane ER Diagram

How to read it: `||--o{` means one to many (one customer has many orders). `||--o|` means one to at most one.

## 1. Shopping data

```mermaid
erDiagram
    warehouses ||--o{ customers : "home warehouse"
    warehouses ||--o{ orders : fulfils
    customers ||--o{ orders : places
    orders ||--o{ order_items : contains
    products ||--o{ order_items : "sold as"
    orders ||--o{ deliveries : "shipped by"
    customers ||--o{ app_sessions : has
    customers ||--o{ support_tickets : raises
    orders ||--o{ support_tickets : about
    customers ||--o{ customer_feedback : gives
    orders ||--o{ customer_feedback : about
    customers ||--o{ service_outreach : receives
    products ||--o| product_economics : "costed by"
    products ||--o{ product_inventory : "stocked as"
```

## 2. Campaign data

```mermaid
erDiagram
    customers ||--o| customer_preferences : declares
    customers ||--o{ channel_consents : "consent per channel"
    customers ||--o{ suppression_list : "blocked by"
    marketing_campaigns ||--o{ message_variants : has
    offer_catalog ||--o{ message_variants : "used in"
    marketing_campaigns ||--o{ campaign_deliveries : sends
    message_variants ||--o{ campaign_deliveries : "sent as"
    customers ||--o{ campaign_deliveries : receives
    campaign_deliveries ||--o{ response_events : produces
    customers ||--o{ response_events : performs
    campaign_deliveries ||--o{ marketing_orders : "followed by"
    customers ||--o{ marketing_orders : places
    products ||--o{ marketing_orders : bought
```

## Tables with no foreign keys
- `metadata`: dataset settings (cutoff, dates, seed).
- `documents`: the policy documents.
- `campaign_policies`: rule settings. Its `source_doc_id` points to `documents` by meaning, but no foreign key enforces it.

## Joins that can multiply rows
- A customer has many orders **and** many sessions: summarise each per customer before joining.
- An order has many items: sum items per order before adding order-level values such as shipping fee.
- A message delivery has many response events: count distinct deliveries, not event rows.