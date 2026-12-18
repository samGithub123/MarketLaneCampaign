# Approval record and frozen snapshot

A campaign was created, approved, rechecked and scheduled through the real API. It ran inside a transaction that was rolled back afterwards, so it created no campaign and used no budget. Variant, audience and budget results are real.

## Walkthrough

### 1. Manager creates a draft for the Engaged regulars group

`POST /campaigns as manager` answered **201**

```json
{
  "campaign_id": "CMP-24647f8a",
  "status": "DRAFT",
  "group": "Engaged regulars",
  "hypothesis": "A message about new items in the customer's top category, with no discount, raises retained contribution per customer compared with no message.",
  "trace_id": "trc_dcd3fdb9dae74f65a6d5c1b27d94812a"
}
```

### 2. Manager adds variant A (10% off)

`POST /campaigns/CMP-24647f8a/variants as manager` answered **201**

```json
{
  "campaign_id": "CMP-24647f8a",
  "variant": "A"
}
```

### 3. Manager tries copy that promises 90% off: refused

`POST /campaigns/CMP-24647f8a/variants as manager` answered **422**

```json
{
  "detail": {
    "message": "This offer or message is not allowed",
    "reasons": [
      "UNSUPPORTED_DISCOUNT_CLAIM"
    ]
  }
}
```

### 4. Manager adds variant B (information only)

`POST /campaigns/CMP-24647f8a/variants as manager` answered **201**

```json
{
  "campaign_id": "CMP-24647f8a",
  "variant": "B"
}
```

### 5. Audience before approval: counts and exclusion reasons

`GET /campaigns/CMP-24647f8a/audience as viewer` answered **200**

```json
{
  "members": 1704,
  "eligible": 1113,
  "excluded": 591,
  "exclusion_reasons": {
    "CONSENT_OPTED_OUT": 251,
    "CONSENT_UNKNOWN": 65,
    "OPEN_SUPPORT_TICKET": 325,
    "SUPPRESSED_COMPLAINT": 13
  },
  "per_arm": 222,
  "small_group_warning": false
}
```

### 6. Manager requests approval

`POST /campaigns/CMP-24647f8a/request-approval as manager` answered **200**

```json
{
  "campaign_id": "CMP-24647f8a",
  "approval_id": "APR-eead5a88",
  "status": "PENDING_APPROVAL",
  "trace_id": "trc_e2f5c1d7ff16495cbedf32381dffb4f7"
}
```

### 7. Manager tries to approve: refused

`POST /campaigns/CMP-24647f8a/approve as manager` answered **403**

```json
{
  "detail": "Your role may not do this (trace trc_a1f0338658a7454f91675a7f30448cce)"
}
```

### 8. Approver approves: copy, offers and audience are frozen

`POST /campaigns/CMP-24647f8a/approve as approver` answered **200**

```json
{
  "approval_id": "APR-eead5a88",
  "status": "APPROVED",
  "eligible": 1113,
  "variants": [
    {
      "label": "A",
      "snapshot_id": "SNP-CMP-24647f8a-A-v1",
      "content_hash": "6b21e88d212b95a70956771ff4cc8751faca627ef735493dedafa15588f46b87",
      "offer_id": "OF05-D10",
      "language": "English"
    },
    {
      "label": "B",
      "snapshot_id": "SNP-CMP-24647f8a-B-v1",
      "content_hash": "b66b2b8298b506f0e46747dc883f057cded58e965e8816c83d253e023db6579e",
      "offer_id": "OF05-I",
      "language": "English"
    }
  ],
  "budget": [
    {
      "variant": "A",
      "commitment_id": "BUD-897675a533dd",
      "amount_inr": 13356.0
    }
  ],
  "campaign_id": "CMP-24647f8a",
  "trace_id": "trc_0c2f3c46f92e45cbaea93d3802f85dfe"
}
```

### 9. Manager tries to add a variant after approval: refused

`POST /campaigns/CMP-24647f8a/variants as manager` answered **409**

```json
{
  "detail": {
    "message": "Variants can only be changed while the campaign is a draft (it is APPROVED)",
    "reasons": []
  }
}
```

### 10. Customer CU000008 opts out after the freeze; the manager rechecks before sending

`POST /campaigns/CMP-24647f8a/recheck as manager` answered **200**

```json
{
  "frozen_eligible": 1113,
  "still_eligible": 1112,
  "dropped": 1,
  "dropped_reasons": {
    "CONSENT_OPTED_OUT": 1
  },
  "checked_for": "2026-01-05 10:00:00",
  "campaign_id": "CMP-24647f8a",
  "trace_id": "trc_70acc3c759114b42a424085fd8410ee7"
}
```

### 11. Manager schedules the campaign

`POST /campaigns/CMP-24647f8a/schedule as manager` answered **200**

```json
{
  "campaign_id": "CMP-24647f8a",
  "status": "SCHEDULED",
  "frozen_eligible": 1113,
  "still_eligible": 1112,
  "dropped": 1,
  "dropped_reasons": {
    "CONSENT_OPTED_OUT": 1
  },
  "checked_for": "2026-01-05 10:00:00",
  "trace_id": "trc_ea3a2dcb9d674ae189a0559b61a769e8"
}
```

## The approval record (what was frozen)

```json
{
  "approval_id": "APR-eead5a88",
  "status": "APPROVED",
  "requested_by": "manager",
  "requested_at": "2026-12-19T04:39:09.334943+05:30",
  "decided_by": "approver",
  "decided_at": "2026-12-19T04:39:09.334943+05:30",
  "decision_note": "Evidence walkthrough",
  "frozen": {
    "mode": "SIMULATED",
    "budget": {
      "commitments": [
        {
          "variant": "A",
          "amount_inr": 13356.0,
          "commitment_id": "BUD-897675a533dd"
        }
      ],
      "assumed_redemption_rate": 0.15
    },
    "channel": "EMAIL",
    "audience": {
      "members": 1704,
      "eligible": 1113,
      "exclusion_reasons": {
        "CONSENT_UNKNOWN": 65,
        "CONSENT_OPTED_OUT": 251,
        "OPEN_SUPPORT_TICKET": 325,
        "SUPPRESSED_COMPLAINT": 13
      }
    },
    "variants": [
      {
        "label": "A",
        "language": "English",
        "offer_id": "OF05-D10",
        "snapshot_id": "SNP-CMP-24647f8a-A-v1",
        "content_hash": "6b21e88d212b95a70956771ff4cc8751faca627ef735493dedafa15588f46b87"
      },
      {
        "label": "B",
        "language": "English",
        "offer_id": "OF05-I",
        "snapshot_id": "SNP-CMP-24647f8a-B-v1",
        "content_hash": "b66b2b8298b506f0e46747dc883f057cded58e965e8816c83d253e023db6579e"
      }
    ],
    "cluster_id": 1,
    "hypothesis": "A message about new items in the customer's top category, with no discount, raises retained contribution per customer compared with no message.",
    "campaign_id": "CMP-24647f8a",
    "control_share": 0.2,
    "cluster_run_id": "run_046760e57cad",
    "experiment_start": "2026-01-05 10:00:00"
  }
}
```

## Immutable message snapshots

| snapshot_id | variant_id | version | offer_id | channel | language | content_hash |
|---|---|---|---|---|---|---|
| SNP-CMP-24647f8a-A-v1 | CMP-24647f8a-A | 1 | OF05-D10 | EMAIL | English | 6b21e88d212b95a70956771ff4cc8751faca627ef735493dedafa15588f46b87 |
| SNP-CMP-24647f8a-B-v1 | CMP-24647f8a-B | 1 | OF05-I | EMAIL | English | b66b2b8298b506f0e46747dc883f057cded58e965e8816c83d253e023db6579e |

## Budget set aside

| offer_id | amount_inr | mode | status |
|---|---|---|---|
| OF05-D10 | 13356.0 | SIMULATED | RESERVED |

## Customers skipped by the recheck (the frozen audience is unchanged)

Step 10 and step 11 each ran a recheck, so the customer appears once for each (compare the trace IDs).

| customer_id | reasons | checked_for | trace_id |
|---|---|---|---|
| CU000008 | ['CONSENT_OPTED_OUT'] | 2026-01-05 10:00:00 | trc_70acc3c759114b42a424085fd8410ee7 |
| CU000008 | ['CONSENT_OPTED_OUT'] | 2026-01-05 10:00:00 | trc_ea3a2dcb9d674ae189a0559b61a769e8 |

## Audit trail for this campaign

| occurred_at | actor_id | actor_role | action | outcome |
|---|---|---|---|---|
| 2026-12-18 23:09:09.334943+00:00 | manager | manager | CREATE_CAMPAIGN | ALLOWED |
| 2026-12-18 23:09:09.334943+00:00 | manager | manager | ADD_VARIANT | ALLOWED |
| 2026-12-18 23:09:09.334943+00:00 | manager | manager | ADD_VARIANT | ALLOWED |
| 2026-12-18 23:09:09.334943+00:00 | manager | manager | REQUEST_APPROVAL | ALLOWED |
| 2026-12-18 23:09:09.334943+00:00 | approver | approver | APPROVE_CAMPAIGN | ALLOWED |
| 2026-12-18 23:09:09.334943+00:00 | manager | manager | RECHECK_AUDIENCE | ALLOWED |
| 2026-12-18 23:09:09.334943+00:00 | manager | manager | SCHEDULE_CAMPAIGN | ALLOWED |
