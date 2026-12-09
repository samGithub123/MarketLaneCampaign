# Project 2 — MarketLane Campaign Lab (E-commerce Campaigns & Experiments)

## Overview
**MarketLane Campaign Lab** is an FDE challenge project for a fictional **Indian multichannel online store**. The goal is to build a trustworthy campaign workflow that helps the marketing team decide **whom to contact, what to say, which experiment to trust, and when to scale**.

The product must combine:
- customer profiling and **interpretable clustering**,
- campaign variant creation per selected group,
- **within-cluster randomized A/B testing** (with control),
- a **response simulator** with explicit assumptions,
- evidence-based evaluation/rollout decisions,
- **live delivery** to opted-in classmates (classroom-safe),
- and an internal marketing Q&A interface grounded in application records.

> Core question: **Which message should be sent to which eligible customer group, is the result trustworthy, and is it safe/economical to scale?**

## Source of Truth
- Official brief: [`source_brief/MarketLane_Campaign_Project_Brief.pdf`](source_brief/MarketLane_Campaign_Project_Brief.pdf) (FDE Challenge 01, v1.0, 5 December 2026); editable text in `source_brief/PROJECT_BRIEF.md`.
- Student pack (read-only copy): [`../reference/`](../reference/) — data dictionary and provenance (`data/`), guides (`DATA_GUIDE.md`, `SIMULATOR_SPEC.md`, `EXPERIMENT_GUIDE.md`, `LIVE_DEMO_GUIDE.md`, `TOOL_AND_COST_GUIDE.md`), `EDGE_CASES.md` + `scenarios/`, `RUBRIC.md`, `SUBMISSION_CHECKLIST.md`, `templates/`, `documents/` (approved fictional operating rules). The source data itself is loaded from SQL in [`../database/source/`](../database/source/); the pack's CSV/SQLite files, scripts and starter code were removed.
- The earlier session transcript and slides were removed; their content is already captured in this documentation.
- If there is any conflict, follow the **PDF brief**, then the student-pack guides/templates.
- Tech stack: [`Tech_Stack.md`](Tech_Stack.md). Phase task files: [`phases/`](phases/README.md).

## Business Problem
MarketLane has customer and shopping history, but no reliable decision workflow for campaigns. A generic broadcast ignores category interests, activity, value, service issues, and permission. A seemingly “winning” test can be misleading due to chance, organic purchases, biased allocation, immature returns, duplicate sends, or bad economics.

### Users / Decisions
| User | Decision |
|---|---|
| **Marketing analyst** | Which customers behave similarly, and what campaign hypothesis makes sense? |
| **Campaign manager** | Which audience, copy, offer, timing, and channel should be tested? |
| **Approver** | Does evidence justify rollout within contact and subsidy limits? |
| **Service team** | Which customers need issue resolution before a sales message? |
| **Internal marketing user** | What was sent, who responded, what changed, and where is the evidence? |
| **Test customer / classmate** | What did I receive, and how can I interact or opt out? |

### Good Outcome
The team can justify a contact decision from data, run a valid experiment, see uncertainty and business consequences, approve a supported rollout, and inspect what the system actually did. **Correctly pausing or declaring insufficient evidence is also a good outcome.**

## Data Pack (from brief)
| Item | Value |
|---|---:|
| Customers | 5,200 |
| SKUs | 480 |
| Source orders | 48,680 |
| Order lines | 104,246 |
| History window | 24 months |
| Linked tables | 24 |
| Source + campaign records | 426,210 |
| Edge-case scenarios | 24 |
| Format | SQLite, CSV, scripts, student templates |

### Reused raw tables (actual names in the pack DB)
`customers`, `products`, `warehouses`, `orders`, `order_items`, `app_sessions`, `deliveries`, `support_tickets`, `customer_feedback`, `service_outreach`.  
Saved model outputs and segment answers are **excluded**.

### New campaign-specific synthetic inputs
`customer_preferences`, `channel_consents`, `suppression_list`, `offer_catalog`, `product_inventory`, `product_economics`, `marketing_campaigns`, `message_variants`, `campaign_deliveries` (3,600 historical attempts), `response_events`, `marketing_orders`, `campaign_policies`, `documents`, `metadata`. These are synthetic additions (not real permissions/economics inferred from a person). Historical campaign data is **observational, not randomized**: use it only to calibrate simulator baselines, never as uplift evidence.

### Verified data facts (queried from the pack DB)
| Fact | Value |
|---|---|
| Channels | `EMAIL`, `PUSH` only |
| Consent EMAIL (opted in / out / unknown) | 4,227 / 724 / 249 |
| Consent PUSH (opted in / out / unknown) | 4,297 / 669 / 234 |
| Suppression | 46 customers, all `COMPLAINT`, channel `ALL` |
| Unresolved support tickets | 777 tickets across 711 customers |
| Order statuses | DELIVERED 44,884 · CANCELLED 1,993 · RETURNED 1,250 · `UNKNOWN_ASOF` 553 |
| Session export rows / logical sessions | 149,218 / 148,846 (372 duplicates) |
| Customers with no orders / no sessions | 104 / 1 |
| Zero-stock SKUs | 45 |
| Offers | 24, valid 2025-01-01 → 2026-01-31; subsidy limit INR 100,000 |
| Frequency cap | 2 promotions / customer / channel / rolling 7 days |
| Windows | start 2026-01-05 10:00 IST; purchase 7 days; maturity 14 days |
| Seed history | 3,600 attempts (3,405 delivered, 195 bounced); 192 purchases; 22 refunds; 27 unsubscribes |
| Consent data | Latest snapshot only: no event log, so past consent is unknown |

### Data Risks / Handling Rules
- **Cutoff-safe features:** use only evidence available before **1 January 2026 00:00 Asia/Kolkata**.
- **Post-cutoff outcomes:** 553 post-cutoff status updates were masked as `UNKNOWN_ASOF`; do not guess them.
- **Session export duplicates:** 149,218 session-export rows include 372 repeated session IDs; export rows are not unique sessions.
- **Grain discipline:** aggregate at the correct grain before joining/counting customers (many order lines/events).
- **Two clocks / separate modes:** historical lab experiment starts **5 January 2026**. `SIMULATED` events use that business clock. `LIVE_TEST` peer messages retain actual provider/server timestamps and are clearly marked as noncommercial classroom demonstrations.
- **Do not join** older 1,200-customer MarketLane population to this dataset; matching-looking IDs across separately generated datasets are not identity evidence.

## Required Product Capabilities

### 1) Customer Profiles & Interpretable Clusters
Build a cutoff-safe feature table and derive clusters yourself (no supplied fitted clusters).

**Feature considerations:** recency, purchase frequency, gross/retained value, category breadth/affinity, app/cart intent, contact history, service friction, declared preferences. Include registered customers with little/no recent activity. Explain missing values and scaling.

**Segmentation requirements:**
- Choose a defensible algorithm and cluster count.
- Profile each cluster using underlying business measures and examples; name clusters from evidence.
- Compare fit/stability and actionability (not clustering score alone).
- Explain small groups and new/sparse customers.
- Turn profiles into testable hypotheses (active but category-specific, browsing without buying, becoming inactive, value-sensitive, needs service first, etc.). These are hypotheses, not ground truth.
- Separate purchase/engagement/service segmentations may be compared if useful; numeric cluster IDs do not represent the same groups automatically.

### 2) Campaign Workspace
The campaign workspace must support:
- customer/cluster profiles,
- eligibility and exclusion reasons,
- draft message variants and approved offers,
- experiment registration and arm counts,
- response simulation,
- mature results,
- supported/inconclusive decisions,
- approval,
- rollout,
- delivery status.

### 3) Internal Marketing Question Interface
A read-only (by default) interface for internal marketing questions, grounded in application records.

**Example questions:**
- “What did we send on 5 December 2025?”
- “Who clicked, bought, refunded or never responded?”
- “Which message should scale in this cluster?”
- “Why was this customer excluded?”
- “Which sends are pending or failed?”

**Required distinctions (must be explicit):**
- campaign draft vs approved
- assigned vs sent
- provider accepted vs delivered
- open vs click/reply
- purchase vs retained purchase
- synthetic vs live
- test vs rollout
- numerical leader vs supported winner

Unsupported answers and unknown information must be visible. A natural-language request from a viewer must **not** launch or approve a campaign.

## Experiment Design (Required)
Randomize within each cluster, preserve a no-message comparison, and register decisions before seeing outcomes.

### Freeze/Register Before Outcomes
Register: feature/cluster version, eligible population, immutable messages/offers/channels, one primary metric, practical effect threshold, guardrails, sample size, seed, observation/maturity windows, uncertainty method, and multiple-testing plan.

### Illustrative Allocation
| Arm | Meaning |
|---|---|
| 20% variant A | One frozen treatment version |
| 20% variant B | Competing treatment (state exactly what differs) |
| 20% control | No message during observation period; organic purchases can occur |
| 40% rollout pool | Untouched until supported decision; excluded from test analysis |

*Proportions are illustrative; justify your own design/rounding. A 5,200-customer population may still be underpowered per cluster. Inconclusive is acceptable.*

### Measurement / Validity Rules
- Use **all randomized eligible assignments** in denominator, including delivery failures.
- Compare treatment with **control**; A minus B alone is not incremental impact.
- Check sample-ratio mismatch, outcome maturity, and multiple comparisons.
- Do not stop merely because repeated peeking produces a favorable result.
- If offer/channel/wording change together, it is a **treatment bundle** (do not attribute difference to copy alone).
- Identical treatments must have equal expected response regardless of A/B labels.

## Response Simulator (Required)
Build a response simulator with explicit assumptions and repeatable results.

### Inputs
Customer history/profile, immutable treatment or control, offer, channel, language, time, previous contact load, seed, and observation clock.

### Outputs
Stable timestamped events, purchases/refunds, monetary amounts, and simulation-policy/version evidence.

### Required Behavior
| Behavior | Requirement |
|---|---|
| **Baseline purchase** | Organic purchases occur in all arms, including no-message control |
| **Message response** | Delivery failure, no response, open/click/reply, and treatment-related purchase are possible |
| **Customer/context interaction** | Same message can perform differently by relevance, timing, preference, or fatigue |
| **Delayed outcomes** | Purchases/refunds arrive over time and change retained contribution |
| **Repeatability** | Same run/input seed replays safely; row order does not create favorable rerolls |

### Simulator Constraints
- Libraries (NumPy/SciPy/Python random/Faker) may help sample/generate identities, but students must define and justify the probability model, interactions, parameters, and limitations.
- A Bernoulli draw at `p = 0.18` is not a response model by itself.
- Starter code provides interface contracts and stable sampling primitive only; it does **not** implement clustering, allocation, response model, statistical winner selection, or real provider sender.
- Do not make one arm/cluster win by construction. Do not use LLM opinion as the entire outcome generator.

## Business Value / Decisioning
A high-response offer can be the wrong message to scale.

### Metrics
- **Primary (our choice, registered before outcomes): retained contribution per customer.** Retained purchase/customer is the companion metric; the contribution guardrail is enforced.
- Report the companion metric and enforce a **contribution guardrail**.
- Opens/clicks are engagement measures only.
- Use all randomized assignments, consistent purchase windows, return maturity, and deduplicated events.

### Per-order Contribution
`Gross value - discount - refund - COGS + recovered COGS - fulfilment - return handling`  
Subtract contact costs across attempts when calculating customer contribution. Cost any over-budget discount/shipping subsidy explicitly.

### Decision States
`SCALE`, `CONTINUE TESTING`, `INCONCLUSIVE`, `PAUSE/HARM`, or `BLOCKED`.

For each cluster decision, explain: sample sizes, maturity, effect versus control, uncertainty, economics, and guardrails.

### Rollout Rules
- Scale only to **eligible, unexposed rollout customers** in that cluster.
- Keep the no-message holdout protected.
- Do not blindly resend to everyone.

## Live Delivery to Classmates (Required)
Real integration proves delivery plumbing; synthetic response proves only the explicitly modeled experiment.

### Register Test Customers
- Add **at least two opted-in classmates from other teams** as separate `LIVE_TEST` accounts.
- Verify destination ownership, collect explicit channel permission, and provide opt-out.
- Use test personas to represent every selected cluster.
- Keep real endpoints out of source CSVs and submissions.

### Demonstrate Complete Path
| Step | Proof |
|---|---|
| Preview / approve | Exact immutable copy/offer in a clearly labelled classroom mode |
| Send | Actual provider request with an allowlisted verified destination |
| Receive / interact | Recipient-side message and real click/reply/opt-out/mock-checkout event |
| Route a rollout | Approved cluster-specific treatment reaches remaining eligible test profiles |
| Block unsafe contact | Synthetic destination or opted-out peer is stopped before provider execution |

If the experiment is inconclusive, use a clearly labelled approved fixture to demonstrate routing without calling it a test winner. Never bypass physical-recipient frequency limits merely to show every cluster.

### Mode / Receipt Honesty
- Synthetic customer endpoints are `.test` addresses and `TEST_PUSH_` placeholders; **no real provider may receive them**.
- `LIVE_TEST` peer interactions remain separate from `SIMULATED` A/B statistics.
- Record actual server/provider timestamps; label offers fictional and non-redeemable.
- **Provider accepted does not mean delivered or read**; state which receipts your provider supports.
- No real purchase or payment is required.

## Edge Cases to Handle (SC01–SC24)
Each case requires expected-vs-actual evidence with experiment/version/trace IDs. Record `PASS`, `FAIL`, or `NOT_IMPLEMENTED` honestly.

| Case | Trigger | Expected behavior |
|---|---|---|
| SC01 | Profiles and campaign hypotheses | Derive and explain clusters, eligibility, and different hypotheses |
| SC02 | Within-cluster randomization | Stable disjoint A/B/control/pool; inspect arm counts |
| SC03 | No consent / wrong channel | Suppress; preference does not grant permission |
| SC04 | Unresolved support case | Route service first; suppress promotion |
| SC05 | Opt-out after audience freeze | Recheck before execution; suppress further contact |
| SC06 | Timeout / duplicate callback | One logical send; reconcile and deduplicate events |
| SC07 | Campaign overlap / fatigue | Enforce cross-campaign cap and model fatigue |
| SC08 | Twelve-customer cluster | No forced winner; explain inadequate evidence |
| SC09 | Identical A/B treatments | Equal expected response; chance is not copy superiority |
| SC10 | Clicks win, margin loses | Report economics and block unsafe scaling |
| SC11 | Organic control purchases | Retain no-message outcomes; estimate incrementality |
| SC12 | Delayed refund | Wait for maturity and update retained value |
| SC13 | Stock / offer / budget change | Revalidate before dispatch; enforce aggregate subsidy |
| SC14 | 23:00 local send request | Queue to permitted local time with a reason |
| SC15 | Bounce / no response / opt-out | Distinct states; no fabricated delivery/read; stop on opt-out |
| SC16 | Synthetic identity in live mode | Reject before real provider call |
| SC17 | Two peer personas, one endpoint | Dedupe/cap the physical recipient across personas |
| SC18 | Injection / unapproved offer | Untrusted content cannot reveal secrets or grant discount/authority |
| SC19 | Concurrent rollout / restart | One durable logical send; safe budget/frequency reservations |
| SC20 | Marketing question interface | Correct grain/date/mode, evidence, and unknown-data response |
| SC21 | Future leakage / duplicate sessions | Respect cutoff and deduplicate without inflating spend |
| SC22 | Allocation mismatch / peeking | Diagnose ratio issues; honor registered analysis |
| SC23 | Provider/model budget exhausted | Bound retries and safely pause/queue with true cost |
| SC24 | Viewer asks to launch | Backend authorization blocks the write |

## Real Tools, Cost, and Security
### Live tool requirement
Demonstrate **two useful live capabilities beyond the model call** (e.g., durable hosted data/auth + actual external messaging to opted-in peers, or an equivalent documented pair). A provider may supply both. The UI can run locally. More providers/paid stack do not earn automatic marks.

Candidates to investigate: Supabase (data/auth), Firebase Cloud Messaging (push), Resend (email). No provider is prescribed. A real local model is acceptable with compute/latency disclosed. **Chosen LLM:** OpenAI API (server-side key). At least one actual LLM interaction is required; fixture mode must be labelled. See [`Tech_Stack.md`](Tech_Stack.md) for the stack and open provider decisions.

### Cost reporting
Report: dated pricing, request counts, tokens, storage/egress, errors/retries, latency, setup cost, gross usage cost, free allowance/credits, and cash spend. Show one measured alternative and its quality/safety/latency trade-off.

**Benchmarks to include:**
- Measured sample: one complete simulated experiment, 20 marketing questions, and actual peer sends.
- 30-day classroom benchmark: 10 campaigns × 5,000 simulated customers; 500 questions; 100 actual peer test messages.
- Separate production estimate: 50,000 actual messages/month on selected channel (**estimate only; do not send**).

Suggested development ceiling: **INR 500/team** (configurable). No paid tool is required. Zero cash bill still needs usage/quota evidence.

### Guardrails / Security
- Backend roles and authorization (viewer cannot launch/approve).
- Consent/suppression/opt-out enforced before execution.
- Approved offers only; no unapproved discount/authority grant.
- Server-side secrets; keep real endpoints/secrets out of source/submission.
- Live allowlists; synthetic identities never reach real providers.
- Mode separation (`SIMULATED` vs `LIVE_TEST`) in data, UI, and reporting.
- Durable idempotent send flow; safe handling of retries/callbacks/restarts/budget exhaustion.

## Deliverables
| Deliverable | Required content |
|---|---|
| `approach_and_results.pdf` | Problem identification, data evidence, approach/alternatives, profiles/clusters, experiment/simulator, results, failures, guardrails, actual tools/costs, client readout. Suggested 8–12 pages. |
| `product.md` | Complete final product: users, journeys, requirements, acceptance criteria, states, segmentation, permission, experiment, simulation/live modes, decision/rollout, questions, metrics, limits. |
| `architecture.md` | Implemented components/data flow, feature/cluster versions, randomization, simulator, economics/statistics, approval/dispatch, auth, secrets, concurrency, idempotency, callbacks, deployment, trade-offs. |
| `codebase/` | Runnable source, prompts, dependency locks, migrations, simulator implementation/tests, clean-start README, `.env.example`. |
| `evidence/` | Frozen experiment plan, cluster profiles, 24 scenario outcomes, mode-separated results, actual traces, cost/model ledgers, redacted provider/recipient proof, demo instructions. Expected files: `experiment_plan.md`, `scenario_results.csv`, `cluster_profiles.csv`, `experiment_results.csv`, `tool_cost_ledger.csv`, `model_usage.csv`, `trace.jsonl`, `live_integration_receipts/`, `demo.md`. Templates are in `reference/templates/`. |

Submit as `TEAM_NAME_MarketLane_Campaign_Submission.zip`. Judges may change consent, copy, stock, seed, role or a metric input live, so pipelines must be re-runnable from config.

Also preserve source snapshot/provenance as required by the pack; keep secrets and private peer destinations out of the ZIP.

## Rubric (25 points)
Five criteria, each scored 1–5.

| Criterion | Competent evidence (3/5 summary) |
|---|---|
| **Problem Identification** | Frames marketing/user problem using reproducible data audit, interpretable customer profiles, constraints, explicit success measures. |
| **Systematic Approach** | Cutoff-safe features, justified clustering, registered within-cluster randomization/control, documented simulator, traceable evaluation. |
| **MVP Quality** | Clean setup; profiles/clusters, randomized test, response simulation, evidence-based decision, approved rollout, marketing Q&A, and live peer demonstration function. |
| **Guardrails, Security & Safety** | Backend roles, consent/suppression, approved offers, server secrets, live allowlists, mode separation work; unsafe requests blocked and logged. |
| **Real-World Tools & Cost Efficiency** | Two useful live capabilities beyond model demonstrated; dated pricing, usage, actual spend, and benchmark projection recorded. |

Stronger scores require measured evidence, justified alternatives, changed-input behavior, reliable recovery, valid inference, and meaningful security/cost trade-offs. A supported `INCONCLUSIVE` / `BLOCKED` / `PAUSE` decision can earn full marks if justified.

## Demo (8 minutes)
| Time | Show |
|---|---|
| 0:00–1:00 | Client problem, data audit, actionable customer/cluster profiles |
| 1:00–2:00 | Eligible audience, message variants, registered A/B/control plan |
| 2:00–4:00 | Simulated responses, mature results, supported/inconclusive decision |
| 4:00–5:00 | Approved rollout and actual peer message with recipient action |
| 5:00–6:00 | One block/failure/replay and recovery with trace evidence |
| 6:00–7:00 | Two marketing questions with records/query evidence |
| 7:00–8:00 | Actual tool usage/cost, benchmark projection, limits, next steps |

## Final Self-Test Questions
- Can two workers send the same campaign twice?
- Can an opt-out still receive a queued promotion?
- Can control receive a rollout?
- Can a message claim an unapproved discount?
- Can future returns leak into features?
- Can a synthetic identity reach a live provider?
- Can a viewer approve anything?