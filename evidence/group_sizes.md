# Testable customers per group

k = 5, seed 42. Eligible = latest consent `OPTED_IN` for that channel, not suppressed by the experiment start, and no support ticket unresolved at the cutoff.

Arms: 20% variant A, 20% variant B, 20% control, 40% rollout pool. A group is testable with at least 100 customers per arm.

`detectable_points`: the smallest difference in purchase rate, in percentage points, that one A-versus-control comparison would usually find (assumed baseline 15%, 95% confidence, 80% power). Correcting for several comparisons makes it larger.

| group | channel | customers | eligible | per_arm | detectable_points | testable |
|---|---|---|---|---|---|---|
| 0 | EMAIL | 905 | 702 | 140 | 11.9 | yes |
| 0 | PUSH | 905 | 715 | 143 | 11.8 | yes |
| 1 | EMAIL | 1704 | 1113 | 222 | 9.5 | yes |
| 1 | PUSH | 1704 | 1131 | 226 | 9.4 | yes |
| 2 | EMAIL | 139 | 107 | 21 | 30.9 | NO |
| 2 | PUSH | 139 | 114 | 22 | 30.1 | NO |
| 3 | EMAIL | 949 | 678 | 135 | 12.2 | yes |
| 3 | PUSH | 949 | 682 | 136 | 12.1 | yes |
| 4 | EMAIL | 1503 | 1019 | 203 | 9.9 | yes |
| 4 | PUSH | 1503 | 1031 | 206 | 9.9 | yes |
