<div class="cover" markdown="1">

# MarketLane Campaign Lab

<p class="subtitle">Which message should go to which eligible customers, can the result be trusted, and is it safe to scale?</p>

<p class="meta">Approach and results · FDE Challenge 01 · Team: {{TEAM}} · 19 December 2026</p>

<div class="answer" markdown="1">

**Short answer: do not scale any message yet.** Four customer groups were tested in a simulator against sending nothing. All four results are **inconclusive**. The tests can usually detect a gain of INR 76–115 per customer, while the gain worth acting on was set at INR 25. The workflow that reaches this answer (profiles, permission checks, approval, randomised test, evidence-based decision, safe sending and grounded questions) is built and tested. All outcome numbers in this report are **simulated**; only the email delivery test is real.

</div>
</div>

## 1. The problem

MarketLane, a fictional Indian online store, has two years of customer history but no dependable way to decide on a campaign.

| Who decides | What they need |
|---|---|
| Marketing analyst | Which customers behave alike, and what is worth testing |
| Campaign manager | Audience, copy, offer, timing and channel |
| Approver | Whether the evidence justifies a rollout within limits |
| Service team | Who needs a problem solved before any sales message |

A broadcast ignores consent, open complaints and differences between customers. A test can look like a win because of chance, purchases that would have happened anyway, refunds that have not arrived, or sales that lose money. So success here is not "a winner": it is a **justified decision**, including the decision not to act.

**Measure chosen before any outcome:** retained contribution per assigned customer (value after discount, refunds, product cost, shipping, returns and contact cost), with a practical effect of INR 25 and a guardrail of INR 5 below control.

## 2. Evidence from the data

24 linked tables, 426,210 synthetic rows: 5,200 customers, 48,680 orders, 149,218 session export rows. All row counts match the supplied manifest, and all consistency checks return zero problems.

| Finding | Why it matters | Handling |
|---|---|---|
| 372 sessions exported twice; cart adds 47,614 raw, 47,495 real | Overstates app interest | Keep one row per session |
| Joining orders to sessions gives INR 4,156 million instead of 120.9 million (34.4×) | Wrong value, wrong targets | Summarise each table per customer first |
| 553 orders (1.1%) with unknown status at the cutoff | Guessing leaks the future | Kept as unknown |
| 104 customers with no orders | Lost by an inner join | Kept and grouped |
| Email consent: 4,227 yes, 724 no, 249 unknown | Permission is not implied | Only an explicit yes counts |
| 711 customers with an unresolved ticket; 46 complaint suppressions | Wrong moment to sell | Excluded from promotion |

**Cutoff:** features use only what was known before 1 January 2026 (India time). An automated check confirms no later data reaches them, and a planted leak proves the check works.

**Grain:** one row per customer for features; one row per assignment for experiments; one row per logical send for delivery.

**Unknowns:** past consent (only the latest snapshot exists), how much any message changes behaviour (history was not randomised), and real delivery or reading of an email.

**Scope:** one developer, INR 500 ceiling, no real payments, no real message to any customer in the data.

## 3. Customer groups and hypotheses

**Approach:** k-means on eight scaled measures: recency, orders (24 months and 90 days), kept value, categories, app sessions, cart adds and support tickets. Preferences, category and language describe groups but do not form them.

{{FIG_GROUPS}}

| Group | Customers | Days since order (average) | Orders, 24 months | Cart adds, 90 days | Hypothesis to test |
|---|---|---|---|---|---|
| Engaged regulars | 1,704 | 29 | 12.5 | 2.7 | News of new items, no discount |
| Quiet-app regulars | 1,503 | 32 | 10.5 | 0.3 | Replenishment reminder |
| Lapsed buyers | 949 | 162 | 7.5 | 1.2 | Time-limited win-back offer |
| Newer light buyers | 905 | 80 | 2.8 | 1.4 | Offer with a minimum basket |
| Browsers yet to buy | 139 | 101 | 0.1 | 1.1 | First-order message (not testable) |

**Choosing k.** 3 to 7 groups were compared on fit, stability and whether each group suggests a different action.

| k | Silhouette | Stability across seeds | Stability on 80% samples | Judgement |
|---|---|---|---|---|
| 3 | 0.224 | 0.97 | 0.93 | Separates best, but only active, quiet and non-buyers |
| 4 | 0.192 | 0.98 | 0.91 | Mixes good lapsed customers with light buyers |
| **5** | **0.192** | **0.97** | **0.95** | **Stable, and each group suggests a campaign** |
| 6 | 0.189 | 0.97 | 0.93 | More groups, little new meaning |
| 7 | 0.183 | 0.89 | 0.68 | Unstable |

**Honest limit:** separation is low for every k. These are useful slices of a continuous spread, not distinct kinds of people; average assignment confidence in the four large groups is about 0.3. Other clustering algorithms were not compared.

**Eligible for email:** 1,113 / 1,019 / 678 / 702 / 107. With 20% per arm, the fifth group would have about 21 per arm against a minimum of 100, so it is not tested and nothing is rolled out to it on a guess.

## 4. Experiment and simulator

### Registered before outcomes

| Item | Setting |
|---|---|
| Unit | Customers in a group's frozen, eligible audience |
| Arms | A 20%, B 20%, no message (control) 20%, rollout pool 40% |
| Draw | SHA-256 of seed 20260105, experiment and customer; exact arm sizes |
| Messages | A: "Get 10% off Home Essentials." B: "New Home Essentials picks have arrived." |
| Windows | Send 5 January 2026 10:00; purchases 7 days; maturity 14 days |
| Analysis | 95% bootstrap interval, permutation test, Holm correction over 8 comparisons |
| Validity | At least 100 per arm; sample-ratio check at p < 0.001; early looks logged as interim |

The database rejects assignment without a frozen plan and any later change. A redraw gives the same arm for every customer; a different seed moves 72%.

**A treatment bundle:** A and B differ in both offer and wording, so a difference could not be credited to wording alone. All four groups received the same two messages, so **the group-specific hypotheses above remain untested**.

### Response simulator

1. Every customer, control included, may buy with no message, based on their own order rate.
2. A sent message may bounce, be opened, clicked or unsubscribed from.
3. An opened message adds a small chance of purchase, scaled by fit (category, language, channel, hour, budget band) and reduced by recent contact and open tickets.
4. A purchase may be refunded days later.

| Measured from 3,600 past attempts | Value | Assumed (ours) | Value |
|---|---|---|---|
| Bounce | 5.42% | Extra purchase chance after opening | 0.012 × fit |
| Open (of delivered) | 35.15% | Category match / mismatch | 1.35 / 0.8 |
| Click (of opened) | 21.97% | Fatigue per recent contact | × 0.75 |
| Refund (of purchases) | 11.46% | Open support ticket | × 0.7 |
| Typical basket | INR 1,310 | Click before buying | × 2.0 |

The arm label is never an input, so identical messages give identical behaviour. Replays are identical whatever the order of customers. **Alternative considered:** asking a language model to invent outcomes was rejected: it is not repeatable or explainable.

## 5. Results and decision

All figures are **SIMULATED** and mature (19 January 2026).

{{FIG_EFFECT}}

| Group | A / B / control contribution per customer (INR) | A vs control [95% interval] | B vs control [95% interval] | Decision |
|---|---|---|---|---|
| Lapsed buyers | 27.8 / 29.0 / 54.1 | −26.4 [−77.5, 22.2] | −25.1 [−81.9, 32.5] | Inconclusive |
| Quiet-app regulars | 129.3 / 164.2 / 117.1 | +12.2 [−68.0, 88.6] | +47.1 [−34.8, 128.3] | Inconclusive |
| Engaged regulars | 125.2 / 126.0 / 129.0 | −3.8 [−75.1, 67.7] | −3.0 [−73.5, 71.3] | Inconclusive |
| Newer light buyers | 74.4 / 40.9 / 26.7 | +47.7 [−11.3, 113.3] | +14.2 [−29.5, 63.9] | Inconclusive |

Every interval includes zero and every corrected p-value is 1.0.

### Worked example: Quiet-app regulars, message B

| Per arm (204 customers each) | Message B | Control |
|---|---|---|
| Buyers / kept (not refunded) | 30 / 29 | 22 / 20 |
| Gross sales (INR) | 82,429 | 63,213 |
| Refunds (INR) | 3,059 | 5,788 |
| Product cost less recovered (INR) | 44,472 | 32,475 |
| Shipping, returns, contact (INR) | 1,401 | 1,060 |
| **Contribution per assigned customer** | **INR 164.19** | **INR 117.11** |

B is the **numerical leader**: +INR 47 and more buyers. It is **not a supported winner**: the interval runs from −35 to +128, and the corrected p-value is 1.0. With a different random seed this group even turns into a loss (pause/harm, A −73, B −111). A decision that flips with the seed must not be acted on.

### Why inconclusive, and what it would take

| Group | Customers per arm | Gain usually detectable (INR) | Needed per arm to detect INR 25 |
|---|---|---|---|
| Lapsed buyers | 135 | 76 | 1,240 |
| Quiet-app regulars | 204 | 115 | 4,300 |
| Engaged regulars | 222 | 105 | 3,880 |
| Newer light buyers | 140 | 86 | 1,670 |

The planning rule (100 per arm, based on purchase rate) was too weak for a money measure, because contribution per customer varies so much. The threshold was **not** changed after seeing results.

**Organic purchases:** 65 of 701 control customers bought with no message. Counting treated sales alone would credit those to the campaign.

**Clicks are not money:** in a constructed example, a message with ten times the clicks and INR 100 less contribution per customer is rated pause/harm.

**Decision:** no rollout; the 40% pool stays untouched.

## 6. Guardrails, failures and replay

All 24 required cases are recorded as PASS, each with its limits, in `evidence/scenario_results.csv`. 319 automated tests pass on the final working copy. The 24 cases did not change; the later additions are the Evaluate gate (only frozen, assigned and health-checked experiments are simulated and evaluated, and skipped ones are reported), a sign-in requirement on the groups route, and tests for each refused out-of-order step and role.

**The assistant was replaced after 19 December** with a simpler tool-calling agent (LangGraph, eight read-only queries). It keeps the pattern refusals, the audit entry, usage logging and the daily call limit. It no longer checks the model's wording, and on 27 December it passed 18 of the 20 evaluation questions (the previous assistant passed 20): one expects no results for a group that has since been tested, and an out-of-scope question is declined in words rather than with a refusal status. That run used 35 model calls, median 1.3 s, USD 0.0045. On 27 December a new environment installed from the submission ZIP passed all the tests then in place (314) against the existing database.

**Clean start rehearsed on 19 December (before those additions):** the submission ZIP was unpacked, installed into a new environment and loaded into an empty database. All tests passed, the website built, and the results and decision files came out identical to the submitted ones.

| Risk | What the system does | Cases |
|---|---|---|
| No consent, wrong channel, open ticket | Excluded with every reason listed | SC03, SC04 |
| Opt-out after approval or queueing | Rechecked before scheduling and again before sending; blocked | SC05 |
| Timeout, repeat request, double click | One logical send; unknown outcome never resent; one event | SC06 |
| Two workers, restart mid-send | Each sent once; restarted worker sends nothing again | SC19 |
| Budget or provider limit | At most 3 attempts; then stays queued with the reason | SC23 |
| Synthetic identity reaches live mode | Refused before the provider is contacted | SC16 |
| One mailbox under two personas | One person, one weekly cap | SC17 |
| Unapproved discount, prompt injection | Refused and logged; the model can only run the listed read-only queries | SC18 |
| Viewer tries to approve or launch | 403 from the server, with an audit record | SC24 |
| Future data, duplicate sessions | Cutoff views and deduplication | SC21 |
| Uneven split, repeated peeking | Ratio check; early looks cannot name a winner | SC22 |

**Permission and security proof.** Roles are enforced by the server. Frozen plans, approvals, events and consent history are protected by database triggers. Secrets stay in a git-ignored file. Recipient addresses stay in the local database; evidence shows internal IDs only. Email links are signed, expire, hold no address, and do nothing until a button is pressed.

**Failures found while building, and fixed**

| What happened | Effect | Fix |
|---|---|---|
| Two workers checked the budget at the same moment | 4 messages sent with money for 3 | Lock and in-flight reservation; re-run sends exactly 3 |
| Email connection did not check the server certificate | Credentials exposed to interception | Verified TLS |
| Previous assistant sent group numbers and words in unexpected forms | 16 of 20 questions correct | Parameters cleaned and filled from the question: 20 of 20 |
| Verdicts were computed but never saved | 2 questions had no answer | Save step added |

## 7. Live tools, cost and capacity

### What ran for real

| Step | Evidence |
|---|---|
| Confirmation email, consent given through the link | `RCP-10cf2d76`, PENDING → OPTED_IN |
| Approved campaign message sent | `SND-a2d09f23df81`, accepted by Gmail in 4.6 s |
| Recipient pressed interest, then mock checkout | Two `LIVE_TEST` events six minutes later |
| Repeat, opt-out, synthetic address | Blocked (rehearsed with a pretend provider) |

The message was labelled a **fixture**, not a winner. Gmail does not report delivery or reading to this system, so neither is claimed.

**Limits of the live proof.** The recipients were the developer's own mailboxes, not classmates from other teams, and the links pointed at the developer's computer. Only **one** external capability besides the model is used (email); the database is local, so hosted data or sign-in is **not demonstrated**.

### Measured use and cost

Prices read 19 December 2026; USD 1 = INR 92.31. Model use, latency and the model comparison below were measured with the previous assistant. One question to the new one can take more than two calls.

| Item | Measured | Cost |
|---|---|---|
| OpenAI gpt-4o-mini | 70 calls (4 failed), 28,090 tokens in, 1,908 out | USD 0.0054 (INR 0.49) |
| Gmail | 3 real emails | 0 |
| PostgreSQL, API, website, simulator | 121 MB database | 0 (own computer) |
| Setup | No domain or subscription | 0 |

**Latency:** median 1.5 s to route a question; 50,000 simulated outcomes in 1.1 s; eligibility for 5,000 customers in 0.27 s.

**Model alternative measured** (same 20 routing questions):

| | gpt-4o-mini | llama3.2 on this computer |
|---|---|---|
| Routed correctly | 20 / 20 | 18 / 20 |
| Median time | 1.48 s | 3.00 s |
| Cost for the 20 | USD 0.0014 | 0 per call (hardware not counted) |
| Data leaves the computer | Yes | No |

The hosted model was chosen for accuracy. It is marked deprecated by its provider, so a successor should be tested on the same questions.

### Projections (estimates, not run)

| Scenario | Estimate |
|---|---|
| 30 days: 10 campaigns × 5,000 simulated customers | No external cost; 87,713 events, about 309 MB if stored |
| 500 marketing questions | USD 0.072 (INR 6.67) |
| 100 test emails | 0, inside Gmail's daily limit |
| Production: 50,000 emails a month (about 1,666 a day) | Above Gmail's 500 a day; Amazon SES about USD 5.00 (INR 462), before domain, hosting, monitoring and support |

## 8. Client readout

### What to tell the client

1. **Do not roll out either message to any group.** Nothing shows that they beat sending nothing.
2. **The test was too small to settle it.** Detecting INR 25 needs 1,240 to 4,300 customers in each arm, more than the whole eligible audience of the group.
3. **Fix service issues first.** 711 customers have an open ticket and are held back from promotion.
4. **Exclusions limit reach.** 22% to 35% of each large group cannot be emailed (no consent, open ticket or complaint).

### Recommended next steps

| Order | Action | Why |
|---|---|---|
| 1 | Before the next test, choose a larger practical effect or a measure that varies less, size the test for it and register it | Even all four groups pooled (about 700 per arm) could not detect INR 25 |
| 2 | Test group-specific messages, one change at a time | The hypotheses are still untested |
| 3 | Add hosted data and a public link address; invite external test recipients | Completes the live proof |
| 4 | Add a background worker, bounce reading and reconciliation of unknown sends | Needed before unattended use |
| 5 | Check the new assistant's wording against its records, and replace the deprecated model | Its answers are not verified; reading them on 27 December found errors that the 20-question score did not catch |

### Residual risks and limitations

| Risk | Meaning |
|---|---|
| Message effects are assumptions | Simulated results say nothing about real customers |
| One seed changes one verdict | Evidence is fragile at this size |
| Low group separation | Group names are working labels |
| Consent history unknown | Only the latest snapshot can be checked |
| Manual sending and local hosting | Not ready for production load or availability |
| Assistant wording is not checked | A wrong number or delivery claim can appear; the records of the last query are shown beside the answer |
| Same person with two mailboxes | Cannot be detected |

**Where the proof is:** `product.md`, `architecture.md`, and `evidence/` (data audit, profiles, frozen plan, results, scenarios, trace, cost ledgers, redacted live receipts, demo script).
