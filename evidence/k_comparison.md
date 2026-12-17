# Choosing the number of customer groups

Method: k-means on the 8 scaled columns from step 1. Main seed 42; reruns use seeds 11, 22, 33, 44, 55.

Silhouette: higher is better. Davies-Bouldin: lower is better. Stability: 1.0 means the same groups again (worst of 5 runs).

## Scores

| k | silhouette | davies_bouldin | seed_stability | sample_stability | smallest_group | largest_group |
|---|---|---|---|---|---|---|
| 3 | 0.224 | 1.335 | 0.966 | 0.932 | 147 | 2730 |
| 4 | 0.192 | 1.417 | 0.981 | 0.907 | 142 | 1817 |
| 5 | 0.192 | 1.452 | 0.97 | 0.954 | 139 | 1704 |
| 6 | 0.189 | 1.402 | 0.974 | 0.934 | 138 | 1234 |
| 7 | 0.183 | 1.364 | 0.887 | 0.677 | 138 | 1052 |

## Group averages for each k

Blank days_since_last_order (never ordered) is left out of that average.

### k = 3

| group | customers | days_since_last_order | orders_24m | orders_90d | kept_value_inr | categories_bought | sessions_90d | cart_adds_90d | tickets_total |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 2730 | 28.8 | 12.3 | 2.7 | 29598.0 | 6.5 | 5.6 | 1.9 | 1.4 |
| 1 | 147 | 149.2 | 0.2 | 0.1 | 13.9 | 0.3 | 3.6 | 1.1 | 0.1 |
| 2 | 2323 | 104.6 | 5.6 | 0.8 | 13201.1 | 4.6 | 3.6 | 1.0 | 0.6 |

### k = 4

| group | customers | days_since_last_order | orders_24m | orders_90d | kept_value_inr | categories_bought | sessions_90d | cart_adds_90d | tickets_total |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 1538 | 125.6 | 4.3 | 0.6 | 9982.9 | 4.0 | 4.2 | 1.4 | 0.4 |
| 1 | 1703 | 44.7 | 10.4 | 2.0 | 24880.5 | 6.2 | 2.7 | 0.3 | 1.2 |
| 2 | 142 | 128.0 | 0.1 | 0.1 | 4.9 | 0.2 | 3.5 | 1.1 | 0.1 |
| 3 | 1817 | 29.5 | 12.3 | 2.8 | 29579.0 | 6.5 | 6.9 | 2.7 | 1.4 |

### k = 5

| group | customers | days_since_last_order | orders_24m | orders_90d | kept_value_inr | categories_bought | sessions_90d | cart_adds_90d | tickets_total |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 905 | 79.8 | 2.8 | 1.1 | 6008.1 | 3.1 | 4.3 | 1.4 | 0.3 |
| 1 | 1704 | 28.5 | 12.5 | 2.8 | 30007.6 | 6.5 | 7.0 | 2.7 | 1.4 |
| 2 | 139 | 101.2 | 0.1 | 0.1 | 1.3 | 0.2 | 3.6 | 1.1 | 0.1 |
| 3 | 949 | 162.4 | 7.5 | 0.1 | 18274.2 | 5.6 | 3.9 | 1.2 | 0.9 |
| 4 | 1503 | 32.4 | 10.5 | 2.3 | 24988.9 | 6.2 | 2.8 | 0.3 | 1.1 |

### k = 6

| group | customers | days_since_last_order | orders_24m | orders_90d | kept_value_inr | categories_bought | sessions_90d | cart_adds_90d | tickets_total |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 1230 | 35.4 | 9.8 | 2.1 | 23311.6 | 6.1 | 2.4 | 0.2 | 1.0 |
| 1 | 1097 | 28.7 | 7.5 | 2.3 | 17845.6 | 5.4 | 6.0 | 2.3 | 0.3 |
| 2 | 1234 | 28.4 | 14.8 | 3.0 | 35641.5 | 6.9 | 6.6 | 2.4 | 2.1 |
| 3 | 623 | 115.4 | 2.2 | 0.7 | 4488.2 | 2.6 | 3.7 | 1.1 | 0.3 |
| 4 | 878 | 162.0 | 7.7 | 0.1 | 18728.2 | 5.7 | 4.1 | 1.3 | 1.0 |
| 5 | 138 | 75.9 | 0.1 | 0.1 | 0.0 | 0.2 | 3.6 | 1.1 | 0.1 |

### k = 7

| group | customers | days_since_last_order | orders_24m | orders_90d | kept_value_inr | categories_bought | sessions_90d | cart_adds_90d | tickets_total |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 909 | 26.0 | 14.5 | 3.2 | 34757.6 | 6.8 | 7.7 | 3.2 | 1.9 |
| 1 | 552 | 112.2 | 2.1 | 0.8 | 3821.0 | 2.4 | 4.3 | 1.4 | 0.3 |
| 2 | 138 | 75.9 | 0.1 | 0.1 | 0.0 | 0.2 | 3.6 | 1.1 | 0.1 |
| 3 | 1052 | 27.1 | 7.8 | 2.4 | 18854.9 | 5.6 | 5.5 | 1.9 | 0.2 |
| 4 | 791 | 154.2 | 7.7 | 0.2 | 18772.3 | 5.6 | 4.8 | 1.7 | 1.0 |
| 5 | 1026 | 32.7 | 12.6 | 2.4 | 30330.8 | 6.6 | 3.5 | 0.5 | 1.9 |
| 6 | 732 | 74.5 | 6.8 | 1.2 | 16343.4 | 5.3 | 1.4 | 0.1 | 0.5 |

## Decision: k = 5

- **Algorithm:** k-means. The inputs are 8 numeric columns on one scale, and a group's averages are easy to explain. Other algorithms were not compared.
- **Why not 3:** it separates best, but mostly splits customers into active, quiet and non-buyers.
- **Why not 4:** good customers who stopped buying are mixed with light buyers.
- **Why 5:** stable on rerun and when 20% of customers are left out, and each group suggests a different campaign.
- **Why not 7:** unstable.
- **Limit:** separation is low for every k, so these are segments of a continuous spread, not distinct clusters.

## Columns used and left out

- **Used:** days since last order, orders in 24 months and 90 days, kept value, categories bought, sessions and cart adds in 90 days, support tickets.
- **Left out of grouping, used to describe:** category, preferences, language, budget band, registration age.
- **Left out:** ordered value (repeats kept value); past clicks (about 5% ever clicked); average rating (often blank); open tickets (used for eligibility).
- **Blanks:** only days since last order, set to 730 for customers who never ordered.
