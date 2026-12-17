# Customer groups

Run `run_046760e57cad` (k-means, k = 5). Data before 1 January 2026 only.

**The hypotheses are ideas to test, not facts.** Groups overlap: many customers sit near a border (see confidence). Category and language are similar in every group, so they do not separate the groups.

## What sets the groups apart

| measure | All customers | Newer light buyers | Engaged regulars | Browsers yet to buy | Lapsed buyers | Quiet-app regulars |
|---|---|---|---|---|---|---|
| days_since_last_order | 64.1 | 79.8 | 28.5 | 101.2 | 162.4 | 32.4 |
| orders_24m | 9.0 | 2.8 | 12.5 | 0.1 | 7.5 | 10.5 |
| orders_90d | 1.8 | 1.1 | 2.8 | 0.1 | 0.1 | 2.3 |
| kept_value_inr | 21436.7 | 6008.1 | 30007.6 | 1.3 | 18274.2 | 24988.9 |
| categories_bought | 5.5 | 3.1 | 6.5 | 0.2 | 5.6 | 6.2 |
| sessions_90d | 4.6 | 4.3 | 7.0 | 3.6 | 3.9 | 2.8 |
| cart_adds_90d | 1.5 | 1.4 | 2.7 | 1.1 | 1.2 | 0.3 |
| tickets_total | 1.0 | 0.3 | 1.4 | 0.1 | 0.9 | 1.1 |

## Engaged regulars (group 1)

Order often and recently, add to cart in the app more than any other group, and hold the largest share of kept value.

- Customers: 1704; share of kept value: 45.9%
- Days since last order (middle customer): 23
- Days registered (average): 638
- Most common top category: Home Essentials (26%); language: English (71%)
- Eligible: email 1113, push 1131
- Average confidence: 0.31
- **Hypothesis:** A message about new items in the customer's top category, with no discount, raises retained contribution per customer compared with no message.
- **Caution:** They may buy anyway, so a discount could lose money. Highest average of open tickets: check service status first.

Typical customers:

| customer_id | orders_24m | days_since_last_order | kept_value_inr | cart_adds_90d | tickets_total |
|---|---|---|---|---|---|
| CU003827 | 11 | 14.0 | 20196.85 | 3 | 1 |
| CU001523 | 11 | 13.0 | 36676.53 | 2 | 1 |
| CU003212 | 14 | 24.0 | 26820.07 | 3 | 1 |

## Quiet-app regulars (group 4)

Order often and recently but rarely add to cart in the app.

- Customers: 1503; share of kept value: 33.7%
- Days since last order (middle customer): 27
- Days registered (average): 631
- Most common top category: Home Essentials (26%); language: English (72%)
- Eligible: email 1019, push 1031
- Average confidence: 0.27
- **Hypothesis:** A replenishment reminder for the customer's top category raises retained contribution per customer compared with no message.
- **Caution:** Low app use does not prove they prefer email: use only a channel they opted in to.

Typical customers:

| customer_id | orders_24m | days_since_last_order | kept_value_inr | cart_adds_90d | tickets_total |
|---|---|---|---|---|---|
| CU002803 | 9 | 21.0 | 26809.6 | 0 | 1 |
| CU001894 | 12 | 24.0 | 24025.78 | 0 | 1 |
| CU001212 | 8 | 31.0 | 19922.91 | 0 | 1 |

## Lapsed buyers (group 3)

Bought regularly in the past, but have typically been away for more than four months.

- Customers: 949; share of kept value: 15.6%
- Days since last order (middle customer): 134
- Days registered (average): 660
- Most common top category: Home Essentials (26%); language: English (73%)
- Eligible: email 678, push 682
- Average confidence: 0.29
- **Hypothesis:** A time-limited win-back offer raises the share who make a retained purchase, without lowering retained contribution per customer, compared with no message.
- **Caution:** Some may have left after a bad experience: exclude unresolved tickets.

Typical customers:

| customer_id | orders_24m | days_since_last_order | kept_value_inr | cart_adds_90d | tickets_total |
|---|---|---|---|---|---|
| CU002303 | 7 | 134.0 | 11011.22 | 1 | 1 |
| CU004743 | 8 | 144.0 | 17487.08 | 1 | 1 |
| CU002842 | 7 | 174.0 | 15491.9 | 1 | 1 |

## Newer light buyers (group 0)

Registered more recently than the regulars and have bought only a little.

- Customers: 905; share of kept value: 4.9%
- Days since last order (middle customer): 52
- Days registered (average): 403
- Most common top category: Home Essentials (24%); language: English (70%)
- Eligible: email 702, push 715
- Average confidence: 0.28
- **Hypothesis:** An offer with a minimum basket for the next order raises retained contribution per customer compared with no message.
- **Caution:** Discount cost can exceed the gain on small baskets.

Typical customers:

| customer_id | orders_24m | days_since_last_order | kept_value_inr | cart_adds_90d | tickets_total |
|---|---|---|---|---|---|
| CU004591 | 3 | 44.0 | 6489.82 | 1 | 0 |
| CU004078 | 3 | 76.0 | 6364.89 | 1 | 0 |
| CU001772 | 3 | 43.0 | 9238.0 | 1 | 0 |

## Browsers yet to buy (group 2)

Visit the app but have almost never completed an order.

- Customers: 139; share of kept value: 0.0%
- Days since last order (middle customer): 29
- Days registered (average): 261
- Most common top category: Beauty (24%); language: English (73%)
- Eligible: email 107, push 114
- Average confidence: 0.72
- **Hypothesis:** A first-order message raises the share who make a retained purchase. Not tested now: the group is too small.
- **Caution:** About 21 customers per arm, so no A/B test. Do not roll out on a guess.

Typical customers:

| customer_id | orders_24m | days_since_last_order | kept_value_inr | cart_adds_90d | tickets_total |
|---|---|---|---|---|---|
| CU001632 | 0 | nan | 0.0 | 1 | 0 |
| CU002406 | 0 | nan | 0.0 | 1 | 0 |
| CU002984 | 0 | nan | 0.0 | 1 | 0 |

## New, sparse and borderline customers

- **No orders:** still grouped, using app and ticket data; days since last order counts as 730.
- **Registered on or after the cutoff:** no group. Leave them out of tests until a later run.
- **Near a border (low confidence):** keep the assigned group, and do not describe it as certain.
