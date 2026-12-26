# MarketLane Campaign Lab — Implemented architecture

Team: TEAM_NAME | Code revision: built on commit `3220041` and the removal of the previous assistant | Updated: 27 December 2026

Related: [product.md](product.md) · [approach_and_results.pdf](approach_and_results.pdf) · [COMMANDS.md](COMMANDS.md)

The Marketing assistant was replaced after 19 December 2026. The related documents and the files in `evidence/` may still describe the previous one.

## Architecture diagram and rationale

```mermaid
flowchart LR
  U[Staff browser] -->|HTTP + signed token| W[Next.js website :3000]
  W -->|REST| API[FastAPI application :8000]
  R[Test recipient] -->|signed link| PUB[Link pages only :8001]
  CLI[Operator commands] --> DISP[Dispatcher]
  API --> M[Modules: analytics, eligibility, campaign flow, experiment, assistant]
  CLI --> SIM[Simulation runner] --> PKG[marketlane_sim package]
  M --> DB[(PostgreSQL 18)]
  SIM --> DB
  DISP --> DB
  PUB --> DB
  DISP -->|SMTP, verified TLS| G[Gmail]
  G --> R
  M -->|tool choice and answer| O[OpenAI]
```

| Component | Code |
|---|---|
| Website: campaigns, segments, experiments, delivery, marketing AI | `codebase/frontend/src/app/` |
| API and routes | `codebase/backend/app/main.py`, `app/routers/` |
| Features and clustering | `app/modules/analytics/` |
| Eligibility and offer checks | `app/modules/eligibility.py`, `offers.py` |
| Approval | `app/modules/campaign_flow.py` |
| Plans, assignment, diagnostics, statistics, decisions | `app/modules/experiment/` |
| Response simulator (no database, no clock) | `codebase/simulator/marketlane_sim/` |
| Sending, recipients, links | `app/modules/delivery/`, `app/public_main.py` |
| Marketing assistant (LangGraph agent and its queries) | `app/modules/assistant/simple_agent.py`, `tools.py` |
| SQL source data, migrations, audit queries | `database/` |

**Choices and alternatives**

| Choice | Alternative considered | Reason |
|---|---|---|
| Plain SQL migrations with a checksum runner | ORM migrations, CSV or SQLite files | One visible source of truth; an applied file cannot silently change |
| Rules in the database (triggers) as well as code | Code only | Frozen plans, approvals and events stay frozen even if code has a bug |
| Hash-derived random draws | A seeded generator in row order | Same result whatever the order; a replay cannot re-roll |
| PostgreSQL locks and `SKIP LOCKED` | Redis or Celery | One less service; safety comes from transactions |
| Separate link application | Expose the whole API | A public address would reach only the recipient pages |
| Fixed queries chosen by a model | Model-written SQL | A question cannot read or change anything unplanned |
| Local PostgreSQL | Hosted database (Neon, Supabase) | Chosen for simplicity; **costs one of the two live capabilities** |

## Data model and provenance

| Schema | Contents | Changeable? |
|---|---|---|
| `source` | 24 student-pack tables, 426,210 rows | No: triggers reject every write |
| `features` | Cutoff views and `customer_features_v1` | Rebuilt by migration |
| `segments` | Cluster runs and assignments | Append only |
| `campaign` | Campaigns, variants, approvals, message snapshots, frozen audience, rechecks, reservations, budget | Guarded by triggers |
| `experiment` | Plans, assignments, diagnostics, decisions, results, metric registry | Frozen rows immutable |
| `sim` | Runs and events (`SIMULATED`) | Append only |
| `delivery` | Recipients, personas, consent log, sends, attempts, events (`LIVE_TEST`) | Attempts and consent log immutable |
| `audit` | Trace log, model usage, cost ledger | Append |

- **Cutoff:** features read views that expose only what was known before 2026-01-01 00:00 IST; a status not yet known stays `UNKNOWN_ASOF`.
- **Deduplication:** one row per `session_id` (372 exact repeats removed). Each table is summarised per customer before joining.
- **Versions:** `customer_features_v1`, `kmeans_v1` (run `run_046760e57cad`), plan version 1, `sim-policy-1.0` with a configuration hash, assistant prompt `agent_v2`, model `gpt-4o-mini` (the exact model version is logged with each call).
- **IDs:** `trace_id` links an action to its records; stable `event_id` and unique `idempotency_key` stop double counting.

Migrations are explained line by line in [SQL_EXPLAINED.md](database/SQL_EXPLAINED.md).

## Segmentation and experiment design

- **Model:** k-means on 8 standardised columns. k was compared from 3 to 7 on silhouette, Davies-Bouldin, seed stability, sample stability and group meaning ([k_comparison.md](evidence/k_comparison.md)). k = 5 is stable (0.97 across seeds, 0.954 on samples); separation is low at every k. Other algorithms were not compared.
- **Assignment:** customers in a group's frozen eligible audience are ranked by SHA-256 of (seed, experiment, customer) and cut into exact blocks of 20 / 20 / 20 / 40%. Largest remainders get leftover customers. The draw can be re-run and compared by fingerprint.
- **Guards:** the database refuses assignment without a frozen plan, a second assignment, or any edit. The audience fingerprint must match the plan.
- **Analysis plan:** registered before outcomes and not changed afterwards.

## Response simulator

`simulate(run, seed, assignment, profile, treatment, send_time, economics, policy)` returns time-stamped events. Control has no treatment.

1. **Organic purchase:** 1 − exp(−daily rate × 7 days), daily rate being the average of the 90-day and 24-month order rates; a small floor for people who never ordered; capped at 0.6.
2. **Message:** bounce at the measured 5.42%; open 35.15% and click-if-opened 21.97%, each multiplied by a fit factor.
3. **Fit factor:** category, language, channel, send hour, budget band against offer type, recent contacts, open ticket.
4. **Message purchase:** only after an open, base 0.012 × fit, doubled after a click.
5. **Order:** at most one per window; log-normal basket around the customer's usual; discount only if opened before buying and above the minimum.
6. **Refund:** 11.46% of purchases, 2–7 days later.

Draws are SHA-256 of (seed, run, customer, event name); the arm is never an input. `visible_events(at)` hides anything after the look time, so a later refund cannot be seen early.

**Sensitivity:** with a different seed one group (Quiet-app regulars) moves from `INCONCLUSIVE` to `PAUSE/HARM`; halved or doubled uplift and stronger fatigue change no verdict. **Limits:** message effects are assumed; no seasonality or influence between customers; refunds are all or nothing; email rates are reused for push.

## Statistical and economic evaluation

- **Unit and denominator:** every assigned customer, including delivery failures.
- **Comparison:** each variant against control.
- **Uncertainty:** 95% bootstrap interval of the difference in mean contribution and a two-sided permutation p-value, 10,000 resamples each, seeded from the plan.
- **Multiplicity:** Holm correction across all 8 variant comparisons.
- **Gate:** not mature → `CONTINUE TESTING`; too few per arm → `INCONCLUSIVE`; sample-ratio mismatch or identical messages → `BLOCKED`.
- **Verdict:** `SCALE` needs a gain ≥ INR 25, interval low above 0 and corrected p < 0.05. Interval entirely below 0 → `PAUSE/HARM`. More than INR 5 below control can never scale.
- **Holdout:** the rollout list takes only `POOL` customers with no earlier send, and rechecks eligibility and offer.
- **Logging:** every look is recorded as interim or final; a mature verdict is not hidden by a later interim one. No sequential testing.
- **Readiness:** `POST /experiments/evaluate` first asks `experiment/readiness.py` which experiments are frozen, assigned and health-checked (`GET /experiments/readiness` shows the same answer to the page). Only those are simulated (`simulation/runner.py`, replayed if already saved) and evaluated. Others are returned in `skipped` with the reasons `NOT_FROZEN`, `NOT_ASSIGNED` or `HEALTH_CHECK_MISSING`; if none is ready the route refuses with 409 and an audit entry. A look at the results (`peek`) is refused before assignment.

## Approval, dispatch and callback flow

```mermaid
stateDiagram-v2
  [*] --> QUEUED: enqueue (checks pass)
  QUEUED --> BLOCKED: recheck fails
  QUEUED --> QUEUED: quiet hours, budget, retry later
  QUEUED --> ATTEMPTED: claimed and saved
  ATTEMPTED --> ACCEPTED: provider accepts
  ATTEMPTED --> FAILED: rejected or 3 tries used
  ATTEMPTED --> QUEUED: temporary error
  ATTEMPTED --> ATTEMPTED: outcome unknown, never resent
```

- **Approval** needs the approver role. It rechecks offers and copy, freezes the audience with exclusion reasons, commits budget under a lock, and writes hashed message snapshots that the database will not change.
- **Enqueue** takes a per-person lock, returns the existing send for the same campaign, person, message and week, and checks approval, offer, stock, consent, allowlist, persona and the 2-per-7-days cap.
- **Claim** uses `FOR UPDATE SKIP LOCKED` and checks everything again.
- **Budget:** a global advisory lock counts money spent plus money reserved by in-flight sends. A first version let two workers overspend (4 sends with money for 3); the reservation fixed it, confirmed in [concurrency_check.md](evidence/live_integration_receipts/concurrency_check.md).
- **Crash safety:** `ATTEMPTED` is committed before the provider call; the result is recorded in a second transaction.
- **Retries:** at most 3 attempts, waiting 1 then 2 minutes.
- **Callbacks:** Gmail has no webhooks. The only callback is the recipient pressing a button; its event ID is derived from the send and action, so repeats store nothing.

There is **no background worker**: `python -m app.modules.delivery.live run` processes due sends.

## Live integrations and security

| Integration | Use | Protection |
|---|---|---|
| Gmail SMTP | Confirmation and campaign email | App password in `.env`; certificate-verified TLS; allowlist checked before connecting |
| OpenAI `gpt-4o-mini` | Choosing queries and writing the answer | Server-side key; 30-second timeout; step limit per question; daily call limit; queries are read-only |

- **Sign-in:** salted password hashes; HS256 token, 60-minute life; role checked on the server.
- **Links:** signed with a key derived from, but different to, the login secret; carry only internal IDs; expire (72 hours, opt-out 90 days); opening a link changes nothing, only pressing the button does.
- **Mode separation:** separate schemas and a `mode` column; synthetic addresses and customer IDs cannot enter the recipient registry or queue.
- **Redaction:** evidence uses internal IDs; the receipt writer stops if an address would appear.
- **Not done:** HTTPS for the local services, sign-in rate limiting, secret rotation, and role checks on operator commands (they need access to the computer).

## Marketing assistant

A LangGraph tool-calling agent ([simple_agent.py](codebase/backend/app/modules/assistant/simple_agent.py)). The route `POST /assistant/ask` requires a sign-in and limits a question to 500 characters.

```mermaid
flowchart LR
  Q[Question] --> C{Refusal check}
  C -->|refused| R[Fixed refusal]
  C -->|allowed| L[llm node]
  L -->|tool calls| T[tools node]
  T -->|results| L
  L -->|no tool call| A[Answer and records]
```

Before the model is called, email addresses are removed from the question, and injection, secret and action requests are refused by pattern.

1. The model receives the system prompt and the question, and may call one or more of eight queries: `sends_on_date`, `campaign_sends`, `response_funnel`, `which_to_scale`, `why_excluded`, `pending_or_failed_sends`, `live_activity`, `campaign_status`.
2. Each query runs on a read-only connection with the user's role: `why_excluded` is refused to viewers, and viewers get counts without customer IDs.
3. The results go back to the model, which calls another query or writes the answer. A limit of 10 graph steps stops a loop.
4. The page shows the answer with the records of the last query made.
5. Each answered or refused question is written to `audit.trace_log` with its trace ID; an answered one lists the queries used and the prompt version.
6. Every model call is logged in `audit.model_usage`, and calls stop at `MAX_MODEL_CALLS_PER_DAY` (default 200).

The system prompt is a versioned file ([agent_v2.txt](codebase/backend/app/modules/assistant/prompts/agent_v2.txt)). It asks the model to use only returned facts, to name the data mode and not to invent dates. These are instructions, not checks.

**Limits compared with the previous assistant**

- The refusal patterns catch only common wordings. The model has no "action" choice to catch the rest; it still cannot change business records, because it has only the read-only queries.
- The wording is not checked, so a wrong number or a false delivery claim can reach the page. The records are shown beside the answer.
- A question that fails with an error is not in the audit log, though its model calls are logged.
- There is no evaluation set. The automated tests cover the queries, the route's sign-in, the refusals, the audit entry and one pass through the graph with a pretend model, not answer quality.

## Deployment, observability and costs

**Clean start:** create `marketlane_db`; copy `.env.example`; install `requirements.txt` in a virtual environment; `python database/apply_migrations.py`; create demo users; build the groups, experiments, simulated responses and verdicts; start the API and website ([codebase/README.md](codebase/README.md)). Versions are locked (`requirements.lock.txt`, `package-lock.json`).

**Rehearsed on 19 December 2026** from the extracted submission ZIP, with a new Python environment and an empty database: 302 tests passed at that time, the website built, and `experiment_results.csv` and `decision_report.md` came out identical to the submitted files. The setup script reuses the recorded campaign IDs because the arm draw includes the experiment ID; campaigns created by people get random IDs.

**Modes:** fixture (pretend provider, tests), local (database, simulator), live (Gmail, OpenAI).

**Observability:** `audit.trace_log`, `trace.jsonl` export, model usage and cost ledgers, delivery status page.

Measured on 19 December 2026, with the previous assistant:

| Measured | Value |
|---|---|
| Model calls / cost | 70 (4 failed), USD 0.0054 (INR 0.49) |
| Real emails | 3, no charge |
| Database size | 121 MB |
| 10 campaigns × 5,000 customers, in memory | 1.1 s, 87,713 events, about 309 MB if stored |

**Production projection (not run):** 50,000 emails a month is about 1,666 a day, above a personal Gmail limit of 500. Amazon SES à la carte would be about USD 5.00 (INR 462) a month before domain, hosting, monitoring and support ([cost_report.md](evidence/cost_report.md)).

## Validation evidence and remaining risks

- **Tests:** 319 automated tests pass after the assistant was replaced (324 before; 302 at the clean-install rehearsal on 19 December; the clean install has not been repeated). Scenario tests are spread across the test files and mapped per scenario.
- **Scenarios:** SC01–SC24 recorded in [scenario_results.csv](evidence/scenario_results.csv) with limits. The assistant parts of SC18, SC20 and SC23 were recorded with the previous assistant: the SC18 refusals and SC23 daily limit apply again (tested in `tests/test_assistant_agent.py`), but the wording check in SC20 no longer exists.
- **Changed inputs:** seed, uplift, fatigue (simulation); stock, budget, offer and metric values (tests).

**Failures found and fixed during the build**

| Failure | Fix |
|---|---|
| Two workers overspent the send budget | Lock plus in-flight reservation |
| Email connection did not verify the server certificate | Default verified TLS context |
| Previous assistant: first real run passed 16 of 20 | Cleaned model parameters, filled IDs from the question |
| Verdicts were not saved, so 2 questions failed | Command to save verdicts |

**Next priorities:** hosted database; external recipients and a public link address; larger or higher-effect experiments with group-specific messages; a worker with reconciliation of unknown sends and bounce reading; replacement for the deprecated model.
