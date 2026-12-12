# MarketLane Campaign Lab — Phase Dev Tasks

This folder breaks the project into 9 implementation phases. Each file has goal, dependencies, stack/code location, scenarios owned, dev tasks, deliverables, acceptance criteria, and evidence to capture.

## Phase Index
1. [Phase 1 — Data Understanding & Preparation](Phase1_Data_Understanding_Preparation.md)
2. [Phase 2 — Customer Segmentation](Phase2_Customer_Segmentation.md)
3. [Phase 3 — Campaign Management](Phase3_Campaign_Management.md)
4. [Phase 4 — Experiment Engine](Phase4_Experiment_Engine.md)
5. [Phase 5 — Response Simulator](Phase5_Response_Simulator.md)
6. [Phase 6 — Evaluation & Decision Engine](Phase6_Evaluation_Decision_Engine.md)
7. [Phase 7 — Approval & Delivery](Phase7_Approval_Delivery.md)
8. [Phase 8 — AI Marketing Assistant](Phase8_AI_Marketing_Assistant.md)
9. [Phase 9 — Hardening & Submission](Phase9_Hardening_Submission.md)

## Suggested Sequence
Solo developer: follow phases 1→9 in order, with two parallel tracks started early.

- **Main track:** Phase 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9
- **Track A — provider spike (start in Phase 1, finish by Phase 3):** choose the two live capabilities (hosted data/auth + real messaging), create accounts, confirm send/receipt/opt-out/cost fields, and **recruit ≥2 classmates from other teams**. Recruiting depends on other people and is the longest lead-time item.
- **Track B — scenario tests (every phase):** each phase writes and runs the tests for the scenarios it owns (see below) and records them in `evidence/scenario_results.csv`; Phase 9 only validates and fills gaps.

## Tech Stack and Code Location
Stack: [../Tech_Stack.md](../Tech_Stack.md). SQL: `../../database/` (source tables, seed data, numbered migrations, `apply_migrations.py`). Code: `../../codebase/` (FastAPI backend, worker, simulator, Next.js frontend). Evidence: `../../evidence/`. Read-only source pack: `../../reference/`.

| Phase | Primary code location |
|---|---|
| 1 | `database/` (source load, migrations, `audit/`), `codebase/backend/app/modules/analytics/` |
| 2 | `codebase/backend/app/modules/analytics/` |
| 3 | `codebase/backend/app/modules/` (campaign, eligibility), `app/core/` (auth/RBAC) |
| 4 | `codebase/backend/app/modules/experiment/` |
| 5 | `codebase/simulator/` and `app/modules/simulation/` |
| 6 | `codebase/backend/app/modules/experiment/` (evaluation, decisions) |
| 7 | `codebase/worker/`, `app/modules/delivery/` |
| 8 | `codebase/backend/app/modules/assistant/` |
| 9 | `evidence/`, `codebase/README.md`, root docs |

## Scenario Ownership (SC01–SC24)
| Phase | Scenarios implemented and tested |
|---|---|
| 1 | SC21 |
| 2 | SC01, SC08 (cluster sizing awareness) |
| 3 | SC03, SC04, SC05, SC07 (cap), SC13, SC14, SC18 (offer policy), SC24 (RBAC) |
| 4 | SC02, SC08, SC22 |
| 5 | SC07 (fatigue), SC09, SC11, SC12, SC15 (sim states) |
| 6 | SC10, SC11, SC12, SC22 |
| 7 | SC05, SC06, SC15, SC16, SC17, SC19, SC23 |
| 8 | SC18, SC20, SC24 |
| 9 | Full re-run of SC01–SC24, gap fill, honest PASS/FAIL/NOT_IMPLEMENTED |

## Cross-Cutting Foundations (apply from Day 1)
- **Cutoff/leakage:** features use only data available before `2026-01-01 00:00 Asia/Kolkata`; keep `UNKNOWN_ASOF` unknown.
- **Two modes/clocks:** `SIMULATED` uses business clock (experiment starts 2026-01-05 10:00; purchase window 7 days; maturity 14 days); `LIVE_TEST` uses real provider/server timestamps. Every event row carries `mode`; never mix in stats/reporting.
- **Schema backbone (Postgres):** immutable message/offer snapshots; assignment vs send vs accepted vs delivered vs response vs purchase/refund states; idempotency keys; version/trace IDs. Control outcomes link to an **assignment**, not a delivery row.
- **RBAC/authz:** backend-enforced roles (viewer, analyst, manager, approver); viewer cannot launch/approve. A minimal auth layer and an `eligibility()` interface exist from Phase 1; rules are filled in during Phase 3.
- **Eligibility gate:** one reusable consent/suppression/eligibility service for simulation, approval, and live dispatch.
- **Audit/evidence:** capture frozen plans, trace IDs, cost/model ledgers, and redacted provider proof continuously. Fill the templates in `reference/templates/` as each phase completes.
- **Primary metric:** retained contribution per customer; companion: retained purchase per customer; contribution guardrail enforced.
- **Honesty rule:** unsupported/unknown = visible; `INCONCLUSIVE/BLOCKED/PAUSE` is acceptable when justified.
- **Judge-change readiness:** consent, copy, stock, seed, role, and metric inputs must be changeable from config and re-runnable quickly.

## Definition of Done (project-level)
- End-to-end flow works: profile → cluster → campaign → randomized test → simulation → decision → approval → safe live delivery → Q&A.
- SC01–SC24 matrix completed with evidence and honest statuses.
- Required deliverables present: `approach_and_results.pdf`, `product.md`, `architecture.md`, `codebase/`, `evidence/`.
- At least one real LLM interaction, and two live capabilities beyond the model call.
- No secrets or private peer endpoints in submission.
