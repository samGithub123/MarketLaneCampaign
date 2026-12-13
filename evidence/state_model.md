# IDs, States and Traceability

## Core IDs
| ID | Identifies | Stored in |
|---|---|---|
| customer_id | a synthetic customer | source.customers |
| recipient_id | a registered LIVE_TEST person (never a source customer) | delivery (Phase 7) |
| campaign_id | a campaign | campaign (Phase 3) |
| experiment_id + version | a frozen experiment plan | experiment (Phase 4) |
| assignment_id | one customer's arm in one experiment version | experiment.assignments |
| snapshot_id | frozen message and offer | campaign.message_snapshots |
| send_id | one logical live send | delivery.sends |
| event_id | one event | sim.events, delivery.events |
| trace_id | all records created by one action | every table above and audit |

**Trace ID convention:** `trc_` followed by 32 random hex characters, created when an action starts and passed to every record it writes.

## States that must never be confused
| Distinction | How it is stored |
|---|---|
| draft vs approved | campaign status and approval record (Phase 3) |
| assigned vs sent | a row in experiment.assignments vs a SENT event or a send row |
| provider accepted vs delivered | send state ACCEPTED vs a DELIVERED event |
| open vs click/reply | separate event types |
| purchase vs retained purchase | PURCHASED event vs one with no refund by maturity |
| synthetic vs live | `mode`, plus separate schemas `sim` and `delivery` |
| test vs rollout | arm A, B, CONTROL vs POOL |
| numerical leader vs supported winner | decision record with uncertainty and guardrails (Phase 6) |

## Immutability and idempotency
- Approved copy and offer go into `campaign.message_snapshots`; the database rejects changes. A change means a new version.
- `delivery.sends.idempotency_key` is unique. It is built from campaign, recipient, treatment and time window, so a retry or a second worker cannot create a second send.
- `event_id` is a primary key, so a repeated callback or a replayed simulation cannot count twice.
