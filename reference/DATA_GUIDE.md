# MarketLane campaign data guide

## 1. Business clock and source reuse
Feature cutoff is **2026-01-01 00:00:00 Asia/Kolkata**, exclusive. Source shopping
history covers January 2024 through December 2025. Plan a lab experiment from
5 January 2026 at 10:00; purchase follow-up is 7 days and maturity 14 days. This
is a historical lab clock. Actual LIVE_TEST provider timestamps use the real server
clock and remain separate from simulated business time.

The 5,200-customer raw CSVs came from the existing three-theme MarketLane kit.
They were not mixed with the separate older 1,200-customer dataset: matching-looking
customer IDs across independently generated populations are not join keys.
No saved clusters, fitted models or source solution notebooks are provided here.

## 2. Cutoff transformations
- Order placements all precede cutoff. 553 final statuses whose update occurs later
  became UNKNOWN_ASOF; their future update timestamp was nulled. Do not invent
  a final status. Delivery evidence may establish part of a customer's known state.
- Actual shipped/delivered timestamps after cutoff were masked; lateness is null
  where actual delivery is not yet known. Expected promise dates can remain future:
  an expectation is not an observed outcome.
- Feedback submitted after cutoff and tickets opened after cutoff were removed.
  Future ticket resolution dates were nulled and unresolved cases marked OPEN.
- 372 duplicate session IDs remain in 149,218 export rows. session_export_id is a
  unique row identifier, not the unique logical session. Students deduplicate.
- Source rows are synthetic, but retain operational ambiguities and varied histories.
The machine-readable source manifest records original hashes, counts and changes.

## 3. Table grain and purpose
| Table | Grain / purpose |
|---|---|
| customers | 5,200 registered customers, including low/zero recent activity |
| products | 480 SKUs; category, brand tier and list price |
| warehouses | 8 fulfilment locations |
| orders | One source order attempt; 48,680 records |
| order_items | One source order/SKU line; 104,246 records |
| deliveries | Source shipment outcome/promise linked to order |
| app_sessions | One export row; repeated logical session IDs exist |
| support_tickets | One known support case; null resolution means unresolved at cutoff |
| customer_feedback | One feedback submission known before cutoff |
| service_outreach | Historical service contact, not permission for marketing |
| customer_preferences | One synthetic declared preference profile/customer |
| channel_consents | Latest consent snapshot for customer/channel; not a complete historical event log |
| suppression_list | Additional complaint suppression; ALL applies to every channel |
| product_economics | SKU cost of goods, fulfilment, returns and recovery assumptions |
| product_inventory | SKU availability snapshot, including zero-stock records |
| offer_catalog | 24 offers across 8 categories; terms, caps, dates and budget |
| marketing_campaigns | Two historical synthetic observational campaigns |
| message_variants | Versioned seed campaign copy and offer/channel linkage |
| campaign_deliveries | 3,600 historical simulated attempts; one recipient/variant attempt |
| response_events | Timestamped delivered/open/click/purchase/refund/opt-out events |
| marketing_orders | Observed purchases during historical contact context, with economics |
| campaign_policies | Approved rule settings and source document IDs |
| documents | Three approved fictional policy files with integrity hashes |
| metadata | Clock, window, version, source and seed |

All source money is INR. Source order-item value is gross merchandise value, not
necessarily retained receipts or margin. The campaign cost/margin records are NEW
exercise assumptions, not economics measured from the old source history.

## 4. Joins and inflation risks
- orders.customer_id -> customers; orders.order_id -> order_items.order_id.
- order_items.sku -> products.sku -> product_economics/product_inventory.
- Session and support records join on customer_id but must be aggregated at their
  own grain BEFORE joining to order-level/customer-level features.
- Aggregate order-line values to one order; then aggregate customer features.
  Joining raw orders, lines, sessions and tickets can multiply revenue/counts.
- customer_preferences and channel_consents join by customer_id; consent also
  requires the exact channel. Preferred channel does not imply consent.
- campaign_deliveries -> response_events is one-to-many. Count DISTINCT logical
  deliveries/customers for funnel metrics; raw event counts are a separate measure.
- marketing_orders.delivery_id refers to historical contact context. These purchases
  can be organic; linkage is not proof that the message caused the purchase.
- Runtime CONTROL outcomes must link to an experiment ASSIGNMENT, not require a
  delivery row. Design new outcome tables that allow no-message organic purchases.

## 5. What students derive themselves
A cutoff-safe customer feature table and your own clustering. Candidate features:
purchase recency/frequency/value/category breadth, app activity/cart intent, category
mix, service friction, contact history and declared preferences. Explain transformations,
scaling, missing/zero activity, cluster count, stability and business interpretability.
No required algorithm or precomputed full-population feature matrix is supplied.

16 preview profile cards illustrate what a customer description can contain. They
are examples only, not a segment taxonomy or clustering answer. Placed-line value
on these cards is gross order intent; it is not a retained-sales label.

## 6. Eligibility before every send
Valid consent for the channel, no applicable suppression, no unresolved support
case, allowed local time, valid offer/stock/budget, valid destination for mode and
remaining frequency allowance. Cap at 2 promotions/customer/channel/rolling 7 days,
across campaigns. Recheck at execution; the frozen planned audience is not a licence
to ignore later opt-outs. Log exclusion reasons separately from experimental arms.
Service outreach history can be relevant context but is not itself consent.

## 7. Economics
For a marketing purchase:
contribution = list_value - discount - refund - COGS + recovered_COGS
               - fulfilment - return_handling.
Subtract messaging cost across assigned attempts to get customer contribution.
A bounced message may still cost money. A customer who does not buy contributes
zero before contact cost. A returned purchase can contribute a negative amount.
All base shipping subsidies are zero; cost any added subsidy explicitly.
Discount = min(gross * discount_pct, cap), only if minimum-basket terms are met.
Refund cannot exceed receipts after discount. Unit COGS/recovery are assumptions.

The view v_marketing_order_margin computes per-order contribution BEFORE contact
cost. Do not sum contact cost after joining it to multiple events or orders.
Primary experimental denominators use ALL randomized eligible assignments,
including non-delivered messages. Seed history has no randomized control/arms.

## 8. Synthetic, simulated and live are separate
Seed customer endpoints are `.test` aliases or TEST_PUSH_ placeholders. They must
never be passed to a real provider. Seed responses use OFFLINE_SYNTHETIC /
SEED_SIMULATOR and synthetic SIM- request IDs. They are not live receipts.
Your new simulator emits SIMULATED results. Opted-in peer accounts use LIVE_TEST
with actual provider IDs/times. LIVE_TEST clicks/replies do not establish synthetic
conversion uplift, sales revenue, or external market response.

## 9. Runtime state students must add
Versioned feature/cluster snapshots, audience eligibility reasons, experiment
registration, stable assignments, immutable treatments, response/outcome events,
approvals, logical send jobs, provider attempts, callbacks, consent events, budget/
frequency reservations and cost ledgers. Keep the source snapshot read-only.
A logical send is different from a provider retry/attempt. Deduplicate both sends
and callback events; provider acceptance is different from delivery or human read.

## 10. Useful starter queries (not a solution)
```sql
SELECT * FROM metadata;
SELECT order_status, COUNT(*) FROM orders GROUP BY order_status;
SELECT COUNT(*) AS export_rows, COUNT(DISTINCT session_id) AS logical_sessions
FROM app_sessions;
SELECT channel,status,COUNT(*) FROM channel_consents GROUP BY channel,status;
SELECT event_type,COUNT(*) FROM response_events GROUP BY event_type;
SELECT * FROM v_marketing_order_margin LIMIT 10;
```
Your data audit must include reproducible queries with consequences. At least two
should address real analytical/operational risks, not simply report row counts.

## 11. Scope limits
No real customer identities, payments, legal marketing advice, delivery infrastructure,
prevalidated campaigns or guarantees of real commercial uplift are included.
Source consent is a latest snapshot; reconstructing past consent without an event
log may be impossible and should be reported as unknown. A response simulator is
an explicit synthetic model, not evidence of actual psychology or market causality.

## 12. Small starter copy
The 50-customer database in data/preview contains the first 50 IDs plus their
linked transactions/events and required catalogue/policy dimensions. It is a
practice subset with a metadata warning, not the main evaluation population.
Regenerate another subset with scripts/make_small_sample.py and an ID CSV.
