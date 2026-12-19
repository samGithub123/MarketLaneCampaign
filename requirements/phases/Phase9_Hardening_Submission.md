# Phase 9 — Hardening & Submission

## Goal
Validate end-to-end correctness, safety, and cost; produce the complete evidence pack and documentation required by the brief/rubric; and prepare a reliable 8-minute demo.

## Depends on
- Phases 1-8 implemented.
- Brief deliverables/rubric/demo script and SC01-SC24.

## Stack & Code Location
`evidence/`, root docs (`product.md`, `architecture.md`, `approach_and_results.pdf`), `codebase/README.md`. Scenario harness: `codebase/backend/tests/scenarios/` (one test per SC; scenario JSON in `reference/scenarios/`). Templates in `reference/templates/`. Submission ZIP: `TEAM_NAME_MarketLane_Campaign_Submission.zip`.

Scenario tests are written in the owning phases (see phases README); this phase **validates, re-runs, and fills gaps** and must not be the first time they are executed.

## Dev Tasks
- [ ] **Edge-case validation (SC01–SC24)**
  - [ ] Create a test matrix for SC01-SC24 with trigger, expected behavior, actual result, status (`PASS`/`FAIL`/`NOT_IMPLEMENTED`), evidence links, and experiment/version/trace IDs.
  - [ ] Execute each scenario in the appropriate mode (`SIMULATED` or `LIVE_TEST`).
  - [ ] Capture logs/screenshots/records for each case; be honest about gaps.
- [ ] **End-to-end and failure testing**
  - [x] Clean-start run from README instructions on a fresh environment.
  - [x] Validate concurrency/restart/idempotency (duplicate send/callback/restart).
  - [x] Validate authz boundaries (viewer cannot approve/launch).
  - [x] Validate leakage/cutoff checks and dedupe behavior.
  - [ ] Run load/smoke checks for the 30-day classroom benchmark shape (simulated) and bounded live-test sends.
- [ ] **Observability and traces**
  - [x] Ensure trace IDs connect campaign → experiment → assignment → send → receipt/response → decision.
  - [ ] Verify structured logs for blocks, retries, failures, budget pauses, and authorization denials.
  - [x] Redact secrets and real peer endpoints from logs/evidence.
- [ ] **Cost benchmarking and reporting**
  - [x] Record dated pricing for each real tool/provider used.
  - [ ] Capture actual usage: request counts, tokens/size, storage/egress, errors/retries, latency, setup cost, gross usage cost, free allowance/credits, cash spend.
  - [x] Produce measured sample: one complete simulated experiment, 20 marketing questions, and actual peer sends.
  - [ ] Produce 30-day classroom benchmark: 10 campaigns × 5,000 simulated customers; 500 questions; 100 actual peer test messages.
  - [x] Produce production estimate (estimate only): 50,000 actual messages/month on selected channel; do not send.
  - [x] Include one measured alternative (e.g. a smaller/local LLM vs the OpenAI model, or a second messaging provider) with quality/safety/latency trade-off.
  - [ ] Record dated pricing for OpenAI, the messaging provider, and the hosted data provider; show the free allowance (not reset per campaign) and cash spend. Keep within the INR 500 development ceiling.
  - [ ] Judge-change rehearsal: change consent, copy, stock, seed, role, or a metric input and re-run in minutes.
- [ ] **Documentation**
  - [x] Finalize `product.md` (users, journeys, requirements, acceptance criteria, states, segmentation, permission, experiment, simulation/live modes, decision/rollout, questions, metrics, limits).
  - [x] Finalize `architecture.md` (components/data flow, versions, randomization, simulator, economics/statistics, approval/dispatch, auth, secrets, concurrency, idempotency, callbacks, deployment, trade-offs).
  - [x] Finalize `approach_and_results.pdf` (8–12 pages) with problem, data audit, approach/alternatives, clusters, experiment/simulator, results, failures, guardrails, actual tools/costs, client readout.
  - [x] Finalize `codebase/README.md` clean-start instructions and `.env.example`.
  - [x] Ensure dependency locks/migrations/simulator tests are included.
- [ ] **Evidence pack**
  - [x] `evidence/` includes: frozen experiment plan, cluster profiles, 24 scenario outcomes, mode-separated results, actual traces, cost/model ledgers, redacted provider/recipient proof, demo instructions.
  - [x] Preserve source snapshot/provenance as required.
  - [x] Confirm no secrets/private peer destinations in ZIP.
- [ ] **Demo rehearsal (8 minutes)**
  - [ ] 0:00–1:00 problem + data audit + actionable cluster profiles.
  - [ ] 1:00–2:00 eligible audience + variants + registered A/B/control plan.
  - [ ] 2:00–4:00 simulated responses + mature results + supported/inconclusive decision.
  - [ ] 4:00–5:00 approved rollout + actual peer message + recipient action.
  - [ ] 5:00–6:00 block/failure/replay + recovery with trace evidence.
  - [ ] 6:00–7:00 two marketing questions with records/query evidence.
  - [ ] 7:00–8:00 actual tool usage/cost + benchmark projection + limits + next steps.

## Open at submission (19 December 2026)
Unticked above, or ticked with a limit:
- No separate `tests/scenarios/` folder; scenarios SC01-SC24 are tests spread across `codebase/backend/tests/`, mapped in `evidence/scenario_results.csv`.
- Classroom benchmark: simulated load and questions are measured or projected; the 100 peer messages were not sent.
- No hosted data provider, so no price for one.
- Judge-change rehearsal and the 8-minute demo are still to be practised.
- Traces and refusals are in `audit.trace_log` and `evidence/trace.jsonl`.

## Deliverables
- `approach_and_results.pdf`
- `product.md`
- `architecture.md`
- `codebase/` (runnable, clean start, tests, migrations, `.env.example`)
- `evidence/` (complete, redacted, mode-separated)

## Acceptance Criteria
- All SC01-SC24 have recorded outcomes with evidence or honest `NOT_IMPLEMENTED`.
- Clean-start setup works from README.
- Demo covers required 8-minute script.
- Cost report includes dated pricing, actual spend/usage, required benchmarks, and one alternative.
- No secrets/private endpoints in submission.
- Submission supports the rubric with measured evidence.

## Evidence to Capture
- SC01-SC24 matrix.
- Cost/model ledger.
- Trace screenshots/log exports (redacted).
- Demo recording checklist/runbook.