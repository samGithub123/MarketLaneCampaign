# Phase 3 — Campaign Management

## Goal
Implement the campaign workspace domain: audience eligibility, consent/suppression, campaign/message/offer lifecycle, approvals, and role-based access controls that are reused by simulation and live delivery.

## Depends on
- Phase 1 schema/event model and mode separation.
- Phase 2 cluster assignments and hypotheses.
- Brief rules for consent, suppression, offers, quiet hours, and backend authorization.

## Stack & Code Location
FastAPI routers/services in `codebase/backend/app/` (`core/` auth + RBAC, `modules/` campaign + eligibility); Postgres schema `campaign` and `audit`; Next.js **Campaigns** page. Eligibility is a single service reused by simulation, approval, and dispatch.

## Scenarios Owned
SC03, SC04, SC05 (freeze recheck logic), SC07 (cap enforcement), SC13, SC14, SC18 (offer policy), SC24 (RBAC block).

## Dev Tasks
- [ ] **Define domain model and states**
  - [ ] Model campaigns, audiences, variants/treatments, offers, approvals, assignments, sends, and delivery/response events. *(campaigns, variants, offers, approvals, audience done; assignments in Phase 4, sends and events in Phases 5 and 7)*
  - [x] Implement lifecycle states: draft → approved → scheduled/queued → running → paused/completed/blocked (as applicable).
  - [x] Store immutable snapshots for approved message copy, offer, channel, language, and treatment bundle.
  - [ ] Distinguish: draft vs approved, test vs rollout, `SIMULATED` vs `LIVE_TEST`. *(draft vs approved and SIMULATED vs LIVE_TEST done; test vs rollout comes with Phase 4)*
- [x] **Roles and backend authorization**
  - [x] Define roles: viewer, marketing analyst, campaign manager, approver, service/internal ops as needed.
  - [x] Enforce backend authorization (not UI-only): viewers cannot create/approve/launch/roll out campaigns.
  - [x] Log authorization denials with trace IDs (supports SC24).
- [x] **Eligibility, consent, and suppression gate (single source of truth)**
  - [x] Build a reusable eligibility service used by simulation, approval, and live dispatch.
  - [x] Enforce exact-channel consent (preference does not grant permission) (SC03).
  - [x] Enforce suppression/opt-out checks at audience freeze and **recheck before execution** (SC05, SC15).
  - [x] Suppress unresolved support cases / route service-first where required (SC04).
  - [x] Enforce cross-campaign overlap/fatigue caps (SC07): maximum **2 promotions / customer / channel / rolling 7 days** across all campaigns (policy `P02`), counted from reservations, not just completed sends.
  - [x] Treat `UNKNOWN` consent as not consented; only `OPTED_IN` on the exact channel (`EMAIL` or `PUSH`) passes. Suppression channel `ALL` blocks every channel.
  - [x] Enforce quiet-hours/local-time rules (23:00 local send → queue to permitted time with reason) (SC14).
  - [x] Return explicit exclusion reasons per customer (auditable).
- [x] **Campaign creation workspace**
  - [x] UI/API to select cluster/audience and view cluster profile + hypothesis.
  - [x] Show eligible counts and exclusion reasons.
  - [x] Create/manage message variants (A/B/...) with declared channel/language/timing.
  - [x] Attach only approved offers; block unapproved discount/authority (SC18 guardrail).
  - [x] Support holdout/control (no-message) configuration.
- [ ] **Offer/stock/budget validation**
  - [x] Validate offer eligibility (category, `valid_from`/`valid_until`, minimum basket, discount % and cap), stock (`product_inventory`, 45 zero-stock SKUs), and aggregate budget/subsidy (INR 100,000 limit, `P05`) before approval and before dispatch (SC13). Note offers expire **2026-01-31**; the experiment and rollout must fall within validity.
  - [ ] Load economics inputs (`product_economics`, `offer_catalog`) used by Phases 5 and 6, so budget and contribution rules share one source. *(offer_catalog used now; product_economics is read directly in Phases 5 and 6)*
  - [x] Cost over-budget discount/shipping subsidy explicitly.
  - [x] Revalidate when stock/offer/budget changes; block or queue safely with reason.
- [x] **Approval workflow**
  - [x] Capture approval request, approver identity, timestamp, and decision.
  - [x] Prevent launch/send without required approval.
  - [x] Freeze approved artifacts (copy/offer/channel/audience rules) for experiment traceability.
- [ ] **Auditability**
  - [x] Record who changed what and when (campaign, variant, offer, approval, suppression decisions).
  - [ ] Attach `campaign_id`, `experiment_id`/`version`, and `trace_id` to actions. *(campaign_id and trace_id done; experiment_id/version in Phase 4)*

## Deliverables
- Campaign management schema/migrations.
- Eligibility/suppression service with reason codes.
- Campaign workspace UI/API (profiles, eligibility, variants, offers, approval, status).
- RBAC policy/middleware and authorization tests.

## Acceptance Criteria
- Viewer cannot launch/approve (backend enforced).
- No message can be scheduled/sent without passing eligibility + consent + suppression + approval checks.
- Opt-out after freeze is rechecked before execution.
- Exclusion reasons are visible per customer.
- Approved copy/offer/treatment is immutable and traceable.

## Evidence to Capture
- Sample eligibility report with exclusion reasons.
- Authorization deny log for viewer write attempt.
- Approval record showing frozen message/offer snapshot.