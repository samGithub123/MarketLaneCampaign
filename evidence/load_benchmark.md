# Load benchmark: the 30-day classroom shape

Run on one computer (Windows 10, Intel64 Family 6 Model 165 Stepping 2, GenuineIntel), single process, local PostgreSQL. Nothing was saved, so database write time and storage for these events are not included.

| Measure | Result |
|---|---|
| Campaigns x customers | 10 x 5000 |
| Simulated customer outcomes | 50000 |
| Events produced | 87713 |
| Time to simulate them | 1.1 s (44102 outcomes per second) |
| Loading 5000 customer profiles | 0.08 s |
| Eligibility check for 5000 customers | 0.27 s |
| Current database size | 119 MB |

External cost of this load: none (no provider or model calls).
