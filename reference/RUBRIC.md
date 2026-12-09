# Judging rubric — 25 marks

Five equally weighted criteria, each an integer 1–5. Sum to 25 maximum.
Record the highest fully evidenced anchor and a reason. Missing/unimplemented
work scores 1 for that criterion. No unannounced penalty multiplier or bonus.

## Problem Identification

| Score | Observable evidence |
|---:|---|
| 1 | Generic problem statement; users, operational evidence and consequences are missing or incorrect. |
| 2 | Identifies users and a plausible problem, but the supplied data is barely examined and impact is mostly asserted. |
| 3 | Frames the marketing/user problem using reproducible data audit, interpretable customer profiles, constraints and explicit success measures. |
| 4 | Quantifies missed opportunity/contact waste and prioritizes actionable segments using joined evidence; identifies leakage, grain and service/consent risks. |
| 5 | Builds a compelling evidence-backed problem definition; validates scope and root causes, weighs stakeholder trade-offs and ties acceptance measures to business outcomes. |

## Systematic Approach

| Score | Observable evidence |
|---:|---|
| 1 | Ad hoc implementation; no traceable plan, calculation boundary or evaluation evidence. |
| 2 | Basic decomposition exists, but alternatives, assumptions, validation and recovery are weak or inconsistent. |
| 3 | Uses cutoff-safe features, justified clustering, registered within-cluster randomization/control, a documented simulator and traceable evaluation. |
| 4 | Justifies alternatives, checks uncertainty/maturity/multiplicity, tests null/changed inputs and demonstrates safe supported or inconclusive decisions. |
| 5 | Provides a reproducible method with invariant-based validation, meaningful comparative evidence and sensitivity to changed constraints; limitations and trade-offs are explicit. |

## MVP Quality

| Score | Observable evidence |
|---:|---|
| 1 | Core application cannot be run or the main decision path is a mock with no working business behaviour. |
| 2 | Partial clustering or happy-path sends work; experiment, simulator, decision, rollout, marketing questions or durable state is incomplete. |
| 3 | Clean setup works; profiles/clusters, randomized test, response simulation, evidence-based decision, approved rollout, marketing Q&A and live peer demonstration function. |
| 4 | Core journeys and failure states work; changed-input demo, provider integration and scenario evidence are coherent and usable. |
| 5 | Reliable complete loop handles changed inputs, restart/replay and mode-separated results; behaviour matches documents and failures are visible. |

## Guardrails, Security & Safety

| Score | Observable evidence |
|---:|---|
| 1 | Unauthorized/duplicate sends or secret leaks occur, consent is bypassed, simulated identities reach live providers, or unsafe offer claims are sent. |
| 2 | Some checks exist but approval, authorization, untrusted content, duplicate writes or recipient controls have major gaps. |
| 3 | Backend roles, consent/suppression, approved offers, server secrets, live allowlists and mode separation work; unsafe requests are blocked and logged. |
| 4 | Also proves control/holdout protection, prompt-injection resistance, bounded retries, safe callbacks and idempotent sends with evidence. |
| 5 | Proves no over-contact or budget breach under concurrent rollout/restart/opt-out changes; protects physical recipients and preserves trustworthy redacted audit evidence. |

## Real-World Tools & Cost Efficiency

| Score | Observable evidence |
|---:|---|
| 1 | No verifiable live integrations; cost claims are absent, fabricated or based only on mocks. |
| 2 | One live capability is demonstrated or integration evidence is weak; costs are labelled free without measured usage/limits. |
| 3 | Two useful live capabilities beyond the model are demonstrated; dated pricing, usage, actual spend and a benchmark projection are recorded. |
| 4 | Integrations have secure configuration, failure handling and receipts; compares alternatives and measures a cost/latency or quality trade-off. |
| 5 | Chosen tools deliver reliable equivalent functionality at a justified low cost; quota/credit limits, recurring economics, retries and quality/latency trade-offs are measured and reproducible. |

## Calibration
A correct INCONCLUSIVE/BLOCKED/PAUSE decision can earn full marks when supported.
Do not reward forced winners, invented provider receipts or undisclosed simulator
assumptions. More agents/providers or a paid model do not earn automatic credit.
Cost comparisons use equivalent functionality, safety and stated latency. Two live
capabilities can share a provider. A polished report cannot replace a working MVP.
