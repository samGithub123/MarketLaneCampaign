# Command Reference

All commands are for **PowerShell**, run from the project root (`MarketLaneCampaign/`) unless a block changes folder.
They call the project's own Python (`codebase\backend\.venv`), so no activation is needed.

- [Every phase](#every-phase): the commands you use daily
- [Phase 1](#phase-1--data-understanding--preparation): setup, data, checks
- [Phase 2](#phase-2--customer-segmentation): grouping customers
- [Phase 3](#phase-3--campaign-management): consent, offers, approval, Campaigns page
- [Phase 4](#phase-4--experiment-engine): frozen plan, random assignment, checks, Experiments page
- [Phase 5](#phase-5--response-simulator): simulation policy, saved experiments, simulated responses
- [Phase 6](#phase-6--evaluation-and-decisions): results, verdicts, decision report
- [Phase 7 · Approval and delivery](#phase-7--approval-and-delivery)
- [Phase 8 · AI marketing assistant](#phase-8--ai-marketing-assistant)
- [Phase 9](#phase-9)

---

## Every phase

### Database

| Task | Command |
|---|---|
| Show applied and pending SQL files (changes nothing) | `codebase\backend\.venv\Scripts\python database\apply_migrations.py --status` |
| Apply new SQL files (applied ones are skipped) | `codebase\backend\.venv\Scripts\python database\apply_migrations.py` |

Never edit a SQL file under `database\source\` or `database\migrations\` after it has been applied. Add a new numbered file in `database\migrations\`.

### Run the application

API (stop with `Ctrl+C`):

```powershell
cd codebase\backend
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

- Health check: http://localhost:8000/health
- API docs: http://localhost:8000/docs

Frontend (second terminal):

```powershell
cd codebase\frontend
npm install
npm run dev
```

- Page: http://localhost:3000

### All tests

From `codebase\backend` (needs the database):

```powershell
.venv\Scripts\python -m pytest -v
```

### Git

```powershell
git status          # .env and .venv must not be listed
git add -A
git commit -m "Phase N activity M: what changed"
git push
```

---

## Phase 1 — Data Understanding & Preparation

### 1. First-time setup (once per machine)

Needs Python 3.11, Node 20+, PostgreSQL 18 and Git.

```powershell
# 1. Create the database in pgAdmin:  CREATE DATABASE marketlane_db;

# 2. Configuration, then edit codebase\.env: DATABASE_URL (your password),
#    JWT_SECRET (any long random text) and OPENAI_API_KEY
copy codebase\.env.example codebase\.env

# 3. Python environment
python -m venv codebase\backend\.venv
codebase\backend\.venv\Scripts\python -m pip install --default-timeout 90 -r codebase\backend\requirements.txt

# 4. Load the source data and create the schemas (a few minutes the first time)
codebase\backend\.venv\Scripts\python database\apply_migrations.py
```

In `DATABASE_URL`, write `@` in the password as `%40` and `#` as `%23`.
Do not run `copy` again if `codebase\.env` already exists: it overwrites your settings.

### 2. Data audit

Regenerate `evidence\data_audit.md`:

```powershell
codebase\backend\.venv\Scripts\python database\audit\build_report.py
```

### 3. Data checks (pgAdmin Query Tool)

```sql
-- 24 source tables
SELECT count(*) FROM information_schema.tables
WHERE table_schema = 'source' AND table_type = 'BASE TABLE';

-- Source data is read-only: this must fail with an error
UPDATE source.customers SET city = city WHERE false;

-- Duplicate sessions removed: 149218 rows become 148846
SELECT (SELECT count(*) FROM source.app_sessions)  AS raw_rows,
       (SELECT count(*) FROM features.v_sessions)  AS clean_rows;

-- One feature row per customer: 5200
SELECT count(*) FROM features.customer_features_v1;
```

### 4. Leakage test

From `codebase\backend`. The second command saves the result as evidence:

```powershell
.venv\Scripts\python -m pytest tests\test_cutoff.py -v
.venv\Scripts\python -m pytest tests\test_cutoff.py -v | Out-File -Encoding utf8 ..\..\evidence\cutoff_test_output.txt
```

### 5. OpenAI call

From `codebase\backend` (one real call, uses your key):

```powershell
.venv\Scripts\python -m app.modules.assistant.verify_openai
```

See the logged calls (pgAdmin):

```sql
SELECT * FROM audit.model_usage;
```

A Windows variable named `OPENAI_API_KEY` overrides `codebase\.env`. If `echo $env:OPENAI_API_KEY`
shows a value you do not want used, run `Remove-Item Env:OPENAI_API_KEY` (this terminal only).

---

## Phase 2 — Customer Segmentation

From `codebase\backend`, in this order. Migration `010` must be applied first.

| Step | Command | Writes |
|---|---|---|
| 1. Prepare inputs | `.venv\Scripts\python -m app.modules.analytics.clustering` | screen only |
| 2. Compare group counts | `.venv\Scripts\python -m app.modules.analytics.choose_k` | `evidence\k_comparison.md` |
| 3. Count testable customers | `.venv\Scripts\python -m app.modules.analytics.group_sizes` | `evidence\group_sizes.md` |
| 4. Save the groups | `.venv\Scripts\python -m app.modules.analytics.save_clusters` | `segments` tables |
| 5. Name and describe | `.venv\Scripts\python -m app.modules.analytics.profiling` | `evidence\cluster_profiles.md` and `.csv` |

To see the results, start the API and the frontend ([Every phase](#every-phase)), then open http://localhost:3000/segments. The raw data is at http://localhost:8000/segments.

---

## Phase 3 · Campaign management

Run from the project root unless noted. `PY` is `codebase\backend\.venv\Scripts\python`.

```powershell
# 1. Apply the new tables (migrations 011 to 015)
codebase\backend\.venv\Scripts\python database\apply_migrations.py

# 2. Set DEMO_VIEWER_PASSWORD, DEMO_ANALYST_PASSWORD, DEMO_MANAGER_PASSWORD,
#    DEMO_APPROVER_PASSWORD in codebase\.env (8+ characters each), then create the users
cd codebase\backend
.venv\Scripts\python -m app.core.create_demo_users

# 3. Generate the Phase 3 evidence files (rolled back; saves nothing in the database)
.venv\Scripts\python -m app.modules.campaign_evidence

# 4. Run all tests (expected: 127 passed)
.venv\Scripts\python -m pytest -q
```

Campaigns page: start the API (`.venv\Scripts\python -m uvicorn app.main:app --port 8000`) and the frontend (`cd codebase\frontend; npm run dev`), then open http://localhost:3000/campaigns and sign in with a demo user.

---

## Phase 4 · Experiment engine

```powershell
# 1. Apply the new tables (migrations 016 and 017) from the project root
codebase\backend\.venv\Scripts\python database\apply_migrations.py

# 2. Generate the Phase 4 evidence files (everything is rolled back; nothing is saved)
cd codebase\backend
.venv\Scripts\python -m app.modules.experiment_evidence

# 3. Run all tests (expected: 175 passed)
.venv\Scripts\python -m pytest -q
```

Experiments page: start the API and the frontend as in Phase 3, then open http://localhost:3000/experiments. Sign in as the manager (approve a campaign on the Campaigns page first), create the plan, freeze it, then assign customers.

---

## Phase 5 · Response simulator

```powershell
# 1. Apply migration 018 from the project root
codebase\backend\.venv\Scripts\python database\apply_migrations.py

cd codebase\backend
# 2. Check the policy's measured numbers against the data
.venv\Scripts\python -m app.modules.simulation.calibrate
# 3. Create, approve, freeze and assign one experiment per testable group (SAVES data; safe to repeat)
.venv\Scripts\python -m app.modules.simulation.setup_experiments
# 4. Simulate the responses (SAVES events; running again adds none)
.venv\Scripts\python -m app.modules.simulation.runner
# 5. Generate the evidence files (reads only)
.venv\Scripts\python -m app.modules.simulation.simulation_evidence
# 6. Run all tests (expected: 206 passed)
.venv\Scripts\python -m pytest -q
```

---

## Phase 6 · Evaluation and decisions

```powershell
# 1. Apply migration 019 from the project root
codebase\backend\.venv\Scripts\python database\apply_migrations.py

cd codebase\backend
# 2. Generate the results table, decision report and validity checks (reads only)
.venv\Scripts\python -m app.modules.experiment.results_evidence
# 3. Run all tests (expected: 235 passed)
.venv\Scripts\python -m pytest -q
```

Results page: open http://localhost:3000/experiments, sign in as analyst, manager or approver and click **Evaluate at maturity**.
The buttons work once an experiment is frozen, assigned and health-checked (the manager freezes and assigns; run the checks on the same page). The page lists any experiment that is skipped and why.

---

## Phase 7 · Approval and delivery

Settings in `codebase/.env`: `LIVE_RECIPIENT_ALLOWLIST`, `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` (16 letters, from Google Account > App passwords) and `PUBLIC_BASE_URL`.

```powershell
# 1. Apply migrations 020 and 021 from the project root
codebase\backend\.venv\Scripts\python database\apply_migrations.py

cd codebase\backend
# 2. Register a person who has agreed (the address is typed in; it must be in the allowlist)
.venv\Scripts\python -m app.modules.delivery.register_recipient
# 3. Terminal A: the link pages only, never the main API
.venv\Scripts\python -m uvicorn app.public_main:app --port 8001
# 4. Terminal B, only when others must open the links: a public address for port 8001.
#    Put the printed https address in PUBLIC_BASE_URL (for your own computer use http://localhost:8001)
& "C:\Program Files (x86)\cloudflared\cloudflared.exe" tunnel --url http://localhost:8001
# 5. Terminal C: see what can be sent, ask for confirmation, send, and send anything still waiting
.venv\Scripts\python -m app.modules.delivery.live list
.venv\Scripts\python -m app.modules.delivery.live confirm <recipient_id>
.venv\Scripts\python -m app.modules.delivery.live send <campaign_id> <recipient_id>
.venv\Scripts\python -m app.modules.delivery.live run
# 6. Write the evidence (sends no email)
.venv\Scripts\python -m app.modules.delivery_evidence
# 7. Run all tests (expected: 270 passed)
.venv\Scripts\python -m pytest -q
```

Two-worker check (`python -m app.modules.delivery.concurrency_check`): it saves rows that cannot be deleted, so it runs only when `DATABASE_URL` points at a throw-away copy whose name ends in `test`.

---

## Phase 8 · AI marketing assistant

Needs `OPENAI_API_KEY` in `codebase/.env`. Optional: `MAX_MODEL_CALLS_PER_DAY` (default 200).

```powershell
cd codebase\backend
# 1. Check the key works
.venv\Scripts\python -m app.modules.assistant.verify_openai
# 2. Ask one question in the terminal (small cost)
.venv\Scripts\python -m app.modules.assistant.ask "Which sends are pending?"
# 3. The 20-question set: writes evidence/marketing_questions.md and evidence/model_usage.csv
#    (first save the verdicts: Experiments page > Evaluate at maturity)
.venv\Scripts\python -m app.modules.assistant.evaluate
# 4. Run all tests (expected: 297 passed)
.venv\Scripts\python -m pytest -q
```

Web page: start the API (port 8000) and `npm run dev` in `codebase/frontend`, then open http://localhost:3000/marketing-ai.

---

## Phase 9

```powershell
cd codebase\backend
# Save the verdicts (same as the "Evaluate at maturity" button)
.venv\Scripts\python -m app.modules.experiment.save_verdicts
# Linked trace of campaigns, experiments, sends and audit records: evidence/trace.jsonl
.venv\Scripts\python -m app.modules.trace_export
# 50,000 simulated outcomes, nothing saved: evidence/load_benchmark.md
.venv\Scripts\python -m app.modules.benchmark
# Routing on OpenAI and a local Ollama model: evidence/model_comparison.md
.venv\Scripts\python -m app.modules.assistant.compare_local llama3.2
# Cost ledger and projections: evidence/tool_cost_ledger.csv and cost_report.md
.venv\Scripts\python -m app.modules.cost_report
# All tests (expected: 324 passed)
.venv\Scripts\python -m pytest -q
```

Delivery status page: http://localhost:3000/delivery (sign in once on any page; the sidebar links to all pages).

**Rebuild the PDF report** (from the project root; needs Microsoft Edge and a `python` with `markdown`, `matplotlib` and `pymupdf`, such as the course repository's top-level `.venv`, not the backend environment). Edit `report/report.md`, then:

```powershell
python report\build_report.py "Your Team Name"    # writes approach_and_results.pdf
```

**Submission ZIP** (rebuild the PDF first, with the same name). The builder stops if a secret value, a recipient address or your email is in the files or in git history, if a deliverable is missing or if a link is broken:

```powershell
python report\build_report.py "Your Team Name"
codebase\backend\.venv\Scripts\python tools\build_submission.py "Your Team Name"    # writes dist\..._Submission.zip
```

Each phase gets its own section here when its first command is added.

## Keeping this file current

Add each new script or command under the phase that introduces it. Put it in [Every phase](#every-phase) only if it is used throughout.
