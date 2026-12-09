# Phase 6 — Evaluation & Decision Engine

## Goal
Evaluate experiments with statistical and business rigor, compute incremental/economic impact, enforce guardrails, and produce explainable per-cluster decisions (`SCALE/CONTINUE/INCONCLUSIVE/PAUSE-HARM/BLOCKED`).

## Depends on
- Phase 4 frozen experiment/assignments.
- Phase 5 simulated (and later live-test) events/outcomes.
- Phase 3 eligibility/offer/budget rules.

## Stack & Code Location
`codebase/backend/app/modules/experiment/` (`evaluation.py`, `decisions.py`) using pandas/NumPy/SciPy/statsmodels; Postgres tables `experiment.results`, `experiment.decisions`; Next.js **Experiments** results view. Output file: `evidence/experiment_results.csv` (template in `reference/templates/`). The pack's `data/preview/experiment_metric_checks.csv` provides small invented accounting/inference cases to unit-test the metric code only; they are not results.

## Scenarios Owned
SC10, SC11, SC12, SC22 (analysis side).

## Dev Tasks
- [ ] **Metric computation**
  - [ ] Primary metric (registered in Phase 4): **retained contribution per customer** (zeros and negatives included, unique customers not event rows).
  - [ ] Report the companion metric (retained purchase/customer) and enforce the contribution guardrail.
  - [ ] Windows per assignment: purchase `[assignment_time, +7d)`, refund maturity `[assignment_time, +14d)`. Interim results are labelled and cannot produce `SCALE`.
  - [ ] Treat opens/clicks as engagement measures only (not success).
  - [ ] Use consistent purchase windows and deduplicated events.
- [ ] **Contribution/economics**
  - [ ] Implement per-order contribution: `gross value - discount - refund - COGS + recovered COGS - fulfilment - return handling`.
  - [ ] Subtract contact costs across attempts when calculating customer contribution.
  - [ ] Cost any over-budget discount/shipping subsidy explicitly.
  - [ ] Produce per-arm and per-cluster economic summaries.
- [ ] **Validity and statistical checks**
  - [ ] Use **all randomized eligible assignments** in denominator, including delivery failures.
  - [ ] Compare treatment vs **control**; do not claim incrementality from A-minus-B alone.
  - [ ] Check sample-ratio mismatch (SRM).
  - [ ] Check outcome maturity / return window before final decision (SC12).
  - [ ] Handle multiple comparisons according to registered plan (Holm or BH across variants and clusters).
  - [ ] Count unique purchasers separately from purchase events; use bootstrap/permutation for contribution/customer.
  - [ ] Report opt-outs per arm as a secondary safety guardrail.
  - [ ] Prevent peeking-based winner calls; respect registered analysis timing (SC22).
- [ ] **Decision engine**
  - [ ] Emit per-cluster decision: `SCALE`, `CONTINUE TESTING`, `INCONCLUSIVE`, `PAUSE/HARM`, or `BLOCKED`.
  - [ ] For each decision, record: sample sizes, maturity status, effect vs control, uncertainty, economics, guardrails, and rationale.
  - [ ] Block unsafe scaling when margin/contribution guardrail fails even if engagement wins (SC10).
  - [ ] Mark underpowered/small-cluster results as insufficient evidence when appropriate (SC08).
- [ ] **Rollout eligibility**
  - [ ] Identify eligible, unexposed rollout-pool customers in the selected cluster.
  - [ ] Keep no-message holdout protected.
  - [ ] Prevent blind resend to already-exposed/tested customers.
  - [ ] Revalidate consent/suppression/offer/stock/budget at rollout time.
- [ ] **Reporting**
  - [ ] Build results view: arm counts, metric tables, uncertainty, contribution, guardrails, decision, and evidence links.
  - [ ] Clearly label numerical leader vs supported winner.
  - [ ] Separate `SIMULATED` results from any `LIVE_TEST` observations.

## Deliverables
- Evaluation/decision service/module with tests.
- Decision record schema (`decision_id`, experiment version, cluster, status, rationale, metrics snapshot).
- Results dashboard/report view.
- Guardrail configuration (contribution, maturity, SRM, min sample/effect).

## Acceptance Criteria
- Decisions include effect vs control, uncertainty, maturity, and economics.
- Delivery failures remain in denominators.
- No scale decision when guardrails fail or evidence is immature/underpowered.
- Control arm is used for incrementality.
- Rollout targets only eligible unexposed rollout-pool customers.

## Evidence to Capture
- Per-cluster decision report with metrics and guardrails.
- Example where clicks win but margin loses => `PAUSE/HARM` or `BLOCKED` (SC10).
- Example showing organic control purchases included (SC11).
- SRM/peeking/maturity check outputs.