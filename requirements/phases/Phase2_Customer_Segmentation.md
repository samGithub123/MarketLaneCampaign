# Phase 2 — Customer Segmentation

## Goal
Derive interpretable, cutoff-safe customer clusters from the Phase 1 feature table, justify the segmentation choice, and translate cluster profiles into testable campaign hypotheses.

## Depends on
- Phase 1 versioned customer feature table + data-handling notes.
- Brief requirements: no supplied fitted clusters; hypotheses, not ground truth.

## Stack & Code Location
pandas + scikit-learn in `codebase/backend/app/modules/analytics/` (`clustering.py`, `profiling.py`). Results stored in Postgres schema `segments`; exposed via FastAPI `/segments` and the Next.js **Segments** page. Exports to `evidence/cluster_profiles.csv` (template: `reference/templates/cluster_profiles.csv`).

## Scenarios Owned
SC01 (profiles and hypotheses), SC08 (tiny-cluster awareness; sizes feed Phase 4).

## Dev Tasks
- [x] **Prepare modeling inputs**
  - [x] Select features from the cutoff-safe customer feature table; document inclusions/exclusions.
  - [x] Handle missing values explicitly (impute/flag) and record the policy per feature.
  - [x] Apply scaling/encoding appropriate to chosen algorithm(s); keep a reproducible preprocessing pipeline.
  - [x] Include registered customers with little/no recent activity (define how sparse profiles are represented).
- [x] **Implement clustering**
  - [x] Choose candidate algorithm(s) (e.g., k-means, hierarchical, GMM/other) with justification for data shape and interpretability.
  - [x] Compare cluster counts (`k`) and stability (e.g., seeded reruns, subsample/bootstrap stability, silhouette/other fit metrics).
  - [x] Evaluate actionability, not score alone (can marketing act differently per cluster?).
  - [x] **Power-aware k choice:** estimate eligible customers per cluster (exact-channel `OPTED_IN`, not suppressed, no unresolved ticket; ~14% of customers have an open ticket) and the resulting per-arm sizes under the planned split. Prefer a k whose clusters can support a test, and report which clusters are underpowered.
  - [x] Select a defensible final `k`/model; record random seed and parameters.
- [x] **Version and persist outputs**
  - [x] Persist `feature_version`, `cluster_model_version`, `cluster_run_id`, seed, parameters, and assignment timestamp.
  - [x] Store per-customer cluster assignment with confidence/diagnostics where applicable.
  - [x] Ensure assignments are reproducible from frozen inputs/config.
- [x] **Profile and name clusters**
  - [x] Compute per-cluster summaries using underlying business measures (recency, frequency, value, category affinity, intent, contact history, service friction, preferences).
  - [x] Provide representative examples/slices per cluster (anonymized/synthetic-safe).
  - [x] Name clusters from evidence (clear business names, not just numeric IDs).
  - [x] Explain small groups and new/sparse customers; define fallback/handling policy.
- [x] **Generate campaign hypotheses**
  - [x] For each cluster, write testable hypotheses (e.g., active but category-specific, browsing without buying, becoming inactive, value-sensitive, needs service first).
  - [x] Mark hypotheses explicitly as hypotheses (not ground truth).
  - [x] Identify eligibility/permission/service cautions per cluster (feeds Phase 3).
- [ ] **Optional comparisons (if useful)**
  - [ ] Compare purchase/engagement/service-oriented segmentations separately.
  - [ ] If multiple segmentations exist, label them distinctly; do not assume numeric IDs align across models.
  - Skipped: one segmentation is enough for the capstone deadline.

## Deliverables
- Clustering pipeline/script with config and seed.
- Cluster comparison report (k comparison, stability, fit, actionability rationale).
- `evidence/cluster_profiles.md` (or equivalent) with names, sizes, business metrics, examples, and hypotheses.
- Versioned cluster assignment table/artifact.

## Acceptance Criteria
- No pre-fitted clusters used; model is derived from Phase 1 cutoff-safe features.
- Final cluster choice is justified by stability/fit and business actionability.
- Every cluster has an evidence-based name, profile, and at least one testable hypothesis.
- Small/sparse/new-customer handling is documented.
- Cluster outputs are versioned and reproducible.

## Evidence to Capture
- k-selection/stability metrics and plots/tables.
- Cluster size distribution (including small clusters for SC08 awareness).
- Feature importance / distinguishing traits per cluster.
- Final `cluster_model_version` and parameters.