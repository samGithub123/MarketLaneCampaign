# Phase 1 — Data Understanding & Preparation

## Goal
Build a trustworthy, reproducible data foundation for MarketLane Campaign Lab: understand the 24 source tables, enforce cutoff/leakage rules, resolve grain/duplication issues, and produce versioned customer-level feature tables ready for segmentation and experiments.

## Depends on
- Project brief: [`../Project_Requirements.md`](../Project_Requirements.md)
- Source data as SQL: `../../database/source/` (`01_source_tables.sql` + `seed/*.sql`); guides in `../../reference/` (`DATA_GUIDE.md`, `data/data_dictionary.csv`)
- Tech stack: [`../Tech_Stack.md`](../Tech_Stack.md)

## Stack & Code Location
- PostgreSQL 18 (local). All SQL lives in `database/`: `source/` (original tables + seed, loaded into schema `source`, read-only) and `migrations/` (numbered application changes). Applied by `database/apply_migrations.py`, which skips files already applied. No CSV is used.
- Feature builder: `database/migrations/006_customer_features_v1.sql` (SQL only; aggregates each table to customer grain before joining, into `features.customer_features_v1`).
- Audit script: `database/audit/*.sql` queries, run by `database/audit/build_report.py` → `evidence/data_audit.md`; ER diagram in `evidence/er_diagram.md`.

## Scenarios Owned
SC21 (future leakage / duplicate sessions).

## Dev Tasks
- [ ] **Environment bootstrap (first)**
  - [x] Create database `marketlane_db` in local PostgreSQL 18, set `codebase/.env`, run `python database/apply_migrations.py` (loads the 24 source tables and seed data, then application schemas; `source` is read-only via triggers).
  - [x] Add a `/health` route that confirms DB connectivity.
  - [ ] Start the provider spike and classmate recruitment (see phases README, Track A).
- [x] **Inventory the data pack**
  - [x] Load all 24 source tables (actual names: `customers`, `products`, `warehouses`, `orders`, `order_items`, `deliveries`, `app_sessions`, `support_tickets`, `customer_feedback`, `service_outreach`, `customer_preferences`, `channel_consents`, `suppression_list`, `product_economics`, `product_inventory`, `offer_catalog`, `marketing_campaigns`, `message_variants`, `campaign_deliveries`, `response_events`, `marketing_orders`, `campaign_policies`, `documents`, `metadata`) into the Postgres `source` schema; record row counts, columns, primary keys, foreign keys, and date ranges. Verify row counts against `reference/data/dataset_manifest.json`.
  - [x] Document table grain (customer, order, order_item, session export row vs logical session, message attempt, response event, etc.).
  - [x] Produce a reproducible data-audit artifact (script + markdown summary) with counts, null rates, distinct keys, and anomalies. Include **at least two reproducible queries on real analytical risks, each with a stated consequence** (e.g. session duplicates 149,218 rows vs 148,846 logical sessions; raw join inflation of orders × items × sessions; 553 `UNKNOWN_ASOF` statuses; 104 customers with no orders).
- [x] **Understand relationships**
  - [x] Map entity relationships (customers → orders → order_items → products/warehouses; sessions/deliveries/support/feedback/service_outreach; campaign tables).
  - [x] Confirm how to join safely at the correct grain; note many-to-one risks.
  - [x] Explicitly document: do **not** join the older 1,200-customer MarketLane population to this dataset (matching IDs are not identity evidence).
- [x] **Handle data quality issues**
  - [x] Detect and handle duplicates; specifically dedupe session-export rows (372 repeated session IDs across 149,218 rows) without inflating activity/spend.
  - [x] Define missing-value handling rules (keep null/unknown vs impute) and document per feature.
  - [x] Note that consent is a **latest snapshot only** (no event log); past consent is unknown and reported as such. `UNKNOWN` consent is not consent.
  - [x] Validate referential integrity and flag orphan records.
- [x] **Apply cutoff / leakage controls**
  - [x] Define the cutoff: **1 January 2026 00:00 Asia/Kolkata** for all model/feature inputs.
  - [x] Exclude/ignore post-cutoff information from features; keep 553 `UNKNOWN_ASOF` post-cutoff status updates as unknown (do not guess).
  - [x] Add automated cutoff-leakage checks (tests/assertions) for feature-building pipelines.
- [x] **Define clocks and modes (foundational)**
  - [x] Model two clocks/modes: `SIMULATED` (business clock; historical lab experiment starts **5 Jan 2026**) and `LIVE_TEST` (actual provider/server timestamps).
  - [x] Ensure schema/design keeps `SIMULATED` and `LIVE_TEST` records separate in storage, queries, UI, and reporting.
- [x] **Build customer-level feature tables**
  - [x] Aggregate to customer grain before joining/counting (orders, lines, sessions, support, feedback, outreach, message history).
  - [x] Create cutoff-safe features: recency, purchase frequency, gross/retained value, category breadth/affinity, app/cart intent, contact history, service friction, declared preferences.
  - [x] Include registered customers with little/no recent activity.
  - [x] Document scaling/encoding choices for downstream clustering.
  - [x] Version the feature table (`feature_version`, build timestamp, cutoff, code revision/seed where relevant).
  - **Feature rules (agreed):**
    - All 5,200 registered customers get one row, including those with no orders.
    - Order counts, recency and ordered value exclude `CANCELLED` orders.
    - Value kept counts only `DELIVERED` orders; `RETURNED` and `UNKNOWN_ASOF` orders are not counted.
    - A customer with no orders has empty days-since-last-order and zero counts and values.
    - Each table is summarised per customer before joining.
- [x] **Set cross-cutting foundations**
  - [x] Define core IDs: customer, campaign, experiment, arm assignment, message attempt, event, trace/run.
  - [x] Draft event/state model covering: draft vs approved, assigned vs sent, provider accepted vs delivered, open vs click/reply, purchase vs retained purchase, synthetic vs live, test vs rollout, numerical leader vs supported winner.
  - [x] Plan durable storage for immutable message/offer snapshots and idempotency keys (used in Phases 3-7).
  - [x] Create Postgres schemas (`source`, `features`, `segments`, `campaign`, `experiment`, `sim`, `delivery`, `audit`) and core tables with a `mode` column (`SIMULATED` / `LIVE_TEST` / `OFFLINE_SYNTHETIC`). Control outcomes key on **assignment**, not delivery.
  - [x] Add audit/trace-id conventions and the cost ledger tables (`audit.tool_cost_ledger`, `audit.model_usage`) matching `reference/templates/tool_cost_ledger.csv` and `model_usage.csv` (provider, request count, tokens/size, latency, status, retries, cost).
  - [x] Stub the minimal auth layer (JWT + roles viewer/analyst/manager/approver) and the `eligibility()` interface so later phases plug into them.
  - [x] Verify one real OpenAI call works end to end and is logged in `audit.model_usage` (derisk the LLM requirement early).
  - [x] Decide and register the primary metric: **retained contribution per customer**; companion: retained purchase per customer.

## Deliverables
- `evidence/data_audit.md` (or equivalent) with reproducible counts/findings.
- Versioned customer feature table (e.g., `customer_features_v1`) + build script.
- Data-handling notes: cutoff rule, `UNKNOWN_ASOF` handling, dedupe rule, grain rules, mode/clock definition.
- Schema/migration draft for core entities and event states.

## Acceptance Criteria
- All 24 tables inventoried with grain/PK/FK documented.
- Feature pipeline uses only pre-cutoff data; leakage test passes.
- Session duplicate handling is explicit and does not inflate metrics.
- `UNKNOWN_ASOF` values remain unknown (no imputation-as-fact).
- Feature table is customer-grain, versioned, and reproducible from source + code.
- Mode/clock separation (`SIMULATED` vs `LIVE_TEST`) is defined in schema/docs.

## Evidence to Capture
- Table inventory + row counts.
- Before/after dedupe counts for session exports.
- Cutoff-leakage test output.
- Feature dictionary (name, definition, window, source tables, missing policy).