# Command Reference

All commands are for **PowerShell**, run from the project root (`MarketLaneCampaign/`) unless a block changes folder.
They call the project's own Python (`codebase\backend\.venv`), so no activation is needed.

## First-time setup (once per machine)

Needs Python 3.11, Node 20+, PostgreSQL 18 and Git.

```powershell
# 1. Create the database in pgAdmin:  CREATE DATABASE marketlane_db;

# 2. Configuration, then edit codebase\.env with your database password and keys
copy codebase\.env.example codebase\.env

# 3. Python environment
python -m venv codebase\backend\.venv
codebase\backend\.venv\Scripts\python -m pip install --default-timeout 90 -r codebase\backend\requirements.txt

# 4. Load the source data and create the schemas (a few minutes the first time)
codebase\backend\.venv\Scripts\python database\apply_migrations.py
```

In `DATABASE_URL`, write `@` in the password as `%40` and `#` as `%23`.
Do not run `copy` again if `codebase\.env` already exists: it overwrites your settings.

## Database

| Task | Command |
|---|---|
| Show applied and pending SQL files (changes nothing) | `codebase\backend\.venv\Scripts\python database\apply_migrations.py --status` |
| Apply new SQL files (applied ones are skipped) | `codebase\backend\.venv\Scripts\python database\apply_migrations.py` |
| Regenerate `evidence\data_audit.md` | `codebase\backend\.venv\Scripts\python database\audit\build_report.py` |

Never edit a SQL file under `database\source\` or `database\migrations\` after it has been applied. Add a new numbered file in `database\migrations\`.

## Run the application

API (stop with `Ctrl+C`):

```powershell
cd codebase\backend
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

- Health check: http://localhost:8000/health
- API docs: http://localhost:8000/docs

Frontend (second terminal; currently a placeholder page):

```powershell
cd codebase\frontend
npm install
npm run dev
```

- Page: http://localhost:3000

## Checks (pgAdmin Query Tool)

```sql
-- 24 source tables
SELECT count(*) FROM information_schema.tables
WHERE table_schema = 'source' AND table_type = 'BASE TABLE';

-- Source data is read-only: this must fail with an error
UPDATE source.customers SET city = city WHERE false;
```

## Git

```powershell
git status          # .env and .venv must not be listed
git add -A
git commit -m "Phase N activity M: what changed"
git push
```

## Keeping this file current

Add each new script or command here in the phase that introduces it.
