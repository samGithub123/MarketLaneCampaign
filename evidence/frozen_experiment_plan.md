# Frozen experiment plan

A plan was written, frozen and then attacked through the real API. It ran inside a transaction that was rolled back afterwards. Every field the brief requires is in the frozen record below: cluster and feature version, the eligible-population snapshot (count and fingerprint), the approved messages and offers (the bundle), the primary metric, practical effect threshold, guardrail, sample-size rule, seed, windows, uncertainty method and multiple-testing plan.

## Frozen plan, version 1

```json
{
  "experiment_id": "EXP-CMP-c5c49af3",
  "version": 1,
  "campaign_id": "CMP-c5c49af3",
  "status": "FROZEN",
  "cluster_run_id": "run_046760e57cad",
  "cluster_id": 1,
  "cluster_model_version": "kmeans_v1",
  "seed": 20260105,
  "split": {
    "A": 0.2,
    "B": 0.2,
    "POOL": 0.4,
    "CONTROL": 0.2
  },
  "primary_metric": "retained_contribution_per_customer",
  "companion_metric": "retained_purchase_per_customer",
  "practical_effect_inr": 25.0,
  "guardrail_inr": 5.0,
  "confidence_level": 0.95,
  "min_n_per_arm": 100,
  "srm_p_cutoff": 0.001,
  "purchase_window_days": 7,
  "maturity_days": 14,
  "starts_at": "2026-01-05T10:00:00",
  "analysis_at": "2026-01-19T10:00:00",
  "analysis_method": "Primary: retained contribution per customer (zeros and negatives included), difference versus control, 95% bootstrap interval (10,000 resamples, seed from the plan). Companion: retained-purchase rate, two-proportion test versus control. One fixed look at maturity; earlier looks are labelled interim and cannot call a winner. Several variants and groups: Holm correction across all comparisons.",
  "multiple_testing": "HOLM",
  "interim_looks": "LABELLED_NO_WINNER",
  "population": {
    "eligible": 1113,
    "excluded": 591,
    "fingerprint": "4d3822bd469f1486605711256718c7399c0d13c98e963a322486297b517f5527"
  },
  "bundle": {
    "mode": "SIMULATED",
    "channel": "EMAIL",
    "variants": [
      {
        "label": "A",
        "language": "English",
        "offer_id": "OF05-D10",
        "snapshot_id": "SNP-CMP-c5c49af3-A-v1",
        "content_hash": "079842188f0a3b870de669d5be00a500ee67aebc4e1baa356a13efa468ad8b1e"
      },
      {
        "label": "B",
        "language": "English",
        "offer_id": "OF05-I",
        "snapshot_id": "SNP-CMP-c5c49af3-B-v1",
        "content_hash": "b22fe6c3acc85318518d0014a5d34b65f48c327b34e0bd162e1ceae6b479b321"
      }
    ]
  },
  "plan_hash": "81f81cc4fc7d209ccb3d8ade0489053af5fd9836675a8989a6af8b54f02cc799",
  "created_by": "manager",
  "created_at": "2026-12-19T06:51:54.254585+05:30",
  "frozen_by": "manager",
  "frozen_at": "2026-12-19T06:51:54.254585+05:30",
  "trace_id": "trc_d29c8fc8498c4e20a4827393258dd56d"
}
```

## Version history

| version | status | created_by | frozen_by | frozen_at | plan_hash |
|---|---|---|---|---|---|
| 2 | DRAFT | manager | None | None | None |
| 1 | FROZEN | manager | manager | 2026-12-19T06:51:54.254585+05:30 | 81f81cc4fc7d209ccb3d8ade0489053af5fd9836675a8989a6af8b54f02cc799 |

## Attempts around the freeze

### 1. Manager writes a draft plan (defaults)

`POST /experiments` answered **201**

```json
{
  "experiment_id": "EXP-CMP-c5c49af3",
  "version": 1,
  "status": "DRAFT",
  "trace_id": "trc_d29c8fc8498c4e20a4827393258dd56d"
}
```

### 2. Assigning customers before the plan is frozen: refused

`POST /experiments/EXP-CMP-c5c49af3/versions/1/assign as manager` answered **409**

```json
{
  "detail": {
    "message": "Freeze the plan before assigning customers",
    "reasons": [
      "PLAN_NOT_FROZEN"
    ]
  }
}
```

### 3. Analyst tries to freeze: refused (manager only)

`POST /experiments/EXP-CMP-c5c49af3/versions/1/freeze as analyst` answered **403**

```json
{
  "detail": "Your role may not do this (trace trc_9861f9219ee946d1af613e5861e737f8)"
}
```

### 4. Manager freezes the plan

`POST /experiments/EXP-CMP-c5c49af3/versions/1/freeze as manager` answered **200**

```json
{
  "experiment_id": "EXP-CMP-c5c49af3",
  "version": 1,
  "status": "FROZEN",
  "plan_hash": "81f81cc4fc7d209ccb3d8ade0489053af5fd9836675a8989a6af8b54f02cc799",
  "trace_id": "trc_2618f888be8d4d4b991113ca33ec2d95"
}
```

### 5. Analyst tries to change the frozen plan: refused

`PATCH /experiments/EXP-CMP-c5c49af3/versions/1 as analyst` answered **409**

```json
{
  "detail": {
    "message": "The plan is frozen: write a new version instead",
    "reasons": [
      "PLAN_FROZEN"
    ]
  }
}
```

### 6. A change is made as a new version instead (version 2, a draft)

`POST /experiments as manager` answered **201**

```json
{
  "experiment_id": "EXP-CMP-c5c49af3",
  "version": 2,
  "status": "DRAFT",
  "trace_id": "trc_0b31effc3f144b7e8d88153f99d86fd6"
}
```

## The database refuses the edit too

Even a direct SQL `UPDATE` of the frozen plan fails:

```
plan EXP-CMP-c5c49af3/1 is frozen: write a new version instead
```
