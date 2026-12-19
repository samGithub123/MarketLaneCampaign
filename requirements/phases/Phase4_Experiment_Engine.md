# Phase 4 — Experiment Engine

## Goal
Implement within-cluster randomized A/B testing with a preserved control and rollout pool, frozen pre-registration, reproducible assignment, and experiment tracking.

## Depends on
- Phase 2 cluster assignments (`cluster_model_version`).
- Phase 3 campaign/audience/eligibility/approval domain.
- Phase 1 cutoff/mode rules and audit IDs.

## Stack & Code Location
`codebase/backend/app/modules/experiment/` (registration, allocation, diagnostics), NumPy/SciPy/statsmodels; Postgres schema `experiment`; Next.js **Experiments** page. Assignment uses a hash-derived seed per customer (same approach as `the hash-seeded draw idea in reference/SIMULATOR_SPEC.md`) so row order never changes an assignment. Evidence: `evidence/experiment_plan.md` (template: `reference/templates/experiment_plan.md`).

## Scenarios Owned
SC02, SC08, SC22.

## Dev Tasks
- [x] **Experiment registration (freeze before outcomes)**
  - [x] Create experiment plan record capturing: feature/cluster version, eligible population snapshot, immutable messages/offers/channels/treatment bundles, primary metric, practical effect threshold, guardrails, sample size, seed, observation/maturity windows, uncertainty method, multiple-testing plan.
  - [x] Require registration/freeze before assignment/outcome viewing for test runs.
  - [x] Version experiment plans; prevent silent edits after freeze (new version instead).
  - [x] **Pre-register quantitative decision thresholds** in the frozen plan: confidence level, practical effect threshold (INR contribution/customer), contribution guardrail, minimum n per arm, SRM p-value cutoff, and maturity rule.
  - [x] **Pre-register the analysis method**: primary metric is retained contribution per customer (zeros and negatives included), analysed with bootstrap/permutation CI vs control; companion metric retained-purchase rate via two-proportion or exact test. Multiple-testing correction across variants and clusters: Holm (family-wise) or BH (FDR), chosen and documented before outcomes.
  - [x] **Analysis timing:** one fixed horizon at maturity (start 2026-01-05 10:00; purchase window 7 days; maturity 14 days). Any interim looks are labelled interim and cannot call a winner unless a valid sequential rule is pre-registered.
- [x] **Within-cluster randomization**
  - [x] Randomize within each cluster (not globally across incompatible clusters).
  - [x] Assign disjoint arms: variant A, variant B, control (no message), rollout pool (untouched).
  - [x] Support configurable proportions (default illustrative 20/20/20/40) with documented rounding.
  - [x] Ensure stable assignments: same inputs + seed => same assignment.
- [x] **Assignment integrity**
  - [x] Persist assignment table with customer, cluster, experiment version, arm, seed/config hash, timestamp.
  - [x] Guarantee no customer is in multiple arms for the same experiment.
  - [x] Exclude rollout pool from test analysis until a supported decision.
  - [x] Keep control no-message during observation period (organic outcomes still allowed).
- [x] **Sample size and power awareness**
  - [x] Compute/record planned sample size and minimum detectable effect assumptions.
  - [x] Flag underpowered clusters (e.g., 12-customer cluster) as `INSUFFICIENT_EVIDENCE` risk, not forced winners (SC08).
  - [x] Surface per-cluster arm counts and eligibility totals.
- [x] **Experiment diagnostics**
  - [x] Check sample-ratio mismatch (SRM) and record status (SC22).
  - [x] Detect/record peeking events; enforce registered analysis/maturity window (SC22).
  - [x] Handle identical A/B treatments as an equivalence/sanity case (SC09): the engine must not call a copy winner from chance differences (simulator side is Phase 5).
  - [ ] Randomize after eligibility filtering and identity dedupe, within cluster; preserve immutable assignments if consent later changes (suppress contact, keep the assignment in the intention-to-treat denominator, disclose observation limits). *(randomized after eligibility, within group, with later opt-outs keeping their arm; duplicate-identity dedupe, SC17, is not built)*
- [x] **Tracking and observability**
  - [x] Expose experiment status, arm counts, assignment manifest, and freeze metadata in workspace.
  - [x] Add trace IDs for registration, assignment, and analysis runs.

## Deliverables
- Experiment registration schema + API/UI.
- Randomization/assignment service (seeded, reproducible).
- `evidence/frozen_experiment_plan.*` template/output for a real run.
- Assignment manifest/report (per cluster, per arm counts).

## Acceptance Criteria
- Assignments are within-cluster, disjoint, and reproducible.
- Control and rollout pool are preserved correctly.
- Experiment plan is frozen before outcomes; changes create a new version.
- SRM and underpowered-cluster warnings are visible.
- Small clusters do not produce forced winners.

## Evidence to Capture
- Frozen plan record (all required fields).
- Assignment manifest with arm counts per cluster.
- Re-run proof: same seed/config yields identical assignments.
- SRM check output / SC22 scenario evidence.