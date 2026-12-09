# Phase 5 — Response Simulator

## Goal
Build an explicit, justified, repeatable response simulator that generates realistic campaign outcomes (including organic control purchases, delays, refunds, and failures) for experiment evaluation.

## Depends on
- Phase 1 features/data and mode/clock rules.
- Phase 3 eligibility/suppression and immutable treatment records.
- Phase 4 frozen assignments and experiment config.

## Stack & Code Location
Pure-Python/NumPy package in `codebase/simulator/` (importable, with its own tests), wrapped by `codebase/backend/app/modules/simulation/` and run as worker jobs. Events go to Postgres `sim.events` (`mode = SIMULATED`). Interfaces follow `the interface idea in reference/SIMULATOR_SPEC.md` (`ResponseSimulator.simulate(run_id, seed, assignment, profile, treatment, context)`; `treatment=None` is control). Draws are hash-derived from `seed|run_id|customer_id|event_key`.

## Scenarios Owned
SC07 (fatigue effect), SC09 (identical treatments), SC11 (organic control), SC12 (delayed refund), SC15 (bounce/no-response states).

## Dev Tasks
- [ ] **Define simulation contract**
  - [ ] Inputs: customer history/profile, immutable treatment or control, offer, channel, language, time, previous contact load, seed, observation clock.
  - [ ] Outputs: timestamped events, purchases/refunds, monetary amounts, and simulation-policy/version evidence.
  - [ ] Use `SIMULATED` mode and business clock (starts 5 Jan 2026); never mix with `LIVE_TEST`.
- [ ] **Design the probability/behavior model (explicit)**
  - [ ] Document model structure, variables, interactions, parameters, and limitations.
  - [ ] **Calibrate from data:** baseline organic purchase rate and basket size from the customer's pre-cutoff orders; delivery bounce (~5.4%), open (~35%), click, purchase, refund (22/192) and unsubscribe rates from the 3,600 seed attempts. The seed campaigns are observational, so message *uplift* parameters are explicit assumptions: document and run a sensitivity check (≥1 parameter and ≥1 seed change).
  - [ ] Include baseline purchase propensity (organic) independent of message.
  - [ ] Include message effects conditioned on relevance, timing, preference/consent context, fatigue/contact load, offer/value sensitivity, and service friction where appropriate.
  - [ ] Model channel/offer/time treatment bundles (do not assume copy-only effect).
  - [ ] Avoid forbidden shortcuts: no single fixed `Bernoulli(p=0.18)` as the model; no LLM-opinion outcome generator; no arm-wins-by-construction; no logic keyed to numeric cluster IDs (IDs can permute).
  - [ ] Derive copy/offer attributes from immutable content. If an LLM assigns style/relevance tags, validate and freeze them before testing.
  - [ ] Demonstrate: a cluster with differing plausible responses by treatment bundle, an identical-copy null test, one organic control purchase, a bounce/no-response case, a delayed refund, replay stability, and a changed-seed sensitivity check.
- [ ] **Implement event generation**
  - [ ] Generate possible outcomes: delivery failure, no response, open, click, reply, treatment-related purchase; plus organic purchase in all arms including control.
  - [ ] Generate delayed purchases/refunds over time; ensure retained contribution can change after refund (SC12).
  - [ ] Deduplicate events; ensure stable event IDs and timestamps.
  - [ ] Respect prior contact load/fatigue and cross-campaign caps (SC07).
- [ ] **Repeatability and safety**
  - [ ] Make runs deterministic for same inputs + seed + simulation version.
  - [ ] Ensure row order does not create favorable rerolls.
  - [ ] Make reruns/replays safe (no duplicate logical events on replay).
  - [ ] Store `simulation_policy_version`, seed, config hash, and code version.
- [ ] **Economics inputs/outputs**
  - [ ] Emit gross value, discount, refund, COGS/recovered COGS, fulfilment, return handling, and contact costs needed for contribution.
  - [ ] Use consistent purchase windows and return maturity metadata.
  - [ ] Mark synthetic monetary outcomes clearly as simulated.
- [ ] **Validation/tests**
  - [ ] Unit tests for determinism, control organic purchases, delayed refunds, fatigue effects, dedupe, and no-row-order bias.
  - [ ] Sanity checks: identical treatments produce statistically similar expected response (SC09).
  - [ ] Scenario harness hooks for SC06/07/09/11/12/21.

## Deliverables
- `simulator/` (or equivalent) implementation with documented model.
- Simulation config/policy file (`simulation_policy_versioned`).
- Simulation run logs/events table populated for test runs.
- Automated tests for determinism and key behaviors.

## Acceptance Criteria
- Same seed + same inputs => same outputs.
- Control arm can produce organic purchases.
- Delayed refunds occur and update retained outcomes.
- No fabricated delivery/read states; event states are distinct.
- Model assumptions/parameters/limitations are documented.
- No hardcoded arm superiority.

## Evidence to Capture
- Simulation policy doc (model, parameters, limitations).
- Replay proof (identical run output/hash).
- Control-vs-treatment organic purchase evidence (SC11).
- Delayed refund timeline updating retained value (SC12).