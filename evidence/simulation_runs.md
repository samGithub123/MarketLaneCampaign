# Simulation runs and replay proof

Every event below is `SIMULATED` on the business clock. A run is identified by experiment, plan version, seed and a hash of the policy. Event IDs are stable, so running again cannot add a second event.

## Saved runs

| run_id | experiment | seed | policy_version | events | suppressed | events_fingerprint |
|---|---|---|---|---|---|---|
| SIM-EXP-CMP-a2f4ca7e-v1-s20260105-0c09b26e | Sim test: Engaged regulars | 20260105 | sim-policy-1.0 | 1217 | 0 | c217c8814cbc1b26... |
| SIM-EXP-CMP-2f6dbbe7-v1-s20260105-0c09b26e | Sim test: Lapsed buyers | 20260105 | sim-policy-1.0 | 696 | 0 | 95aa86abe978797d... |
| SIM-EXP-CMP-a8fb7ff1-v1-s20260105-0c09b26e | Sim test: Newer light buyers | 20260105 | sim-policy-1.0 | 721 | 0 | ed661d9b3ac7340a... |
| SIM-EXP-CMP-6e8277c7-v1-s20260105-0c09b26e | Sim test: Quiet-app regulars | 20260105 | sim-policy-1.0 | 1106 | 0 | 1b065278e4e11add... |

## Running every experiment again

| run | events rebuilt | new events saved | fingerprint matches saved run |
|---|---|---|---|
| SIM-EXP-CMP-2f6dbbe7-v1-s20260105-0c09b26e | 696 | 0 | yes |
| SIM-EXP-CMP-6e8277c7-v1-s20260105-0c09b26e | 1106 | 0 | yes |
| SIM-EXP-CMP-a2f4ca7e-v1-s20260105-0c09b26e | 1217 | 0 | yes |
| SIM-EXP-CMP-a8fb7ff1-v1-s20260105-0c09b26e | 721 | 0 | yes |

## Stored events by type (all experiments and arms together)

| event_type | events |
|---|---|
| CLICKED | 141 |
| DELIVERED | 1350 |
| DELIVERY_FAILED | 57 |
| OPENED | 531 |
| PURCHASED | 225 |
| REFUNDED | 25 |
| SENT | 1407 |
| UNSUBSCRIBED | 4 |
