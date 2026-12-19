# The applied SQL files, explained

The files in `source/` and `migrations/` have no line comments added here, on purpose.
`apply_migrations.py` stores a fingerprint of each file and stops if an applied file changes, even by a comment.
This page explains them instead.
Migration 010 and later carry their own comments, so they are not repeated here. Migrations 016 to 019 (Phases 4 to 6) are also summarised at the end of this page.

## Source files (`source/`)

| File or line | What it does |
|---|---|
| `00_create_source_schema.sql` | Creates the schema `source`, which holds the original data |
| `01_source_tables.sql`, each `CREATE TABLE` | Creates one original table. `PRIMARY KEY` = unique ID, `REFERENCES` = must exist in another table, `NOT NULL` = may not be empty, `CHECK` = only these values |
| `01_source_tables.sql`, `CREATE INDEX` | Speeds up lookups by customer or by message |
| `01_source_tables.sql`, `CREATE VIEW v_marketing_order_margin` | Money kept from each marketing order: list value, minus discount, refund and costs, plus recovered cost |
| `seed/01` to `seed/24` | Only `INSERT` statements that load the rows |

## 001_create_schemas.sql

Each `CREATE SCHEMA IF NOT EXISTS` makes one folder-like area for tables, and does nothing if it already exists:
`features`, `segments`, `campaign`, `experiment`, `sim`, `delivery`, `audit`.

## 002_source_read_only.sql

| Code | What it does |
|---|---|
| `CREATE OR REPLACE FUNCTION public.reject_source_write() RETURNS trigger` | Defines a function that a trigger can run |
| `LANGUAGE plpgsql AS $$ ... $$` | Its body is written in PostgreSQL's procedural language |
| `RAISE EXCEPTION ...` | Stops the statement with an error naming the table and the action |
| `DO $$ ... $$` | Runs a block of code once |
| `DECLARE t record` | A variable holding one table's details |
| `FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'source' LOOP` | Repeats for every source table |
| `EXECUTE format('CREATE TRIGGER ... %I', t.tablename)` | Builds and runs a trigger for that table; `%I` inserts the table name safely |
| `BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE` | The trigger fires before any kind of write |
| `FOR EACH STATEMENT` | Once per statement, not once per row |

## 003_clean_sessions.sql

| Code | What it does |
|---|---|
| `CREATE VIEW features.v_sessions AS` | A saved query that behaves like a table |
| `SELECT DISTINCT ON (session_id)` | Keeps one row for each session ID |
| `started_at::timestamp` | Converts text into a date and time |
| `COALESCE(NULLIF(device_type, ''), 'UNKNOWN')` | Empty text becomes `UNKNOWN` |
| `FROM source.app_sessions` | Reads the raw export |
| `ORDER BY session_id, session_export_id` | Decides which repeat is kept: the first |

## 004_cutoff_views.sql

The cutoff is the moment after which nothing may be used (1 January 2026).

| Code | What it does |
|---|---|
| `CREATE FUNCTION features.cutoff()` | Reads the cutoff from the dataset's `metadata` table, so it is defined once |
| `STABLE` | The result does not change during one query |
| `CREATE OR REPLACE VIEW features.v_sessions` | Replaces the 003 view, adding `WHERE started_at < cutoff` |
| `v_orders`, `CASE WHEN status_updated_at < cutoff THEN order_status ELSE 'UNKNOWN_ASOF'` | A status changed after the cutoff is treated as unknown |
| `v_orders`, second `CASE` | The update time is left empty in the same situation |
| `v_orders`, `WHERE placed_at < cutoff` | Only orders placed before the cutoff |
| `v_support_tickets`, `CASE` on `resolved_at` | A ticket resolved after the cutoff still counts as `OPEN` |
| `v_feedback`, `v_service_outreach`, `v_campaign_contacts`, `v_response_events`, `v_preferences` | Each keeps only rows dated before the cutoff |
| `NULLIF(sent_at, '')` | Turns empty text into a real blank before converting |

## 005_modes_and_clocks.sql

| Code | What it does |
|---|---|
| `CREATE TYPE audit.mode AS ENUM (...)` | A column of this type accepts only `SIMULATED`, `LIVE_TEST` or `OFFLINE_SYNTHETIC` |
| `CREATE FUNCTION audit.experiment_start()` | Reads the start of the simulated clock from `metadata` |

## 006_customer_features_v1.sql

Builds one row per customer. `WITH name AS (...)` defines a temporary step used further down.

| Step | What it does |
|---|---|
| `CREATE TABLE ... AS` | Saves the result of the query as a table |
| `valid_orders` | Orders before the cutoff, without cancelled ones |
| `order_value` | Adds up the lines of each order |
| `order_stats` | Per customer: days since last order, orders in 24 months and 90 days, ordered value, and value kept (`DELIVERED` only) |
| `FILTER (WHERE ...)` | Counts or sums only the matching rows |
| `category_value` | Money per customer and category |
| `category_stats` | Number of categories, and the one with the most money (`array_agg ... ORDER BY value DESC` then `[1]`) |
| `session_stats` | Sessions and cart adds in the last 90 days |
| `ticket_stats` | All tickets and open tickets |
| `feedback_stats` | Average rating, to 2 decimals |
| `outreach_stats` | Number of service contacts |
| `message_stats` | Past marketing messages |
| `click_stats` | Past messages that were clicked (`DISTINCT` counts each message once) |
| Final `SELECT` | Puts the steps together, one column per feature |
| `COALESCE(x, 0)` | Shows 0 when the customer has no such records |
| `'v1'`, `features.cutoff()::text`, `now()` | Records the version, cutoff and build time |
| `LEFT JOIN ... USING (customer_id)` | Keeps every customer, even with no matching records |
| `WHERE c.registered_at::date < cutoff` | Only customers registered before the cutoff |
| `ALTER TABLE ... ADD PRIMARY KEY` | Guarantees one row per customer |

## 007_audit_tables.sql

| Code | What it does |
|---|---|
| `bigserial PRIMARY KEY` | An ID number that counts up by itself |
| `timestamptz NOT NULL DEFAULT now()` | Time with time zone, filled in automatically |
| `CHECK (outcome IN (...))` | Only the listed values are accepted |
| `jsonb NOT NULL DEFAULT '{}'` | Free-form details, empty by default |
| `CREATE INDEX ix_trace_log_trace` | Makes searching by trace ID fast |
| `audit.trace_log` | Who did what, and whether it was allowed |
| `audit.model_usage` | One row per AI call: tokens, time, status, cost |
| `audit.tool_cost_ledger` | One row per external service request |
| `numeric(14, 6)` | An exact number with 6 decimals, for money |

## 008_core_tables.sql

| Code | What it does |
|---|---|
| `campaign.message_snapshots` | The approved message and offer, frozen |
| `UNIQUE (variant_id, version)` | A version of a message exists once |
| `public.reject_change()` and `trg_immutable` | Refuse updates and deletes on that table |
| `experiment.assignments` | Which arm (A, B, CONTROL or POOL) each customer is in |
| `UNIQUE (experiment_id, experiment_version, customer_id)` | One arm per customer |
| `sim.events` | Simulated outcomes, linked to the assignment so control customers can buy |
| `CHECK (mode = 'SIMULATED')` | No live record can be stored here |
| `delivery.sends` | One row per real send |
| `idempotency_key ... UNIQUE` | The same send cannot be created twice |
| `delivery.events` | What the provider or recipient reported; the event ID removes duplicates |
| `CHECK (mode = 'LIVE_TEST')` | No simulated record can be stored in the delivery tables |

## 009_metric_registry.sql

| Code | What it does |
|---|---|
| `CREATE TABLE experiment.metric_registry` | The list of measures every experiment is judged by |
| `INSERT INTO ... VALUES` | Registers the primary measure, its companion and the guardrail |
| `CREATE TRIGGER trg_immutable` | The measures cannot be edited afterwards |

## 016_experiment_plans.sql

| Code | What it does |
|---|---|
| `CREATE TABLE experiment.plans` | One row per version of an experiment's plan, written down before anyone is assigned |
| `PRIMARY KEY (experiment_id, version)` | A change is a new version, never an edit |
| `primary_metric ... REFERENCES experiment.metric_registry` | The measure must be one registered in migration 009 |
| `split`, `seed` | The planned share per arm and the number that makes the random draw repeatable |
| `practical_effect_inr`, `guardrail_inr`, `confidence_level`, `min_n_per_arm`, `srm_p_cutoff` | The decision thresholds, fixed in advance |
| `purchase_window_days`, `maturity_days`, `starts_at`, `analysis_at` | The observation windows and the one fixed look at the results |
| `population`, `bundle`, `plan_hash` | A fingerprint of who is in the experiment, the approved messages, and a hash of the whole plan set at the freeze |
| `CHECK ((status = 'FROZEN') = (frozen_at ... IS NOT NULL))` | A frozen plan must say who froze it, when, and its hash |
| `experiment.guard_plan()` and `trg_guard_plan` | A plan starts as a draft; a draft can be edited or deleted; a frozen plan can never be edited or deleted |
| `experiment.require_frozen_plan()` and `trg_require_frozen_plan` | An assignment cannot be inserted unless that plan version is frozen |
| `trg_immutable ON experiment.assignments` | A saved assignment can never be changed or removed |

## 017_experiment_diagnostics.sql

| Code | What it does |
|---|---|
| `CREATE TABLE experiment.diagnostics` | A permanent log of the experiment's health checks and looks at the results |
| `kind` (`SRM`, `POWER`, `IDENTICAL_VARIANTS`, `PEEK`) | What was checked: split ratio, sample size, identical messages, or an early look |
| `status` (`OK`, `FLAGGED`, `INTERIM`, `FINAL`) | The result; FLAGGED stops a winner being called, INTERIM marks an early look |
| `details jsonb` | The numbers behind the result |
| `FOREIGN KEY (experiment_id, experiment_version)` | Each row belongs to a real plan version |
| `trg_immutable` | The log cannot be edited or deleted |

## 018_simulation_runs.sql

| Code | What it does |
|---|---|
| `CREATE TABLE sim.runs` | One row per simulation run: experiment, seed, policy and its hash, event count and fingerprint |
| `FOREIGN KEY (experiment_id, experiment_version)` | A run belongs to a real plan version |
| `ALTER TABLE sim.events ADD COLUMN run_id` | Which run made each event |
| `ADD COLUMN details jsonb` | The money breakdown behind an event |
| `trg_immutable` on `sim.runs` and `sim.events` | Runs and events can never be edited or deleted |

## 019_experiment_decisions.sql

| Code | What it does |
|---|---|
| `CREATE TABLE experiment.decisions` | One verdict per experiment per evaluation, with the numbers per arm |
| `CHECK ((status = 'SCALE') = (supported_winner IS NOT NULL))` | A winner is named exactly when the verdict is SCALE |
| `CHECK (status <> 'SCALE' OR mature)` | An interim look can never scale |
| `CREATE TABLE experiment.results` | Each variant's comparison with control |
| `trg_immutable` | Verdicts and results can never be edited or deleted |

## 020_live_recipients.sql

| Code | What it does |
|---|---|
| `CREATE TABLE delivery.recipients` | Real people who may be emailed: alias, address, a fingerprint of the address (unique) and consent |
| `CREATE TABLE delivery.personas` | Which customer groups a person stands in for; extra groups never make a second person |
| `CREATE TABLE delivery.consent_log` with `trg_immutable` | A permanent history of every confirmation and opt-out |
| `guard_recipient` trigger | Opting out cannot be undone, and an address cannot be changed |
| `fk_sends_recipient` | A send can only point at a registered person |

## 021_live_dispatch.sql

| Code | What it does |
|---|---|
| `ALTER TABLE delivery.sends ADD COLUMN ...` | Which message, the route label, queue and retry times, attempt count, hold reason and the provider's receipt |
| `routing` (`FIXTURE`, `SUPPORTED_WINNER`) | A test route is never presented as a proven winner |
| `CREATE TABLE delivery.attempts` | One row per provider call: outcome, error code, latency and cost |
| `UNIQUE (send_id, attempt_number)` | The same attempt cannot be recorded twice |
| `trg_immutable` | Attempts can never be edited or deleted |
