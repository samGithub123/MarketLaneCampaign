# Codebase

The MarketLane Campaign Lab application. Stack: [`../requirements/Tech_Stack.md`](../requirements/Tech_Stack.md).

```
codebase/
  backend/    FastAPI app (app/core, db, routers, modules/*), tests/
  worker/     not built: sends run from a command
  simulator/  response simulator package
  frontend/   Next.js app (pages in src/app, shared sidebar and sign-in in src/components)
  .env.example
```
All SQL (source data, migrations and audit queries) is in [`../database/`](../database/). Run commands: [`../COMMANDS.md`](../COMMANDS.md).

**Built so far:** `GET /health` (API and database connectivity); customer segmentation (`app/modules/analytics/`), `GET /segments` (sign-in required) and the Segments page at `/segments`; consent, suppression, frequency-cap and quiet-hours checks (`app/modules/eligibility.py`); offer, stock, copy and budget checks (`offers.py`); campaigns, variants and approval (`campaign_flow.py`, `/campaigns` routes); sign-in with four roles (`/auth/login`); and the Campaigns page at `/campaigns`; pre-registered experiment plans, seeded within-group assignment and health checks (`app/modules/experiment/`, `/experiments` routes) and the Experiments page at `/experiments`; a repeatable response simulator (`simulator/marketlane_sim/`, `app/modules/simulation/`); outcome metrics, statistics, saved verdicts and rollout eligibility (`app/modules/experiment/`); a test-recipient registry, safe dispatcher, Gmail sending and signed recipient links (`app/modules/delivery/`, with the link pages served by `app/public_main.py`); and the read-only Marketing AI (`app/modules/assistant/`, `POST /assistant/ask`, page at `/marketing-ai`).

## Prerequisites
Python 3.11, Node 20+, local PostgreSQL 18. All commands are for PowerShell.

## 1. Database
Create the database once (pgAdmin or `psql`): `CREATE DATABASE marketlane_db;`
The user name and password go in `DATABASE_URL` inside `codebase/.env` (never in code or git).

## 2. Configuration
```powershell
copy .env.example .env      # run in codebase/; set DATABASE_URL, JWT_SECRET and the four DEMO_ passwords
```

## 3. Backend environment
```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.lock.txt   # exact versions; requirements.txt lists the direct ones
```

## 4. Load the database
From the project root (`MarketLaneCampaign/`):
```powershell
codebase\backend\.venv\Scripts\python database\apply_migrations.py            # apply pending SQL files
codebase\backend\.venv\Scripts\python database\apply_migrations.py --status   # show applied / pending
```
The runner applies `database/source/` (tables, then seed data) and `database/migrations/` in order and skips files already applied. Schema `source` is read-only: triggers reject every insert, update, delete and truncate. The first run loads about 426,000 rows and can take a few minutes.

## 5. Build the lab state
A new database has the source data but no groups, users or experiments. From `codebase/backend`, in this order:
```powershell
.venv\Scripts\python -m app.core.create_demo_users                  # viewer, analyst, manager, approver
.venv\Scripts\python -m app.modules.analytics.save_clusters         # the five customer groups
.venv\Scripts\python -m app.modules.simulation.setup_experiments    # four approved, frozen, assigned experiments
.venv\Scripts\python -m app.modules.simulation.runner               # simulated responses
.venv\Scripts\python -m app.modules.experiment.save_verdicts        # verdicts
.venv\Scripts\python -m pytest -q                                   # expected: 319 passed
```
The setup script reuses the recorded campaign IDs, so arms, outcomes and verdicts match `evidence/`.
The live test recipients and the sends made to them are not recreated: they are private to the original database.

## 6. Run
```powershell
cd backend
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000     # http://localhost:8000/docs

cd ..\frontend
npm install
npm run dev                                                           # http://localhost:3000
```

## In VS Code
Open the `MarketLaneCampaign` folder. **Terminal → Run Task** has install, apply-migrations and status tasks; **Run and Debug** starts the API and the frontend.
