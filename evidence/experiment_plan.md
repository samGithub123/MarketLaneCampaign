# Experiment registration (frozen before outcomes)

Four experiments, one per testable customer group, all with the same design. The full frozen record is in [frozen_experiment_plan.md](frozen_experiment_plan.md); database rows cannot be edited after the freeze.

- **IDs, version, approver:** `EXP-CMP-a8fb7ff1`, `EXP-CMP-a2f4ca7e`, `EXP-CMP-2f6dbbe7`, `EXP-CMP-6e8277c7`, all version 1. Campaigns were approved through the approver role; plans were frozen by a manager.
- **Business clock and versions:** feature cutoff 2026-01-01, start 2026-01-05 10:00 IST, features `customer_features_v1`, clustering `kmeans_v1`, run `run_046760e57cad`.
- **Objective:** find out whether either message adds retained contribution per customer compared with sending nothing.
- **Cluster definitions and evidence:** [cluster_profiles.md](cluster_profiles.md). Group separation is low.
- **Exclusions:** no email consent, suppression, open support ticket, or 2 contacts in the last 7 days ([eligibility_report.md](eligibility_report.md)).
- **Primary metric and minimum effect:** retained contribution per customer; INR 25.
- **Guardrail:** a message may not lose more than INR 5 per customer against control.
- **Messages (email, English):** A = offer `OF05-D10`, "Get 10% off Home Essentials." B = offer `OF05-I`, "New Home Essentials picks have arrived."
- **What differs:** offer and wording. **Held fixed:** channel, language, send time, category. A difference cannot be attributed to the wording alone.
- **Assignment:** within each group, seed 20260105; A 20%, B 20%, control 20%, untouched rollout pool 40%.

| Group | Experiment | Eligible | Excluded | A | B | Control | Pool |
|---|---|---|---|---|---|---|---|
| Newer light buyers | EXP-CMP-a8fb7ff1 | 702 | 203 | 141 | 140 | 140 | 281 |
| Engaged regulars | EXP-CMP-a2f4ca7e | 1113 | 591 | 223 | 223 | 222 | 445 |
| Lapsed buyers | EXP-CMP-2f6dbbe7 | 678 | 271 | 136 | 136 | 135 | 271 |
| Quiet-app regulars | EXP-CMP-6e8277c7 | 1019 | 484 | 204 | 204 | 204 | 407 |

- **Sample size and power:** at least 100 per arm (15% baseline assumed). The tests can detect about INR 76 to 115, not INR 25, so an inconclusive result is likely. Browsers yet to buy are too few to test.
- **Windows:** purchases 7 days; maturity 14 days.
- **Statistics:** difference from control with a 95% interval; Holm correction for multiple comparisons.
- **Analysis:** one fixed look at 2026-01-19 10:00. Earlier looks are labelled interim and cannot name a winner.
- **Decisions:** SCALE only if mature, past the practical effect and within the guardrail; otherwise CONTINUE TESTING, INCONCLUSIVE, PAUSE/HARM or BLOCKED.
- **Simulator:** `sim-policy-1.0`, seed 20260105; parameters in [simulation_policy.md](simulation_policy.md), sensitivity in [simulation_sensitivity.md](simulation_sensitivity.md).
- **Live testers:** consenting recipients mapped to a group, deduplicated by mailbox, at most 2 messages per 7 days. They are not part of the simulated arms.
- **Cost limits and audit:** INR 500 ceiling, daily model-call limit; [cost_report.md](cost_report.md), [trace.jsonl](trace.jsonl).
- **Amendments:** none.
