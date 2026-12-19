# Decision report

All outcomes are **SIMULATED**. They show how the decision process behaves; they say nothing about real customers. Thresholds and method were frozen in each plan before any outcome existed and were not changed afterwards.

## Verdicts

| group | verdict | numerical leader | supported winner | mature |
|---|---|---|---|---|
| Lapsed buyers | INCONCLUSIVE | B | none | True |
| Quiet-app regulars | INCONCLUSIVE | B | none | True |
| Engaged regulars | INCONCLUSIVE | B | none | True |
| Newer light buyers | INCONCLUSIVE | A | none | True |

A numerical leader is only ahead on the numbers; it is not a winner.

## Lapsed buyers (`EXP-CMP-2f6dbbe7`)

**INCONCLUSIVE**: No variant is supported over sending nothing.

As of 2026-01-19 10:00:00 (business time), mature. Blockers: none.

### Against control

| arm | customers | control_customers | difference_inr | interval_low_inr | interval_high_inr | p_value | p_holm | retained_rate | control_retained_rate | clicked | unsubscribed | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 136 | 135 | -26.38 | -77.47 | 22.17 | 0.3223 | 1.0 | 0.0368 | 0.0519 | 16 | 0 | INCONCLUSIVE |
| B | 136 | 135 | -25.1 | -81.89 | 32.49 | 0.4117 | 1.0 | 0.0368 | 0.0519 | 12 | 0 | INCONCLUSIVE |

### Economics per arm (INR, everyone assigned)

| arm | customers | delivery_failed | purchased | retained_purchasers | gross_inr | discount_inr | refund_inr | cogs_inr | cogs_recovered_inr | fulfilment_inr | return_handling_inr | contact_cost_inr | contribution_per_customer_inr |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 136 | 5 | 6 | 5 | 11372.98 | 246.86 | 1476.13 | 6335.9 | 776.67 | 270.0 | 35.0 | 10.88 | 27.76 |
| B | 136 | 6 | 11 | 5 | 28429.56 | 0.0 | 15057.78 | 15838.11 | 7130.38 | 495.0 | 210.0 | 10.88 | 29.03 |
| CONTROL | 135 | 0 | 7 | 7 | 17211.09 | 0.0 | 0.0 | 9588.3 | 0.0 | 315.0 | 0.0 | 0.0 | 54.13 |

## Quiet-app regulars (`EXP-CMP-6e8277c7`)

**INCONCLUSIVE**: No variant is supported over sending nothing.

As of 2026-01-19 10:00:00 (business time), mature. Blockers: none.

### Against control

| arm | customers | control_customers | difference_inr | interval_low_inr | interval_high_inr | p_value | p_holm | retained_rate | control_retained_rate | clicked | unsubscribed | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 204 | 204 | 12.21 | -67.98 | 88.57 | 0.7598 | 1.0 | 0.1422 | 0.098 | 24 | 1 | INCONCLUSIVE |
| B | 204 | 204 | 47.09 | -34.83 | 128.26 | 0.2657 | 1.0 | 0.1422 | 0.098 | 14 | 1 | INCONCLUSIVE |

### Economics per arm (INR, everyone assigned)

| arm | customers | delivery_failed | purchased | retained_purchasers | gross_inr | discount_inr | refund_inr | cogs_inr | cogs_recovered_inr | fulfilment_inr | return_handling_inr | contact_cost_inr | contribution_per_customer_inr |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 204 | 5 | 32 | 29 | 83285.97 | 2462.46 | 12493.78 | 46398.61 | 6010.95 | 1440.0 | 105.0 | 16.32 | 129.32 |
| B | 204 | 8 | 30 | 29 | 82429.01 | 0.0 | 3059.47 | 45921.21 | 1448.77 | 1350.0 | 35.0 | 16.32 | 164.19 |
| CONTROL | 204 | 0 | 22 | 20 | 63212.63 | 0.0 | 5788.18 | 35215.76 | 2740.91 | 990.0 | 70.0 | 0.0 | 117.11 |

## Engaged regulars (`EXP-CMP-a2f4ca7e`)

**INCONCLUSIVE**: No variant is supported over sending nothing.

As of 2026-01-19 10:00:00 (business time), mature. Blockers: none.

### Against control

| arm | customers | control_customers | difference_inr | interval_low_inr | interval_high_inr | p_value | p_holm | retained_rate | control_retained_rate | clicked | unsubscribed | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 223 | 222 | -3.78 | -75.07 | 67.69 | 0.9189 | 1.0 | 0.1256 | 0.1261 | 37 | 1 | INCONCLUSIVE |
| B | 223 | 222 | -3.0 | -73.45 | 71.27 | 0.9333 | 1.0 | 0.1211 | 0.1261 | 14 | 0 | INCONCLUSIVE |

### Economics per arm (INR, everyone assigned)

| arm | customers | delivery_failed | purchased | retained_purchasers | gross_inr | discount_inr | refund_inr | cogs_inr | cogs_recovered_inr | fulfilment_inr | return_handling_inr | contact_cost_inr | contribution_per_customer_inr |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 223 | 6 | 32 | 28 | 79599.62 | 1829.27 | 7494.28 | 44344.92 | 3585.44 | 1440.0 | 140.0 | 17.84 | 125.2 |
| B | 223 | 14 | 31 | 27 | 78395.56 | 0.0 | 9640.71 | 43674.17 | 4565.21 | 1395.0 | 140.0 | 17.84 | 125.98 |
| CONTROL | 222 | 0 | 29 | 28 | 70211.29 | 0.0 | 2133.95 | 39114.73 | 1010.5 | 1305.0 | 35.0 | 0.0 | 128.98 |

## Newer light buyers (`EXP-CMP-a8fb7ff1`)

**INCONCLUSIVE**: No variant is supported over sending nothing.

As of 2026-01-19 10:00:00 (business time), mature. Blockers: none.

### Against control

| arm | customers | control_customers | difference_inr | interval_low_inr | interval_high_inr | p_value | p_holm | retained_rate | control_retained_rate | clicked | unsubscribed | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 141 | 140 | 47.68 | -11.32 | 113.34 | 0.1472 | 1.0 | 0.0638 | 0.0429 | 10 | 0 | INCONCLUSIVE |
| B | 140 | 140 | 14.19 | -29.5 | 63.92 | 0.5704 | 1.0 | 0.05 | 0.0429 | 14 | 1 | INCONCLUSIVE |

### Economics per arm (INR, everyone assigned)

| arm | customers | delivery_failed | purchased | retained_purchasers | gross_inr | discount_inr | refund_inr | cogs_inr | cogs_recovered_inr | fulfilment_inr | return_handling_inr | contact_cost_inr | contribution_per_customer_inr |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 141 | 9 | 9 | 9 | 26222.53 | 706.8 | 0.0 | 14608.57 | 0.0 | 405.0 | 0.0 | 11.28 | 74.4 |
| B | 140 | 4 | 9 | 7 | 16757.7 | 0.0 | 2294.87 | 9335.7 | 1086.7 | 405.0 | 70.0 | 11.2 | 40.91 |
| CONTROL | 140 | 0 | 7 | 6 | 10785.09 | 0.0 | 1301.78 | 6008.37 | 616.44 | 315.0 | 35.0 | 0.0 | 26.72 |

## SC11 organic purchases in control

65 of 701 control customers bought without any message. These purchases are kept, and every difference above is variant minus control, so they are not credited to a message.

## Rollout

No group reached SCALE, so there is no rollout and every pool customer stays untouched. That is the intended outcome when the evidence is not enough.

## How much could these tests detect?

| group | customers per arm | spread of contribution (INR) | smallest gain usually detectable (INR) | customers per arm needed for INR 25 |
|---|---|---|---|---|
| Lapsed buyers | 135 | 222 | 76 | 1240.0 |
| Quiet-app regulars | 204 | 414 | 115 | 4300.0 |
| Engaged regulars | 222 | 393 | 105 | 3880.0 |
| Newer light buyers | 140 | 258 | 86 | 1670.0 |

The tests are too small for the planned effect: the spread of contribution per customer is large. The planning rule from Phase 2 (100 per arm, based on purchase rate) is not enough for a money measure. A larger test or a higher practical effect would be needed, decided before a new experiment.

## Do the verdicts survive other assumptions?

| setting | Lapsed buyers | Quiet-app regulars | Engaged regulars | Newer light buyers |
|---|---|---|---|---|
| standard | INCONCLUSIVE (A -26, B -25) | INCONCLUSIVE (A +12, B +47) | INCONCLUSIVE (A -4, B -3) | INCONCLUSIVE (A +48, B +14) |
| seed changed | INCONCLUSIVE (A -7, B +53) | PAUSE/HARM (A -73, B -111) | INCONCLUSIVE (A -16, B +7) | INCONCLUSIVE (A +31, B +16) |
| uplift halved | INCONCLUSIVE (A -26, B -25) | INCONCLUSIVE (A +3, B +47) | INCONCLUSIVE (A -13, B -3) | INCONCLUSIVE (A +43, B +14) |
| uplift doubled | INCONCLUSIVE (A -26, B -11) | INCONCLUSIVE (A +20, B +52) | INCONCLUSIVE (A -5, B -3) | INCONCLUSIVE (A +48, B +16) |
| strong fatigue | INCONCLUSIVE (A -26, B -25) | INCONCLUSIVE (A +12, B +47) | INCONCLUSIVE (A -4, B -3) | INCONCLUSIVE (A +48, B +14) |

Not all of them. Changed: Quiet-app regulars under 'seed changed' (PAUSE/HARM instead of INCONCLUSIVE). A verdict that depends on the random seed is a sign of too little data, so it should not be acted on. No setting produced a SCALE.

## SC10 clicks win, margin loses (made-up data, not from an experiment)

300 customers per arm. Variant A gets ten times the clicks of B, and its buyers lose money.

| arm | clicked | difference_inr | interval_low_inr | interval_high_inr | verdict |
|---|---|---|---|---|---|
| A | 200 | -100.0 | -120.67 | -81.0 | PAUSE/HARM |
| B | 20 | 0.0 | -25.33 | 25.33 | INCONCLUSIVE |

Group verdict: **PAUSE/HARM**. A variant loses money and none is supported; pause and revise.

## Limitations

- Message effects are assumptions in the simulation policy.
- One look at one maturity date; no sequential testing.
- The pool is untouched; live delivery and live responses are Phase 7.
