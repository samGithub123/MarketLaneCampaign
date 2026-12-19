# Phase 7 — Approval & Delivery

## Status (19 Dec 2026)
Built and tested with one real Gmail send to the developer's own address, including the confirmation, click and mock checkout.
Still open:
- No classmate from another team has been registered yet.
- The Cloudflare tunnel has not been used for a real send, so no message has been opened on another device.
- No delivery status screen in the web app; `live list` shows the states in the terminal.
- No background worker process: queued sends go out when `live send` or `live run` is used.
- Rollout is one command per person, not an automatic pass over the rollout pool.
- A hosted database is not chosen.

## Goal
Safely execute approved campaigns through real provider integrations for opted-in classmates, with idempotent dispatch, receipt/opt-out handling, and strict separation of live-test and simulated data.

## Depends on
- Phase 3 approval/eligibility/suppression/roles.
- Phase 4/6 decision and rollout-pool selection.
- Phase 1 mode separation, IDs, audit/cost ledger fields.

## Stack & Code Location
Worker process in `codebase/worker/` using a Postgres-backed job table (`FOR UPDATE SKIP LOCKED`), provider adapters in `codebase/backend/app/modules/delivery/`, webhook endpoints in FastAPI (signature-verified). Postgres schema `delivery` holds logical sends, provider attempts, callbacks, recipient registry, and frequency/budget reservations. Idempotency enforced by unique constraints (campaign + recipient + treatment + window). Evidence: `evidence/live_integration_receipts/` (redacted only), `evidence/trace.jsonl`.

## Scenarios Owned
SC05 (execution-time recheck), SC06, SC15, SC16, SC17, SC19, SC23.

## Dev Tasks
- [ ] **Provider/integration spike (start in Phase 1)**
  - [ ] Select 2 useful live capabilities beyond model call. Local Postgres is not "hosted": pair a hosted data/auth capability (e.g. Supabase or Neon) with real external messaging (e.g. Resend email), or document an equivalent. Final choice pending (see `Tech_Stack.md` open decisions).
  - [ ] Confirm provider capabilities: send API, receipts/webhooks/status, opt-out handling, rate limits, pricing fields.
  - [x] Document what “accepted/delivered/read” means for the chosen provider (accepted != delivered/read).
- [ ] **Live-test recipient management**
  - [ ] Register >=2 opted-in classmates from other teams as `LIVE_TEST` accounts.
  - [x] Verify destination ownership and collect explicit channel permission + opt-out path.
  - [x] Store real endpoints securely (not in source CSVs/submission); use allowlist.
  - [x] Create test personas covering selected clusters; cap/dedupe physical recipient across personas (SC17). Dedupe key = normalized physical destination (hash), enforced across personas and campaigns by a unique constraint.
  - [x] Build the recipient-side interaction path: signed, expiring click/reply/opt-out/mock-checkout links hitting a FastAPI endpoint that records actual events with deduplicated IDs. Live copy is prefixed as a classroom demonstration; offers are fictional and non-redeemable.
  - [x] Verify webhook authenticity (signature) and validate links. Seed `.test` addresses and `TEST_PUSH_` tokens are rejected before any provider call.
- [x] **Approval and pre-send checks**
  - [x] Require approved immutable copy/offer/channel before send.
  - [x] Revalidate eligibility, consent, suppression, opt-out, quiet hours, stock/offer/budget immediately before dispatch.
  - [x] Block synthetic identities (`.test`, `TEST_PUSH_`) before any real provider call (SC16).
  - [x] Block opted-out/suppressed recipients (SC05/15).
- [x] **Idempotent dispatch**
  - [x] Implement durable send records with idempotency keys (campaign+recipient+treatment+window).
  - [x] Handle timeout/duplicate callback/retry safely: one logical send (SC06).
  - [x] Make worker restarts/retries/concurrent rollout safe (SC19).
  - [x] Reserve/check frequency and budget atomically where possible.
- [x] **Provider integration and receipts**
  - [x] Send real requests to allowlisted verified destinations only.
  - [x] Record actual provider/server timestamps, request/response IDs, status, errors, retries, latency, cost.
  - [x] Reconcile callbacks/webhooks into distinct states: queued/sent/accepted/delivered/failed/bounced/open/click/reply/opt-out as supported.
  - [x] Do not fabricate delivery/read states.
- [ ] **Rollout execution**
  - [ ] Route approved cluster-specific treatment to remaining eligible unexposed rollout-pool customers (live-test personas).
  - [x] Keep holdout/control protected.
  - [x] If experiment inconclusive, allow only clearly labelled approved fixture routing (not “winner”).
  - [x] Do not bypass physical-recipient frequency limits to show every cluster.
- [ ] **Safety/failure handling**
  - [x] Bound retries; on budget exhaustion pause/queue safely with true cost recorded (SC23).
  - [ ] Surface blocked/failed/pending states in UI.
  - [x] Keep secrets server-side; redact recipient/provider proof in evidence.

## Deliverables
- Provider adapter(s) + config (`.env.example`, no secrets).
- Dispatch worker/service with idempotency and retry handling.
- Recipient registry (secure) and allowlist enforcement.
- Delivery/receipt event tables and status UI.
- Redacted live-send evidence (request/receipt screenshots/logs).

## Acceptance Criteria
- Real peer message sent to allowlisted opted-in classmate and interaction recorded.
- Duplicate callbacks/timeouts do not create duplicate logical sends.
- Opted-out/synthetic/unauthorised recipients are blocked before provider call.
- `LIVE_TEST` records are separate from `SIMULATED` stats.
- Provider accepted != delivered/read is represented correctly.
- Budget exhaustion/retries are bounded and safely paused/queued.

## Evidence to Capture
- Redacted provider request + receipt/response IDs.
- Recipient-side message + click/reply/opt-out/mock-checkout proof.
- Blocked synthetic send log (SC16).
- Duplicate callback reconciliation trace (SC06).
- Budget exhaustion pause/queue trace (SC23).