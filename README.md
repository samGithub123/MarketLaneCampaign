# MarketLane Campaign Lab

A campaign decision tool for a fictional Indian online store (IITM Agentic AI capstone, Project 2). It helps a marketing team decide **whom to contact, what to say, which experiment result to trust, and when it is safe and profitable to scale**. Concluding "not enough evidence" is a valid outcome.

```
profile customers → cluster → plan A/B/control test → simulate responses → decide
   → approve → deliver to opted-in classmates → ask questions about what happened
```

## Stack
Next.js · FastAPI · PostgreSQL 18 · background worker · OpenAI. Details: [requirements/Tech_Stack.md](requirements/Tech_Stack.md).

## Phases

| # | Phase | Status |
|---|---|---|
| 1 | [Data understanding and preparation](requirements/phases/Phase1_Data_Understanding_Preparation.md) | In progress |
| 2 | [Customer segmentation](requirements/phases/Phase2_Customer_Segmentation.md) | Done |
| 3 | [Campaign management](requirements/phases/Phase3_Campaign_Management.md) | Done |
| 4 | [Experiment engine](requirements/phases/Phase4_Experiment_Engine.md) | Done |
| 5 | [Response simulator](requirements/phases/Phase5_Response_Simulator.md) | Done |
| 6 | [Evaluation and decision engine](requirements/phases/Phase6_Evaluation_Decision_Engine.md) | Done |
| 7 | [Approval and delivery](requirements/phases/Phase7_Approval_Delivery.md) | In progress |
| 8 | [AI marketing assistant](requirements/phases/Phase8_AI_Marketing_Assistant.md) | Done |
| 9 | [Hardening and submission](requirements/phases/Phase9_Hardening_Submission.md) | In progress |

## Folders

| Folder | Purpose |
|---|---|
| [requirements/](requirements/) | Full requirements, tech stack, phase task files |
| [database/](database/) | All SQL: source tables and seed data, numbered migrations, `apply_migrations.py`, data audit queries (`audit/`) |
| [codebase/](codebase/) | Application: backend API, simulator, web frontend |
| [reference/](reference/) | Read-only guides, rules, edge-case scenarios, evidence templates |
| [evidence/](evidence/) | [Data audit](evidence/data_audit.md), [ER diagram](evidence/er_diagram.md), [customer groups](evidence/cluster_profiles.md), [scenario results](evidence/scenario_results.csv), [eligibility report](evidence/eligibility_report.md), [approval record](evidence/approval_record.md), [authorization deny log](evidence/authorization_deny_log.md), [frozen plan](evidence/frozen_experiment_plan.md), [assignment manifest](evidence/assignment_manifest.md), [re-run proof](evidence/reproducibility_proof.md), [experiment diagnostics](evidence/experiment_diagnostics.md), [simulation policy](evidence/simulation_policy.md), [simulation runs](evidence/simulation_runs.md), [simulator behaviour](evidence/simulation_behaviour.md), [sensitivity](evidence/simulation_sensitivity.md), [experiment results](evidence/experiment_results.csv), [decision report](evidence/decision_report.md), [validity checks](evidence/validity_checks.md), [live email receipt](evidence/live_integration_receipts/live_send_receipt.md), [delivery safety](evidence/live_integration_receipts/delivery_safety.md), [two-worker check](evidence/live_integration_receipts/concurrency_check.md), [marketing questions](evidence/marketing_questions.md), [model usage](evidence/model_usage.csv), [cost report](evidence/cost_report.md), [load benchmark](evidence/load_benchmark.md), [model comparison](evidence/model_comparison.md), [trace](evidence/trace.jsonl), [experiment plan](evidence/experiment_plan.md), [demo script](evidence/demo.md) |

## Get started
1. Read [requirements/Project_Requirements.md](requirements/Project_Requirements.md).
2. Set up the environment: [codebase/README.md](codebase/README.md). All run commands: [COMMANDS.md](COMMANDS.md).
3. Build phase by phase, starting with [requirements/phases/README.md](requirements/phases/README.md).

## Rules
- Data is SQL only (no CSV). The `source` schema is read-only.
- Features use only data before 2026-01-01 00:00 Asia/Kolkata; `UNKNOWN_ASOF` stays unknown.
- `SIMULATED` and `LIVE_TEST` are never mixed in statistics or reporting.
- No secrets or real recipient endpoints in git. Use `codebase/.env` (ignored).

## Landing Page
<img width="1892" height="957" alt="image" src="https://github.com/user-attachments/assets/8e3f86d8-c2bd-4461-b82c-70ebd9ecfb2e" />

