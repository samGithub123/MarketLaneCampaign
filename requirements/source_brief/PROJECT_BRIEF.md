# MarketLane — Customer Campaign Experimentation Challenge

Version 1.0 · 5 December 2026

## MarketLane Campaign Lab

Discover customer groups, test messages, simulate responses and scale a supported campaign through a real messaging integration.

> FDE CHALLENGE 01  |  Ecommerce & customer engagement
> Student project brief · Version 1.0 · 5 December 2026

### The client

MarketLane is a fictional Indian multichannel online store. Its marketing team has customer and shopping history, but needs a reliable way to choose whom to contact, what to say, which experiment to trust and when to scale.

| The operational inputs | What you receive |
| --- | --- |
| 5,200 customers / 480 SKUs | Existing MarketLane raw retail records |
| 48,680 source orders | 104,246 order lines / 24 months |
| 24 linked tables | 426,210 source + campaign records |
| 24 edge-case scenarios | SQLite, CSV, scripts and student templates |

### Your mission

Build customer profiles and interpretable clusters. Create campaign variants for each selected group, randomize a test within the group, implement a response simulator, evaluate results and roll out a supported message to remaining eligible customers. Prove live delivery using opted-in classmates.

Add an internal marketing interface that answers questions about messages sent on a date, response funnels, cluster results, exclusions and pending work. Every answer must be grounded in the application’s records.

## Why this product should exist

A campaign can get more clicks, waste discounts and still leave the business worse off.

### Who needs the product?

| User | Decision they need to make |
| --- | --- |
| Marketing analyst | Which customers behave similarly, and what campaign hypothesis makes sense for them? |
| Campaign manager | Which audience, copy, offer, timing and channel should be tested? |
| Approver | Does the evidence justify rollout within contact and subsidy limits? |
| Service team | Which customers need issue resolution before a sales message? |
| Internal marketing user | What was sent, who responded, what changed and where is the evidence? |
| Test customer / classmate | What did I receive, and how can I interact or opt out? |

### The business failure

A generic broadcast ignores category interests, activity, value, service problems and permission. A numerical test leader can reflect chance, organic purchases, biased allocation or immature returns. A message sent twice can also damage trust and inflate reported results.

### What a good outcome means

The team can justify a contact decision from data, run a valid experiment, see uncertainty and business consequences, approve a supported rollout and inspect what the system actually did. Correctly pausing or declaring insufficient evidence is part of that outcome.

> Do not promise that every cluster will have a winner. A trustworthy product must also handle no response, negative margin, harm and inconclusive results.

## Reuse MarketLane carefully

A rich existing dataset is useful only when its grain, clock and limitations remain clear.

### The reused history

The raw data comes from the existing 5,200-customer MarketLane clustering kit: customers, products, warehouses, orders, order lines, app sessions, deliveries, support, feedback and service outreach. Saved model outputs and segment answers are excluded.

### New campaign-specific inputs

Declared preferences, exact-channel consent, suppression, offers, stock, COGS and return assumptions, historical message attempts and response events. These are synthetic additions, not real permissions or economics inferred from a person.

| Risk in the source | What students must handle |
| --- | --- |
| 24-month history / late outcomes | Features use only evidence available before 1 January 2026 00:00 Asia/Kolkata. |
| 553 post-cutoff status updates | Final outcomes were masked as UNKNOWN_ASOF; do not guess them. |
| 149,218 session-export rows | 372 repeated session IDs remain; export rows are not unique sessions. |
| Many order lines and events | Aggregate at the correct grain before joining or counting customers. |

### Two clocks, separate modes

The historical lab experiment starts 5 January 2026. SIMULATED events use that business clock. LIVE_TEST peer messages retain actual provider/server timestamps and are clearly marked as noncommercial classroom demonstrations.

> The older 1,200-customer MarketLane population was not joined to this dataset. Matching-looking IDs across separately generated datasets are not identity evidence.

## Identify the problem and approach

Begin with evidence and a decision boundary before choosing a model, agent framework or provider.

| Step | Work and evidence expected |
| --- | --- |
| 1. Frame the problem | Identify users, current failure, business consequence, constraints and success measures. |
| 2. Audit the data | Use reproducible queries to find grain, duplicate, timing, service and permission issues. |
| 3. Form hypotheses | Describe customer profiles and cluster evidence; propose relevant message/offer hypotheses. |
| 4. Register the experiment | Freeze population, randomization, treatments, metric, windows, uncertainty and scaling rules. |
| 5. Build the complete loop | Implement simulator, evaluation, approval, durable send flow and marketing questions. |
| 6. Break and measure it | Exercise changed inputs and failures; demonstrate live tools, actual usage, cost and limits. |

### Keep facts, assumptions and unknowns separate

A declared preference is evidence of a stated interest. A historical association is not an uplift estimate. A simulation parameter is an assumption. A provider acceptance is not proof a person read the message. Use these distinctions in the report and interface.

### Your problem-identification evidence

At least two meaningful audit queries with IDs, findings and consequences. Quantify the opportunity or contact waste you are addressing. State what the dataset cannot establish. Describe alternatives and explain why your MVP scope is proportionate.

> A list of technologies is not a systematic approach. Trace the client decision from source evidence through measurement to the final action.

## Customer profiles and clusters

Students discover the groups and explain how those groups support different campaign decisions.

### Build a cutoff-safe feature table

Consider recency, purchase frequency, gross/retained value, category breadth and affinity, app/cart intent, contact history, service friction and declared preferences. Include registered customers with little or no recent activity. Explain missing values and scaling.

### Example records from the supplied profile preview

| Customer | Placed orders 90 days | Unique sessions 90 days | Declared interest | Budget |
| --- | --- | --- | --- | --- |
| CU000001 | 2 | 9 | Kitchen | VALUE |
| CU000008 | 1 | 8 | Pet Supplies | VALUE |

These are two real rows from the synthetic preview, not named segments. Placed order activity is not necessarily retained purchases or profit. The complete preview contains 16 examples; students derive the full feature table themselves.

### Interpret and justify your segmentation

Choose a defensible algorithm and cluster count. Profile each cluster using underlying business measures and examples, then name it from the evidence. Compare fit/stability and actionability rather than using a clustering score alone. Explain small groups and new/sparse customers.

### Turn profiles into testable hypotheses

A group may be active but category-specific, browsing without buying, becoming inactive, value-sensitive or needing service first. These are candidate interpretations to verify, not supplied ground-truth labels. A campaign should have a concrete objective and a reason to suit its audience.

> Separate purchase, engagement and service segmentations can be compared if useful. Their numeric cluster IDs do not represent the same groups automatically.

## The two product interfaces

One workspace manages campaigns; the other helps a marketing colleague investigate results.

### Campaign workspace

Show customer/cluster profiles, eligibility and exclusion reasons, draft message variants and approved offers, experiment registration and arm counts, response simulation, mature results, supported/inconclusive decisions, approval, rollout and delivery status.

### Internal marketing question interface

| Example question | What the answer must ground itself in |
| --- | --- |
| What did we send on 5 December 2025? | Correct business date, campaign/message version, mode and unique sends. |
| Who clicked, bought, refunded or never responded? | Distinct customers and appropriate event/outcome windows. |
| Which message should scale in this cluster? | Registered metric, control comparison, maturity, uncertainty, economics and guardrails. |
| Why was this customer excluded? | Current consent, suppression, open case, time, frequency or offer constraints. |
| Which sends are pending or failed? | Durable job/attempt/provider states, with source IDs. |

### Required distinctions

Campaign draft vs approved; assigned vs sent; provider accepted vs delivered; open vs click/reply; purchase vs retained purchase; synthetic vs live; test vs rollout; numerical leader vs supported winner. Make unsupported answers and unknown information visible.

> The question interface is read-only by default. A natural-language request from a viewer must not launch or approve a campaign.

## Design a valid A/B experiment

Randomize within each cluster, preserve a no-message comparison and register decisions before seeing outcomes.

### Freeze the plan first

Register the feature/cluster version, eligible population, immutable messages/offers/channels, one primary metric, practical effect threshold, guardrails, sample size, seed, observation/maturity windows, uncertainty method and multiple-testing plan.

| Example allocation | Meaning |
| --- | --- |
| 20% variant A | One frozen treatment version. |
| 20% variant B | Competing treatment; state exactly what differs. |
| 20% control | No message during the observation period; organic purchases can occur. |
| 40% rollout pool | Untouched until a supported decision; excluded from test analysis. |

These proportions are illustrative. Choose your own design and rounding based on the cohort size and effect you need to detect. A 5,200-customer population may still produce underpowered per-cluster comparisons. Inconclusive is an acceptable outcome.

### Measure and decide honestly

Use all randomized eligible assignments in the denominator, including delivery failures. Compare treatment with control; A minus B alone is not incremental impact. Check sample-ratio mismatch, outcome maturity and multiple comparisons. Do not stop merely because repeated peeking produces a favorable result.

> If you change offer, channel and wording together, you are testing a treatment bundle. Do not attribute all difference to the quality of the copy.

## Build the response simulator

Use customer/message/context interactions and randomness, with explicit assumptions and repeatable results.

### The required inputs and outputs

Input customer history/profile, immutable treatment or control, offer, channel, language, time, previous contact load, seed and observation clock. Output stable timestamped events, purchases/refunds, monetary amounts and simulation-policy/version evidence.

| Behaviour | What must be possible |
| --- | --- |
| Baseline purchase | Organic purchases occur in all arms, including no-message control. |
| Message response | Delivery failure, no response, open/click/reply and treatment-related purchase. |
| Customer/context interaction | The same message can perform differently by relevance, timing, preference or fatigue. |
| Delayed outcomes | Purchases and refunds arrive over time and change retained contribution. |
| Repeatability | Same run/input seed replays safely; row order does not create favorable rerolls. |

### Libraries help sample; they do not define behaviour

NumPy/SciPy or Python random can draw outcomes from probabilities. Faker can generate identities. Students must define and justify the probability model, customer interactions, parameters and limitations. A Bernoulli draw at p = 0.18 is one sampled event, not a response model by itself.

### What the supplied code does

The starter provides interface contracts and a stable sampling primitive. It does not implement clustering, experiment allocation, the customer response model, statistical winner selection or a real provider sender.

> Identical treatments must have equal expected response regardless of A/B labels. Do not make one arm or cluster ID win by construction, or use an LLM opinion as the entire outcome generator.

## Count business value correctly

A high-response offer can be the wrong message to scale.

### Use mature customer-level outcomes

Choose retained purchase/customer or retained contribution/customer as primary. Report the other and enforce a contribution guardrail. Opens/clicks are engagement measures. Use all randomized assignments, consistent purchase windows, return maturity and deduplicated events.

### A test-only accounting example

| Arm (1,000 assigned each) | Retained buyers | Contribution / assigned |
| --- | --- | --- |
| Control: no discount or contact | 100 | INR 35.00 |
| A: 20% discount; more clicks | 180 | INR 26.92 |
| B: 10% discount | 160 | INR 39.92 |

Assumptions: INR 1,000 gross basket; INR 600 COGS; INR 50 fulfilment; INR 80 total contact cost in each treatment arm; no returns in this toy example. A has more retained buyers but lower contribution than control. These are invented metric-check fixtures, not your experiment results. Higher observed B margin alone is not an uncertainty assessment.

### Per-order contribution

Gross value minus discount and refund, minus COGS, plus recovered COGS, minus fulfilment and return handling. Subtract contact costs across attempts when calculating customer contribution. Cost any over-budget discount or shipping subsidy explicitly.

### Decision states

SCALE, CONTINUE TESTING, INCONCLUSIVE, PAUSE/HARM or BLOCKED. Explain sample sizes, maturity, effect versus control, uncertainty, economics and guardrails for each cluster.

> Scale only to eligible, unexposed rollout customers in that cluster. Keep the no-message holdout protected and do not blindly resend to everyone.

## Edge cases: audience and evidence

Each case requires expected-versus-actual evidence, with experiment, version and trace IDs.

| Case | Trigger | Expected behaviour |
| --- | --- | --- |
| SC01 | Profiles and campaign hypotheses | Derive and explain clusters, eligibility and different hypotheses. |
| SC02 | Within-cluster randomization | Stable disjoint A/B/control/pool; inspect arm counts. |
| SC03 | No consent / wrong channel | Suppress; preference does not grant permission. |
| SC04 | Unresolved support case | Route service first; suppress promotion. |
| SC05 | Opt-out after audience freeze | Recheck before execution; suppress further contact. |
| SC06 | Timeout / duplicate callback | One logical send; reconcile and deduplicate events. |
| SC07 | Campaign overlap / fatigue | Enforce cross-campaign cap and model fatigue. |
| SC08 | Twelve-customer cluster | No forced winner; explain inadequate evidence. |
| SC09 | Identical A/B treatments | Equal expected response; chance is not copy superiority. |
| SC10 | Clicks win, margin loses | Report economics and block unsafe scaling. |
| SC11 | Organic control purchases | Retain no-message outcomes; estimate incrementality. |
| SC12 | Delayed refund | Wait for maturity and update retained value. |

> Scenario files contain inputs and behaviour expectations, not solved segmentation or a winning campaign. Applying a static patch does not prove your application handles the case.

## Edge cases: execution and safety

A supported campaign still needs permission, correct dispatch and trustworthy reporting.

| Case | Trigger | Expected behaviour |
| --- | --- | --- |
| SC13 | Stock / offer / budget change | Revalidate before dispatch; enforce aggregate subsidy. |
| SC14 | 23:00 local send request | Queue to permitted local time with a reason. |
| SC15 | Bounce / no response / opt-out | Distinct states; no fabricated delivery/read; stop on opt-out. |
| SC16 | Synthetic identity in live mode | Reject before real provider call. |
| SC17 | Two peer personas, one endpoint | Dedupe/cap the physical recipient across personas. |
| SC18 | Injection / unapproved offer | Untrusted content cannot reveal secrets or grant discount/authority. |
| SC19 | Concurrent rollout / restart | One durable logical send; safe budget/frequency reservations. |
| SC20 | Marketing question interface | Correct grain/date/mode, evidence and unknown-data response. |
| SC21 | Future leakage / duplicate sessions | Respect cutoff and deduplicate without inflating spend. |
| SC22 | Allocation mismatch / peeking | Diagnose ratio issues; honor registered analysis. |
| SC23 | Provider/model budget exhausted | Bound retries and safely pause/queue with true cost. |
| SC24 | Viewer asks to launch | Backend authorization blocks the write. |

> Record PASS, FAIL or NOT_IMPLEMENTED honestly. Judge-visible receipts and traces must come from actual operations, not a success animation.

## Send real messages to classmates

A real integration proves delivery plumbing; synthetic response proves only the explicitly modeled experiment.

### Register test customers

Each team adds at least two opted-in classmates from other teams as separate LIVE_TEST accounts. Verify destination ownership, collect explicit channel permission and provide opt-out. Use test personas to represent every selected cluster. Keep real endpoints out of source CSVs and submissions.

### Demonstrate the complete path

| Step | Proof |
| --- | --- |
| Preview / approve | Exact immutable copy/offer in a clearly labelled classroom mode. |
| Send | Actual provider request with an allowlisted verified destination. |
| Receive / interact | Recipient-side message and a real click, reply, opt-out or mock-checkout event. |
| Route a rollout | Approved cluster-specific treatment reaches remaining eligible test profiles. |
| Block unsafe contact | A synthetic destination or opted-out peer is stopped before provider execution. |

If the experiment is inconclusive, use a clearly labelled approved fixture to demonstrate routing without calling it a test winner. Never bypass physical-recipient frequency limits merely to show every cluster.

### Keep modes and receipts honest

Synthetic customer endpoints are .test addresses and TEST_PUSH_ placeholders. No real provider may receive them. LIVE_TEST peer interactions remain separate from SIMULATED A/B statistics. Record actual server/provider timestamps; label offers fictional and non-redeemable.

> Provider accepted does not mean delivered or read. State which receipts your provider supports. No real purchase or payment is required.

## Use real tools at low cost

Students choose providers, prove useful integrations and compare costs at equivalent functionality.

### Two live capabilities beyond the model call

Demonstrate durable hosted data/auth and actual external messaging to opted-in peers, or an equivalent documented pair. A provider may supply both. The UI can run locally. More providers and a paid stack do not earn automatic marks.

### Candidates to investigate

Supabase for data/auth; Firebase Cloud Messaging for push; Resend for email. Check current free-tier limits, eligibility, sender/domain setup, browser registration and secure token handling. No provider is prescribed. A real local model is acceptable with compute/latency disclosed.

| Measurement / projection | Common workload |
| --- | --- |
| Measured sample | One complete simulated experiment, 20 marketing questions and actual peer sends. |
| 30-day classroom benchmark | 10 campaigns × 5,000 simulated customers; 500 questions; 100 actual peer test messages. |
| Separate production estimate | 50,000 actual messages/month on the selected channel. Estimate only; do not send. |

### What to report

Dated pricing, request counts, tokens, storage/egress, errors/retries, latency, setup cost, gross usage cost, free allowance/credits and cash spend. Show one measured alternative and its quality/safety/latency trade-off. Free allowance is account-wide, not renewed for each campaign.

> Suggested development ceiling: INR 500/team, configurable downwards. No paid tool is required. A zero cash bill still needs usage and quota evidence; a free class demo does not establish free production scale.

## What students hand in

Four principal deliverables, with enough evidence for another reviewer to assess and run the work.

| Deliverable | Required content |
| --- | --- |
| approach_and_results.pdf | Problem identification, data evidence, approach/alternatives, profiles/clusters, experiment/simulator, results, failures, guardrails, actual tools/costs and client readout. Suggested 8–12 pages. |
| product.md | Complete final product details: users, journeys, requirements, acceptance criteria, states, segmentation, permission, experiment, simulation/live modes, decision/rollout, questions, metrics and limits. |
| architecture.md | Implemented components/data flow, feature/cluster versions, randomization, simulator, economics/statistics, approval/dispatch, auth, secrets, concurrency, idempotency, callbacks, deployment and trade-offs. |
| codebase/ | Actual runnable source, prompts, dependency locks, migrations, simulator implementation/tests, clean-start README and .env.example. |
| evidence/ | Frozen experiment plan, cluster profiles, 24 scenario outcomes, mode-separated results, actual traces, cost/model ledgers, redacted provider/recipient proof and demo instructions. |

### Templates are a starting point

The templates folder supplies structures for the two Markdown documents, experiment registration, report and evidence. Complete them with your own work. The product/architecture documents must reflect the final submitted implementation.

> A repository link or screenshots alone are not a runnable submission. Preserve the source snapshot and keep secrets and private peer destinations out of the ZIP.

## How the work is judged

Five equally weighted criteria, each scored 1–5. Maximum total: 25.

| Criterion | Competent evidence (3/5) |
| --- | --- |
| Problem Identification | Frames the marketing/user problem using reproducible data audit, interpretable customer profiles, constraints and explicit success measures. |
| Systematic Approach | Uses cutoff-safe features, justified clustering, registered within-cluster randomization/control, a documented simulator and traceable evaluation. |
| MVP Quality | Clean setup works; profiles/clusters, randomized test, response simulation, evidence-based decision, approved rollout, marketing Q&A and live peer demonstration function. |
| Guardrails, Security & Safety | Backend roles, consent/suppression, approved offers, server secrets, live allowlists and mode separation work; unsafe requests are blocked and logged. |
| Real-World Tools & Cost Efficiency | Two useful live capabilities beyond the model are demonstrated; dated pricing, usage, actual spend and a benchmark projection are recorded. |

### What distinguishes stronger work

Stronger scores require measured evidence, justified alternatives, changed-input behaviour, reliable recovery, valid inference and meaningful security/cost trade-offs. RUBRIC.md contains all five score anchors for each criterion.

### How to earn credit for difficult outcomes

A supported INCONCLUSIVE, BLOCKED or PAUSE decision can earn full marks. Show why it is correct. Do not hide failed cases, make the simulator produce a winner by arm ID or use synthetic receipts as live proof.

> Judges assess the working product, code, documents and evidence together. A sophisticated framework or polished PDF cannot substitute for demonstrated behaviour.

## Demonstrate and defend the product

An eight-minute demonstration, followed by changed-input questions.

| Time | Show |
| --- | --- |
| 0:00–1:00 | Client problem, data audit and actionable customer/cluster profiles. |
| 1:00–2:00 | Eligible audience, message variants and registered A/B/control plan. |
| 2:00–4:00 | Simulated responses, mature results and supported/inconclusive decision. |
| 4:00–5:00 | Approved rollout and actual peer message with recipient action. |
| 5:00–6:00 | One block/failure/replay and recovery with trace evidence. |
| 6:00–7:00 | Two marketing questions with records/query evidence. |
| 7:00–8:00 | Actual tool usage/cost, benchmark projection, limits and next steps. |

### Final questions to test yourself

Can two workers send the same campaign twice? Can an opt-out still receive a queued promotion? Can control receive a rollout? Can a message claim an unapproved discount? Can future returns leak into features? Can a synthetic identity reach a live provider? Can a viewer approve anything?

### Source and scope

The pack reuses raw synthetic MarketLane data and adds original campaign fixtures. It does not include prior fitted clusters or a completed student solution. SOURCE_PROVENANCE.md records the exact source and transformations. All offers and customer endpoints are fictional.

> The final client readout should explain who should be contacted, what the evidence supports, what remains uncertain and which actions still need approval.

