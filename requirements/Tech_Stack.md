# MarketLane Campaign Lab — Tech Stack

Solo build on Windows. Python 3.11, Node 24 and a **local PostgreSQL 18** are used. The data layer is **SQL only**: no CSV or SQLite is used by the application.

## Architecture

```
Next.js frontend  (Dashboard · Customers · Segments · Campaigns · Experiments · Marketing AI)
        │  HTTPS / REST (JSON)
        ▼
FastAPI application  (Authentication · Authorization/RBAC · Validation · Business rules · API routing)
   ├─ Analytics module   – data import, features, clustering, profiling
   ├─ Experiment module  – registration, allocation, statistics
   ├─ Simulation module  – customer responses, purchases, refunds
   └─ AI & delivery      – marketing Q&A, approval, provider integration
        │
        ▼
PostgreSQL 18 (application data + audit; original source data in schema `source`, read-only)
        │
        ▼
Background worker  (simulation jobs · dispatch jobs · LLM provider · messaging provider)
```

## Layer responsibilities

| Layer | Choice | Responsibility | Notes |
|---|---|---|---|
| Frontend | **Next.js** (App Router, TypeScript) | Screens, role-aware UI, labelled `SIMULATED` / `LIVE_TEST` modes | Never holds secrets; never the authority for permissions. Calls FastAPI only. |
| API | **FastAPI** (Python 3.11) + Pydantic v2 | Auth, RBAC, validation, routing, business rules | Backend-enforced roles; viewer cannot launch/approve (SC24). |
| Analytics | pandas, scikit-learn | Cutoff-safe features, clustering, profiling | Seeded, versioned (`feature_version`, `cluster_model_version`). |
| Statistics | NumPy, SciPy, statsmodels | Two-proportion/permutation/bootstrap tests, SRM, Holm/BH correction | Method registered before outcomes. |
| Simulator | NumPy (seeded, hash-derived draws) | `p(outcome \| customer, treatment, context)` | Order-independent seeds (draw derived from a hash of seed, run, customer and event; see `reference/SIMULATOR_SPEC.md`). |
| Database | **PostgreSQL 18** (local) via SQLAlchemy 2 + psycopg 3 | Runtime state, audit, idempotency, queues, reservations | Separate schemas per concern; schema `source` is read-only, enforced by triggers (`002_source_read_only.sql`). |
| Migrations | Plain SQL files in `database/` + `database/apply_migrations.py` | Reproducible schema and data load | The runner applies every file once and skips files already applied (tracked in `public.schema_migrations`). No Alembic. |
| Worker | Python process, **Postgres-backed job table** (`FOR UPDATE SKIP LOCKED`) | Simulation jobs, dispatch jobs, retries | No Redis/Celery: one less moving part; gives SC06/SC19 idempotency from DB constraints. |
| LLM | **OpenAI API** (key from server `.env`) | Question intent routing, answer wording, style tags | Retrieval is deterministic parameterised SQL; no LLM-generated writes. Every call logged to `model_usage`. |
| Messaging | **TBD (spike in Phase 1–2)**: candidate Resend (email) | Real sends to opted-in classmates | Provider accepted ≠ delivered ≠ read. |
| Hosted data/auth | **TBD**: local Postgres is not "hosted" | Rubric requires durable hosted data/auth as a live capability | Candidates: Supabase or Neon free tier. Open decision. |
| Auth | JWT issued by FastAPI; roles stored in DB | viewer · analyst · manager · approver | Secrets server-side only. |
| Data audit | SQL in `database/audit/` + `build_report.py` | Reproducible `evidence/data_audit.md` | Read-only connection. |
| Testing | pytest, httpx, Playwright (optional) | Unit, API, scenario SC01–SC24 harness | |
| Tooling | VS Code, Git/GitHub, ruff, mypy (optional) | Regular check-ins | |

## PostgreSQL schemas

| Schema | Contents |
|---|---|
| `source` | Read-only import of the 24 student-pack tables (never modified) |
| `features` | `customer_features_<version>` tables, dictionary, build metadata |
| `segments` | cluster runs, assignments, profiles, hypotheses |
| `campaign` | campaigns, audiences, variants, offers snapshots, approvals, exclusion reasons |
| `experiment` | frozen plans, assignments, SRM/peeking logs, decisions |
| `sim` | simulation runs, policy versions, events (`mode = SIMULATED`) |
| `delivery` | logical sends, provider attempts, callbacks, recipient registry, reservations (`mode = LIVE_TEST`) |
| `audit` | trace log, authorization denials, cost and model ledgers |

## Conventions
- **Clocks:** `SIMULATED` uses the business clock (experiment start 2026-01-05 10:00 Asia/Kolkata); `LIVE_TEST` stores real server/provider timestamps. Every event row carries `mode`.
- **Cutoff:** features use data strictly before 2026-01-01 00:00 Asia/Kolkata.
- **IDs:** `trace_id` on every request/job; `idempotency_key` on every send and event.
- **Secrets:** only in `codebase/.env` (git-ignored). `.env.example` has placeholders.
- **Python deps:** `requirements.txt` (pinned) for the backend. Node: `package.json` + lockfile once `npm install` is run.

## Run locally (summary)
See `codebase/README.md` for the step-by-step.

## Open decisions
1. Hosted data/auth provider (Supabase vs Neon vs documented alternative).
2. Messaging provider/channel (Resend email suggested).
3. OpenAI model name and spend ceiling (INR 500 suggested).
