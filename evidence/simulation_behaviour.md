# Simulator behaviour

Experiment `EXP-CMP-a2f4ca7e` (Engaged regulars), seed 20260105, policy `sim-policy-1.0`. All outcomes are simulated.

## SC11 control customers buy without any message

29 of 222 control customers bought inside the window. None of them was sent anything (0 send events in control).

Example, customer CU000095:

| time | event | amount (INR) |
|---|---|---|
| 2026-01-12 04:46:14 | PURCHASED | 2844.58 |

## SC12 delayed refund changes retained value

Customer CU001575:

| time | event | amount (INR) |
|---|---|---|
| 2026-01-05 10:00:00 | SENT |  |
| 2026-01-05 10:01:00 | DELIVERED |  |
| 2026-01-07 09:21:50 | PURCHASED | 1681.33 |
| 2026-01-10 03:04:05 | REFUNDED | 1681.33 |

| looked at | retained purchase | contribution (INR) |
|---|---|---|
| 2026-01-07 09:21:50 (just after the order) | True | 699.58 |
| 2026-01-19 10:00:00 (maturity) | False | -220.58 |

The refund arrives 2 days after the order, so judging at the order would overstate the result.

## SC15 bounce, no response and unsubscribe are different states

A bounced message (CU000238); it is never opened or clicked:

| time | event | amount (INR) |
|---|---|---|
| 2026-01-05 10:00:00 | SENT |  |
| 2026-01-05 10:01:00 | DELIVERY_FAILED |  |

Delivered but no response (CU000032); delivery is not read as an open:

| time | event | amount (INR) |
|---|---|---|
| 2026-01-05 10:00:00 | SENT |  |
| 2026-01-05 10:01:00 | DELIVERED |  |

Unsubscribes are their own event. Stopping later sends after a live opt-out is Phase 7.

## SC07 overlapping campaigns: fatigue and the frequency cap

All 1113 customers of the experiment and the same discount message, with only the number of recent contacts changed (a what-if, not saved):

| recent contacts | sent | opened | clicked | unsubscribed | purchased |
|---|---|---|---|---|---|
| 0 | 1113 | 444 | 150 | 3 | 179 |
| 1 | 1113 | 340 | 74 | 2 | 175 |
| 2 | 1113 | 252 | 37 | 0 | 175 |

The cap is separate from fatigue: 5 A/B customers were given 2 reserved contacts in the past week (rolled back afterwards) and the runner held back 5 of them at send time (the limit is 2 per 7 days).

## SC09 identical messages: differences are chance only

Both halves get exactly the same message. The arm label is never part of a random draw, so for any one customer the same message gives the same events. Between two different sets of customers the counts differ only by chance, and Phase 4's gate refuses a winner for identical messages.

| group | customers | opened | purchased | purchase rate |
|---|---|---|---|---|
| first half, labelled A | 557 | 180 | 88 | 0.158 |
| second half, labelled B | 556 | 197 | 88 | 0.1583 |

## Different customers respond differently to offer bundles

How well each message fits (1.0 is neutral), from the policy's content and context rules:

| customer | discount message | information message |
|---|---|---|
| value shopper | 2.33 | 1.55 |
| premium shopper | 1.47 | 1.79 |
