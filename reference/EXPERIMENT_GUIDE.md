# Experiment design and scaling contract

## Before outcomes exist
Register the business objective, feature cutoff, cluster/model version, eligibility
snapshot, one primary metric, practical effect threshold, guardrails, test size,
arm proportions, message/offer versions, start/end/maturity times, analysis method,
confidence level, multiple-testing plan and assignment seed.
Choose retained purchase/customer OR retained contribution/customer as primary;
report the other and use contribution as a business guardrail. Opens/clicks/replies
are secondary diagnostics. Separate message-copy tests from offer/channel bundle
tests: if several things change, do not attribute the result solely to wording.

## Population and allocation
Build clusters from pre-treatment evidence and interpret their business profiles.
Do not target a cluster just because it is easy to name. Deduplicate identity first.
Filter permission and service exclusions, then randomize within each cluster.
Example: 20% A, 20% B, 20% no-message control, 40% untouched rollout pool.
Explain your own proportions and rounding. Each customer belongs to exactly one
arm/pool in an experiment. Keep assignments stable and versioned across restarts.
No post-outcome cluster reassignment or moving unresponsive users between arms.
Consider cross-campaign overlaps and physical-recipient duplicates.

## Sample size and uncertainty
A cluster split into several arms may be too small to detect a realistic effect.
Estimate sample requirements from baseline, minimum meaningful lift and desired
uncertainty/power; a 5,200-customer population does not guarantee enough data for
every cluster. State when the sample is inadequate. Simplify the test or keep it
inconclusive rather than fabricating additional observed users.
For binary outcomes consider suitable confidence intervals and a two-proportion or
exact test. For contribution/customer consider bootstrap/permutation or another
justified method, including zeros and negative values. Plan correction for testing
multiple variants/clusters (e.g. a documented familywise or FDR procedure).
A one-sample binomial test is not automatically an A-versus-B experiment test.

## Measurement
Use intention-to-treat: all randomized eligible assignments in the denominator,
including bounces and no-response customers. Preserve immutable assignments if
permission changes; suppress further contact and disclose any outcome-observation
limitations instead of silently dropping inconvenient rows. Deduplicate logical
outcomes. Count unique purchasers separately from purchase events/orders.
Control has no message, but organic purchases and margin are observed by simulation.
Uplift is treatment minus control, not just A minus B. Association in old campaigns
is not randomized causal uplift. Use consistent purchase/refund windows.

## Analysis timing
Base lab starts 5 January 2026 10:00; purchase window ends exclusively 12 January
10:00; maturity ends exclusively 19 January 10:00. Freeze per-assignment windows
in runtime if starts differ. Late refunds inside maturity change retained outcomes.
Do not repeatedly peek and stop when significance appears. Use fixed-horizon
analysis or a predeclared valid sequential method, explained in the report.
Check sample-ratio mismatch and data-quality anomalies before trusting inference.

## Cluster-specific decision
For each cluster, report sample sizes, outcome maturity, point estimates,
uncertainty, effect versus control, cost/margin, opt-outs and decision reason.
Allowed outcomes: SCALE, CONTINUE TESTING, INCONCLUSIVE, PAUSE/HARM, BLOCKED.
A numerical leader is not automatically a winner. A click winner can lose money.

## Rollout
An authorized person approves a supported decision. Send only the approved immutable
variant to remaining eligible, unexposed rollout customers in that cluster. Keep the
no-message holdout protected during its window, and do not resend to prior test
recipients. Recheck consent, support, quiet hours, offer/stock/subsidy budget and
frequency allowance immediately before an idempotent send. Measure rollout
separately from the randomized test. Provide a safe fixture path to demonstrate
rollout even if the real simulated experiment remains inconclusive; label the fixture.

## Test-only aggregate examples
`data/preview/experiment_metric_checks.csv` supplies small, invented accounting and
inference edge cases. They are not MarketLane experiment results or ready-made
cluster winners. Your final evaluation must run your own system on actual assignments.
