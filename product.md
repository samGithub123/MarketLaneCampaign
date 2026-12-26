# MarketLane Campaign Lab — Product specification

Team: TEAM_NAME | Version: 1.0 | Updated: 19 December 2026

A campaign decision tool for a fictional Indian online store. It answers one question: **which message should be sent to which eligible customer group, is the result trustworthy, and is it safe and economical to scale?** All customer data is synthetic.

Related: [architecture.md](architecture.md) · [approach_and_results.pdf](approach_and_results.pdf) · [evidence/](evidence/) · [COMMANDS.md](COMMANDS.md)

## Client problem and evidence

MarketLane has two years of customer and shopping history but no reliable way to decide on a campaign. A broadcast ignores consent, open service problems and customer differences. A test that looks like a win can come from chance, from purchases that would have happened anyway, from refunds not yet received, or from sales that lose money.

Observed in the data ([data_audit.md](evidence/data_audit.md), 24 tables, 426,210 rows, 5,200 customers):

| Finding | Consequence if ignored |
|---|---|
| 372 app sessions are exported twice (149,218 rows, 148,846 sessions) | App activity is overstated |
| Joining orders to sessions multiplies value 34.4 times (INR 4.16 billion instead of 120.85 million) | Customer value and group choice are wrong |
| 553 orders (1.1%) had no final status by 1 January 2026 | Guessing them leaks future information |
| 104 customers have no orders | An inner join drops them from segmentation |
| 724 email opt-outs, 249 unknown consents, 46 complaint suppressions | Messages to people who did not agree |
| 711 customers have an unresolved support ticket | Promotion sent to someone waiting for help |

Constraints: a single developer, INR 500 development ceiling, no real purchases or payments, and no real message to any customer in the data.

## Users, permissions and journeys

Permissions are enforced by the server. Every refusal is written to the audit log with a trace ID.

| User | Can do | Cannot do |
|---|---|---|
| Viewer | Read groups, campaigns, experiments, verdicts and delivery status; ask marketing questions | Change anything; ask why a named customer was excluded |
| Analyst | Draft campaigns, messages and experiment plans; run checks; evaluate results | Request or give approval; freeze or assign |
| Manager | Everything an analyst drafts; request approval; schedule; freeze plans; assign customers | Approve |
| Approver | Approve or reject campaigns; recheck audiences; evaluate results | Draft campaigns or plans |
| Test recipient | Confirm by email, open the link, press the interest or mock checkout button, opt out | Sign in; see any other person |

**Main journey**

1. The analyst opens **Segments**, reads each group's profile and hypothesis.
2. The analyst or manager drafts a campaign with two messages built on approved offers.
3. The manager requests approval. The approver checks the audience, exclusion reasons and offers, then approves. Copy, offers and audience are frozen.
4. The manager freezes the experiment plan and assigns customers to A, B, control and pool.
5. The analyst, manager or approver runs the health checks. At maturity the analyst evaluates, which runs the simulator for each ready experiment, and reads the verdict.
6. Only a `SCALE` verdict makes a rollout list from the untouched pool.
7. The operator sends the approved copy to registered test recipients from the command line.
8. Anyone signed in asks what happened on **Marketing AI**.

**Evaluate gate.** Evaluate and Early look use only experiments whose plan is frozen, whose customers are assigned and whose health checks (split ratio, sample size, identical messages) are on record. A flagged check counts as done and still blocks a winner. For each ready experiment the simulator run is saved or replayed first, then the verdict is computed. Experiments that are not ready are skipped and listed with what each is waiting for, in a message on the page and in the response; if none is ready the server answers 409 and logs the refusal. The buttons are hidden for viewers and disabled until at least one experiment is ready. Every page, including Segments, needs sign-in.

## Goals, metrics and scope

| Item | Definition |
|---|---|
| Primary metric | Retained contribution per **assigned** customer: gross value − discount − refund − product cost + recovered cost − fulfilment − return handling − contact cost |
| Companion metric | Share of assigned customers with a purchase that was not refunded |
| Practical effect | INR 25 per customer against control |
| Guardrail | No variant may scale if it is more than INR 5 below control |
| Engagement only | Opens and clicks never decide a winner |
| Success | Each group gets a justified decision. "Inconclusive" is a valid outcome |

**Excluded claims:** no claim about real customer behaviour; message effects are assumptions of the simulator. No claim that an accepted email was delivered, opened or read. The live test shows the delivery path works, not that any message performs better.

## Customer profiles and segmentation

- **Cutoff:** only information known before 1 January 2026 00:00 Asia/Kolkata.
- **Grain:** one row per registered customer, summarised per source table before joining (`features.customer_features_v1`).
- **Model:** k-means, k = 5, seed 42, on 8 scaled columns (recency, orders in 24 months and 90 days, kept value, categories bought, sessions, cart adds, tickets). Version `kmeans_v1`.
- **Missing activity:** customers who never ordered are grouped, with days since last order set to 730.

| Group | Customers | Eligible (email) | Share of kept value | Hypothesis |
|---|---|---|---|---|
| Engaged regulars | 1,704 | 1,113 | 45.9% | News of new items, with no discount, raises contribution |
| Quiet-app regulars | 1,503 | 1,019 | 33.7% | A replenishment reminder raises contribution |
| Lapsed buyers | 949 | 678 | 15.6% | A time-limited win-back offer raises retained purchases |
| Newer light buyers | 905 | 702 | 4.9% | A minimum-basket offer raises contribution |
| Browsers yet to buy | 139 | 107 | 0.0% | A first-order message raises retained purchases. **Too small to test** |

Groups overlap: average assignment confidence is about 0.3 for the four large groups, and the silhouette score is 0.192. They are segments of a continuous spread, not distinct types. Category and language are similar in every group. Customers who register after the cutoff have no group until a new run.

## Functional requirements

| ID | User need / behaviour | Priority | Acceptance example | Final status |
|---|---|---|---|---|
| FR-01 | Explainable customer groups from cutoff-safe data | MVP | Given any data dated after the cutoff in the feature inputs, the check fails | Implemented |
| FR-02 | Consent, suppression, ticket, frequency and quiet-hour checks with reasons | MVP | Given an open ticket, the customer is excluded with `OPEN_SUPPORT_TICKET` | Implemented |
| FR-03 | Offer, stock, copy and budget checks | MVP | Given copy claiming more than the offer, it is refused with 422 | Implemented |
| FR-04 | Campaign approval that freezes copy and audience | MVP | Given an approved campaign, the database rejects an edit | Implemented |
| FR-05 | Pre-registered plan and within-group random assignment | MVP | Given the same seed, the same customers get the same arms | Implemented |
| FR-06 | Repeatable response simulation | MVP | Given a replay, events are identical and not doubled | Implemented |
| FR-07 | Verdict with uncertainty, economics and guardrails | MVP | Given an immature outcome, no winner can be declared | Implemented |
| FR-08 | Rollout to unexposed eligible pool only after `SCALE` | MVP | Given `INCONCLUSIVE`, the rollout request is refused | Partial: the list is produced; nothing is sent from it automatically, and there is no separate rollout approval |
| FR-09 | Real email to consenting test recipients | MVP | Given an opted-out recipient, the queued message is blocked | Implemented |
| FR-10 | Recipient interaction and opt-out | MVP | Given two presses of one link, one event is stored | Implemented |
| FR-11 | At least two classmates from other teams as recipients | MVP | Two verified external recipients receive and act | **Not done**: tested with the developer's own mailboxes |
| FR-12 | Read-only marketing questions with evidence | MVP | Given "launch the campaign", it is refused | Implemented for a fixed set of 8 queries |
| FR-13 | Four roles with backend authorisation | MVP | Given a viewer approving, the server returns 403 and logs it | Implemented |
| FR-14 | Two live capabilities beyond the model | MVP | Hosted data or auth, plus external messaging | **Partial**: external email only; the database is local |
| FR-15 | Route excluded ticket holders to service | Optional | A service task is created | Partial: the reason is named, nothing is sent |
| FR-16 | Scheduled background worker | Optional | Due sends go out unattended | Deferred: sends run from a command |
| FR-17 | Push channel live sending | Optional | A push reaches a device | Deferred: push exists in eligibility and simulation only |
| FR-18 | Ask about a campaign by name | Optional | "How did Win-back do?" answers | Deferred: ask by group name |

## Campaign and experiment lifecycle

**Campaign:** `DRAFT` → `PENDING_APPROVAL` → `APPROVED` → `SCHEDULED`. Rejection or revision returns it for editing. After approval, a change means a new version.

**Experiment plan:** `DRAFT` → `FROZEN` → assigned once. The plan records group, eligible audience fingerprint, messages, split (20% A, 20% B, 20% control, 40% pool), seed 20260105, primary metric, INR 25 effect, INR 5 guardrail, 95% confidence, at least 100 customers per arm, sample-ratio threshold p < 0.001, Holm correction, 7-day purchase window and 14-day maturity.

**Clock:** send 5 January 2026 10:00 IST; analysis 19 January 2026 10:00.

**Verdicts:**

| Verdict | Meaning |
|---|---|
| `SCALE` | Gain of at least INR 25, interval above zero and Holm-corrected p below 0.05 |
| `CONTINUE TESTING` | Outcomes not mature |
| `INCONCLUSIVE` | Evidence not enough, or too few customers |
| `PAUSE/HARM` | The whole interval is below zero: the message loses money |
| `BLOCKED` | The experiment is invalid (sample-ratio mismatch or identical messages) |

A **numerical leader** is only ahead on the numbers. A **supported winner** exists only with `SCALE`. No group reached `SCALE`, so no pool customer was contacted.

## Simulation behaviour

- Every assigned customer, including control, can buy without any message, based on their own order rate.
- A or B customers may bounce, open, click, unsubscribe and buy. Fit depends on category, language, channel, send hour, budget band, recent contacts and open tickets.
- Purchases can be refunded days later, which lowers contribution.
- The arm label is never part of a random draw, so identical messages behave identically for the same customer.
- Rates for bounce, open, click, unsubscribe, refund and basket size are measured from 3,600 historical attempts. Message effects are assumed: history was not randomised.

Settings: [simulation_policy.md](evidence/simulation_policy.md).

## Live peer testing

- A recipient is registered by the operator, only if the address is on the server's allowlist. `.test` addresses and `TEST_PUSH_` tokens are refused.
- Registration sends a confirmation link. Consent starts as `PENDING`; only `OPTED_IN` recipients are sent anything.
- Every message is marked "Classroom demonstration", states the offer is fictional, and carries an opt-out link. Opting out is final.
- Live records are `LIVE_TEST` with real timestamps and are never mixed with simulated results.
- Because no variant won, the send is labelled `FIXTURE`, not a winner.
- Demonstrated: confirmation, one campaign email accepted by Gmail, a click and a mock checkout ([receipt](evidence/live_integration_receipts/live_send_receipt.md)). The links pointed at the developer's computer.

## Marketing question interface

Supported: sends on a date; the response funnel by group; which message to scale; why a customer was excluded; pending or failed sends; live activity; campaign status. It also answers what one named campaign sent. The model calls one or more of these eight fixed read-only queries and writes the answer; it cannot write SQL or change data. Each answer shows the records of the last query, their mode and a trace ID. The wording is not checked against the records. Dates are business dates for simulated data and real dates for live data. Unknown information is answered as unknown. Common action requests and attempts to reveal secrets are refused by pattern before the model is called, and each question is written to the audit log.

Evaluation: the current assistant passed 18 of 20 questions on 27 December 2026 ([marketing_questions.md](evidence/marketing_questions.md)); the previous one passed 20 of 20.

## States, business rules and edge cases

Rules: at most 2 promotions per person per rolling 7 days; quiet hours 22:00–08:00 IST for live email (customer preference in the lab); only `OPTED_IN` on the exact channel; control is never contacted during the test.

| Case | Behaviour | Result |
|---|---|---|
| SC01 Profiles and hypotheses | Five groups derived and profiled | PASS |
| SC02 Randomisation within group | Disjoint exact arms, reproducible | PASS |
| SC03 No consent or wrong channel | Excluded; preference is not consent | PASS |
| SC04 Open support case | Excluded from promotion | PASS |
| SC05 Opt-out after freeze | Rechecked before scheduling and before sending | PASS |
| SC06 Timeout or duplicate callback | One logical send; unknown outcome not resent | PASS |
| SC07 Overlap and fatigue | Cap across campaigns; fatigue in simulation | PASS |
| SC08 Tiny group | No winner; insufficient evidence | PASS |
| SC09 Identical A and B | Same events; no winner | PASS |
| SC10 Clicks win, margin loses | `PAUSE/HARM` (shown with made-up data) | PASS |
| SC11 Organic control purchases | Kept; effect is variant minus control | PASS |
| SC12 Delayed refunds | No winner before maturity | PASS |
| SC13 Stock, offer or budget change | Rechecked at approval and before live send | PASS |
| SC14 Late-night send | Queued with reason `QUIET_HOURS` | PASS |
| SC15 Bounce, silence, opt-out | Distinct states; delivery never assumed | PASS |
| SC16 Synthetic identity in live mode | Refused before the provider | PASS |
| SC17 Two personas, one mailbox | One person, one cap | PASS |
| SC18 Injection or unapproved offer | Refused and logged | PASS |
| SC19 Two workers or restart | Sent once; budget held | PASS |
| SC20 Marketing questions | Grounded answers with sources | PASS |
| SC21 Leakage and duplicates | Cutoff respected; duplicates removed | PASS |
| SC22 Allocation mismatch, early looks | Flagged and logged as interim | PASS |
| SC23 Quota or budget exhausted | At most 3 attempts; stays queued | PASS |
| SC24 Viewer launches | 403 and audit row | PASS |

Actual behaviour, evidence and the limit of each case: [scenario_results.csv](evidence/scenario_results.csv). "PASS" means the expected behaviour was observed within the limits written there; several delivery cases were rehearsed with a pretend provider.

## Quality and security requirements

| Area | Requirement as met |
|---|---|
| Roles | Server-side checks on every changing route; signed tokens expiring after 60 minutes |
| Secrets | Only in `codebase/.env`, which git ignores |
| Recipients | Allowlist, confirmation, opt-out; addresses stay in the local database |
| Reliability | One logical send per campaign, person, message and week; marked before the provider call |
| Audit | Trace ID on actions; refusals logged; [trace.jsonl](evidence/trace.jsonl) exported |
| Latency | Median 1.5 s per routed question with the previous assistant; 50,000 simulated outcomes in 1.1 s |
| Cost | INR 500 ceiling for sends; 200 model calls a day; INR 0.49 model spend measured before the assistant was replaced |

## Dependencies, assumptions and final limitations

**Live:** OpenAI `gpt-4o-mini`, Gmail SMTP. **Local:** PostgreSQL 18, API, website, simulator. **Fixture:** pretend email provider for tests and safety rehearsals.

**Not demonstrated**

- Recipients from other teams, and a message acted on from another person's device.
- A hosted database or hosted sign-in.
- Delivery, bounce or read receipts (Gmail gives none to this system).
- Any real commercial effect. All four experiments test the same two Home Essentials messages, so the group-specific hypotheses above are untested.
- Enough statistical power: the tests can usually detect INR 76–115, not the planned INR 25.
- Unattended scheduling, live push, and load on a running multi-user service.

`gpt-4o-mini` is marked deprecated by OpenAI; a replacement should be evaluated on the 20 questions.
