# Metrics and accounting contract
Declare one primary metric before outcomes: retained purchase/customer or retained
contribution/customer. Report the other as a business guardrail. Opens/clicks are
secondary engagement metrics, not evidence of incremental profit.
Primary denominator is all randomly assigned eligible customers (intention-to-treat),
including message delivery failures. Track unique customers, not raw event rows.
Control customers can purchase organically; they receive no message but still have
outcome observations in the simulator. Do not attribute every treated purchase to copy.
Purchase window: [assignment_time, assignment_time + 7 days). Refund maturity:
[assignment_time, assignment_time + 14 days). Analyze only once matured, or label
interim results explicitly. Runtime simulated orders use separate purchase and refund
events; never overwrite the observation to make a winning message look better.

Per-order contribution = list_value - discount - refund - COGS + recovered_COGS
- fulfilment - return_handling. Per-customer contribution subtracts actual contact
cost across assigned attempts, including bounces. No purchase contributes zero
before contact cost. Add shipping subsidies if the team's extension uses them.
Seed offers all have zero shipping subsidy. Discount is min(list_value * pct, cap)
only when the basket meets the minimum. Refund <= list_value - discount.
Uplift = mean(metric_treatment) - mean(metric_control), not just A minus B.
Estimate uncertainty with a justified method appropriate to the metric. State the
predeclared confidence level, correction across variants/clusters and minimum
meaningful effect. A p-value alone is not enough; a winning click rate may lose money.
Seed marketing history is synthetic observational history, not randomized proof.
