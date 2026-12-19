# Validity checks: split ratio, maturity and peeking

| group | split check | split p-value | gate on day 3 | gate at maturity | interim looks logged |
|---|---|---|---|---|---|
| Lapsed buyers | OK | 0.999902 | NOT_MATURE | clear | 0 |
| Quiet-app regulars | OK | 0.999985 | NOT_MATURE | clear | 0 |
| Engaged regulars | OK | 0.999953 | NOT_MATURE | clear | 0 |
| Newer light buyers | OK | 0.999907 | NOT_MATURE | clear | 0 |

Before maturity the verdict is CONTINUE TESTING whatever the numbers say. Refunds arrive after the order (see simulation_behaviour.md), which is why the look waits.
