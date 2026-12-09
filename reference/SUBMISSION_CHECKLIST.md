# Final student hand-in

Submit one `TEAM_NAME_MarketLane_Campaign_Submission.zip` containing:

```
TEAM_NAME_MarketLane_Campaign_Submission/
  approach_and_results.pdf
  product.md
  architecture.md
  codebase/
    README.md
    application source and versioned prompts
    dependency lock files
    migrations/runtime schema
    simulator implementation and tests
    .env.example
  evidence/
    experiment_plan.md
    scenario_results.csv
    cluster_profiles.csv
    experiment_results.csv
    tool_cost_ledger.csv
    model_usage.csv
    trace.jsonl
    live_integration_receipts/  (redacted)
    demo.md
```

## PDF: approach_and_results.pdf
Suggested 8–12 pages, no padding. Explain the client/user problem with data evidence;
constraints, assumptions and scope; systematic approach and alternatives; cluster
interpretation; predeclared experiment; simulator model/limitations; a worked
experiment and rollout decision; all case outcomes; security/reliability proof;
actual integrations and cost/latency; client readout and unresolved risks.
Distinguish modeled synthetic uplift from real results. Do not present every
association or opened message as a causal commercial success.

## product.md
Full product specification matching the final MVP: users/roles, problem, goals,
journeys, requirements and acceptance criteria, screens/states, customer profiles,
segmentation, consent/eligibility, experiment lifecycle, simulation/live modes,
winner/inconclusive rules, scaling, notifications, marketing Q&A, metrics and limits.

## architecture.md
Implemented architecture and diagrams: ingestion/grain, cutoff-safe features,
model/cluster versioning, randomization, simulator, outcomes/attribution, statistical
evaluation, approval and durable send flow, auth, secrets, idempotency, concurrency,
provider callbacks, analytics permissions, deployment, tracing, costs and alternatives.
Explain where the LLM may help and where deterministic policy/statistics apply.

## Runnable codebase
Clean-start README, pinned/locked dependencies, source imports/migrations, real
simulator code, model/prompt versions, tests, local/fixture/live configuration,
.env.example and dependency attribution. Keep source snapshot and runtime state
separate. No real credentials, live classmate endpoints or solution notebooks.

## Evidence
Expected/actual outcomes for all 24 scenarios (PASS/FAIL/NOT_IMPLEMENTED), source
queries, cluster explanations, frozen experiment registration, arm counts, analysis
windows, mode-separated results, uncertainty and decision reasons. Actual tool
inputs/outputs/times, retries, deduplication, permission blocks and cost receipts.
Retain failures visibly and state what was not implemented.

## Eight-minute demonstration
0:00–1:00: client problem, data issues and customer/cluster profiles.
1:00–2:00: eligible audience, message variants and registered A/B/control plan.
2:00–4:00: simulated responses, mature analysis and supported/inconclusive decision.
4:00–5:00: approved rollout and actual message to a peer, with recipient action.
5:00–6:00: one block/failure/replay and recovery with evidence.
6:00–7:00: marketing question interface with source/SQL evidence.
7:00–8:00: live tool choices, actual costs, benchmark and limitations.
Judges may change consent, copy, stock, seed, role or a metric input.

## Final checks
- [ ] All four principal deliverables and evidence included; templates completed.
- [ ] Cluster profiles explained from source data without supplied answer labels.
- [ ] Frozen within-cluster randomized assignment and no-message control demonstrated.
- [ ] Simulator includes organic control purchases, no-response, fatigue and refunds.
- [ ] No forced winner; uncertainty and profit guardrails affect rollout.
- [ ] Rollout excludes holdout, prior test exposure and currently ineligible recipients.
- [ ] Two useful live integrations, with provider/destination evidence, demonstrated.
- [ ] At least one actual local/hosted LLM interaction; fixture mode is clearly labelled.
- [ ] Consent/role/prompt-injection, replay/concurrency and mode-isolation tested.
- [ ] All 24 outcomes and limitations recorded honestly; costs measured.
- [ ] Clean-start setup verified; no secrets or private recipient data in the ZIP.
