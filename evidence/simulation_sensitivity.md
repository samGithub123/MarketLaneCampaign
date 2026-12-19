# Sensitivity check

All four experiments, A, B and control added together (no arm is compared here). Each row changes one thing. A changed seed reshuffles who buys; a changed assumption moves only the customers it affects, because the random draws stay the same.

| setting | opened | clicked | purchased | refunded | buyers different from standard |
|---|---|---|---|---|---|
| standard | 531 | 141 | 225 | 25 | 0 |
| seed changed | 547 | 163 | 197 | 18 | 372 |
| uplift halved | 531 | 141 | 220 | 25 | 5 |
| uplift doubled | 531 | 141 | 230 | 26 | 5 |
| strong fatigue | 531 | 141 | 225 | 25 | 0 |

Strong fatigue changes nothing here because no customer in these experiments had a message in the 7 days before the send; its effect is shown in the what-if table in simulation_behaviour.md.

The message effects are assumptions, so Phase 6 must report whether its decision survives these settings.
