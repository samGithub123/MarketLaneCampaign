# Feature Dictionary: `features.customer_features_v1`

- **Grain:** one row per registered customer (5,200).
- **Cutoff:** only data known before 2026-01-01 00:00 Asia/Kolkata.
- **Build:** `database/migrations/006_customer_features_v1.sql`; its checksum and apply time are in `public.schema_migrations`.
- **90 days** means on or after the cutoff minus 90 days. **All** means all history before the cutoff.

| Feature | Definition | Window | Source | If there is no data |
|---|---|---|---|---|
| days_since_registered | Days from registration to the cutoff | All | customers | Always present |
| days_since_last_order | Days from the last non-cancelled order to the cutoff | All | v_orders | Empty: never ordered |
| orders_24m | Non-cancelled orders | All (24 months) | v_orders | 0 |
| orders_90d | Non-cancelled orders | 90 days | v_orders | 0 |
| ordered_value_inr | Item value of non-cancelled orders | All | v_orders, order_items | 0 |
| kept_value_inr | Item value of DELIVERED orders only | All | v_orders, order_items | 0 |
| categories_bought | Distinct product categories ordered | All | v_orders, order_items, products | 0 |
| top_category | Category with the highest ordered value (ties: alphabetical) | All | same | Empty |
| declared_category | Category the customer declared | Latest | v_preferences | Empty |
| sessions_90d | Distinct app sessions | 90 days | v_sessions | 0 |
| cart_adds_90d | Add-to-cart events | 90 days | v_sessions | 0 |
| tickets_open | Tickets not resolved by the cutoff | All | v_support_tickets | 0 |
| tickets_total | Support tickets opened | All | v_support_tickets | 0 |
| avg_rating | Average feedback rating, 1 to 5 | All | v_feedback | Empty: not the same as a low rating |
| past_messages | Campaign message attempts, including bounces | All | v_campaign_contacts | 0 |
| past_clicked_messages | Messages with at least one click | All | v_response_events | 0 |
| service_contacts | Service outreach contacts | All | v_service_outreach | 0 |
| preferred_language | Declared language | Latest | v_preferences | Empty |
| preferred_channel | Declared channel; **not** consent | Latest | v_preferences | Empty |
| declared_budget_band | Declared budget band | Latest | v_preferences | Empty |
| feature_version, cutoff_exclusive, built_at | Version information | | | |

## Limits
- Value is item value before discounts, cost and refunds; it is not profit.
- Returned and `UNKNOWN_ASOF` orders are not in `kept_value_inr`.
- Consent and suppression are not features: eligibility checks them separately.

## Planned for clustering (Phase 2)
- Log-transform skewed values and counts, then standardise numeric features.
- Decide how to treat empty recency and rating before clustering, and record it.
- One-hot encode categories only if used.
