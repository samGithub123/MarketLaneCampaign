# Data Handling Rules

`source` is never changed. Fixes are made in views and tables in `features`.

## 1. Duplicate sessions
- 372 repeated session IDs; all are exact copies.
- Rule: keep one row per `session_id` (view `features.v_sessions`).

| Measure | Before | After |
|---|---:|---:|
| Rows | 149,218 | 148,846 |
| Cart additions | 47,614 | 47,495 |

## 2. Missing values
| Column | Missing | Meaning | Rule |
|---|---:|---|---|
| deliveries.delivered_at | 2,518 | No delivery known at cutoff | Keep empty; not proof of failure |
| deliveries.days_late | 2,518 | No delivery date to compare | Keep empty; do not use 0 |
| deliveries.shipped_at | 2,095 | No shipment known at cutoff | Keep empty |
| app_sessions.traffic_source | 1,788 | Not recorded | Label UNKNOWN |
| app_sessions.device_type | 746 | Not recorded | Label UNKNOWN |
| support_tickets.resolved_at | 777 | Ticket still open | Keep empty; no promotions, route to service |
| orders.status_updated_at | 553 | Status UNKNOWN_ASOF | Keep unknown; never guess |

Rules for each customer feature are recorded in the feature dictionary when the features are built.

## 3. Consent
- Only the latest snapshot exists, with no event log. Past consent is unknown.
- Only `OPTED_IN` on the exact channel counts. `UNKNOWN` is not consent.
- Preferred channel is not consent.

| Channel | Opted in | Opted out | Unknown |
|---|---:|---:|---:|
| EMAIL | 4,227 | 724 | 249 |
| PUSH | 4,297 | 669 | 234 |

## 4. Integrity and orphan records
- 27 foreign keys are enforced by the database, so no orphan records exist for them.
- The 7 further checks in `database/audit/07_consistency.sql` all return 0.
- `campaign_policies.source_doc_id` has no foreign key; checked, none missing.

## 5. Cutoff
- Features use only what was known before 2026-01-01 00:00 Asia/Kolkata.
- They read from the views in `features`; a status not known by then stays `UNKNOWN_ASOF`.
- Checked by `codebase/backend/tests/test_cutoff.py`.

## 6. Modes and clocks
- `SIMULATED`: business clock, experiment starts 2026-01-05 10:00.
- `LIVE_TEST`: real server and provider timestamps.
- `OFFLINE_SYNTHETIC`: supplied campaign history.
- Every event record carries one mode. Simulated events go in schema `sim`, live sends in `delivery`, and results are never combined.
