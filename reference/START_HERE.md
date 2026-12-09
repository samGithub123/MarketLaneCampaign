# MarketLane — Customer Campaign Experimentation Challenge

Build a working ecommerce marketing product: customer profiles -> meaningful
clusters -> campaign hypotheses -> randomized experiments -> simulated response ->
measured decision -> approved rollout -> live classmate demonstration.
An internal marketing user must also be able to ask questions about sends and results.

Read `MarketLane_Campaign_Project_Brief.pdf` first. It is the assessment contract.

## The data
We reused the existing **5,200-customer MarketLane** raw CSVs, not the separate older
1,200-customer workbook population. Source notebooks, fitted models and clustering
outputs are excluded. The source was frozen at **1 January 2026, 00:00 Asia/Kolkata**;
future actual outcomes were removed or masked. New campaign records are synthetic.

- 24 linked tables / 426,210 rows, in SQLite and CSV.
- 48,680 source orders, 104,246 order lines and 149,218 session-export rows.
- Preferences, channel consent, suppression, offers, stock and unit economics.
- 3,600 simulated historical message attempts and observed response/purchase events.
- 24 scenario specifications; 16 example customer profile cards; a 50-customer starter DB.

## Pack map
| Location | What it provides |
|---|---|
| `MarketLane_Campaign_Project_Brief.pdf` | Client, task, approach, edge cases, hand-in and rubric |
| `PROJECT_BRIEF.md` | Editable text version of the same brief |
| `DATA_GUIDE.md` | Grain, joins, clock, transformations, economics and evidence boundaries |
| `SIMULATOR_SPEC.md` | Contract and quality checks for the simulator YOU must build |
| `EXPERIMENT_GUIDE.md` | Assignment, control, sample size, uncertainty and scaling rules |
| `LIVE_DEMO_GUIDE.md` | Classmate registration, real sends and separation from simulated metrics |
| `TOOL_AND_COST_GUIDE.md` | Provider choices, measured usage and cost benchmark |
| `EDGE_CASES.md` / `scenarios/` | 24 cases and expected behaviours |
| `RUBRIC.md` / `SUBMISSION_CHECKLIST.md` | Five criteria / 25 marks and required deliverables |
| `data/marketlane_campaigns.db` | Ready-to-query operational inputs |
| `data/csv/`, `data/schema.sql`, `data/schema_and_seed.sql` | Same tables, empty schema and full reconstruction |
| `data/data_dictionary.csv`, `data/dataset_manifest.json` | Column meanings, types, counts and version |
| `data/source_provenance.json`, `SOURCE_PROVENANCE.md` | Exact reused source and transformations |
| `data/preview/` | Small profile and metric examples, not a solved segmentation |
| `documents/` | Approved fictional operating/measurement/simulator rules |
| `scripts/` | Input validation, regeneration, scenario patching and sampling primitive |
| `starter/` | Interface/configuration suggestions, not the completed application |
| `templates/` | Product, architecture, report, experiment and evidence templates |

## Small starter dataset
`data/preview/marketlane_50_customer_sample.db` is a relational 50-customer subset
for quick UI/SQL/simulator checks. It preserves required dimensions and linked
history. It is too small to establish reliable per-cluster A/B wins; use the full
dataset for the main project and report when even that population is underpowered.

## First steps (Python 3.10+)
Bundled utilities use the Python standard library. From this folder:
```bash
python scripts/inspect_data.py
python scripts/validate_data.py
python scripts/sampling_primitive.py --seed 73
python scripts/apply_scenario.py --base data/marketlane_campaigns.db --scenario scenarios/SC03.json --output runtime/sc03.db
```
The sampling primitive only draws a reproducible Bernoulli outcome from a supplied
probability. It does NOT implement customer-response behaviour for you.
To recreate data from the supplied cutoff-safe base CSVs in a new directory:
```bash
python scripts/generate_campaign_data.py --base-csv data/csv --output runtime/regenerated --seed 73
```
To reconstruct the database without any third-party packages:
```bash
python -c "import sqlite3,pathlib; c=sqlite3.connect('reconstructed.db'); c.executescript(pathlib.Path('data/schema_and_seed.sql').read_text()); c.close()"
```
Do not overwrite application runtime data. Build separate tables for segments,
experiments, assignments, approvals, send jobs, callbacks and new purchase outcomes.

## Students submit
`approach_and_results.pdf`, `product.md`, `architecture.md`, the runnable `codebase/`,
and `evidence/`. Templates do not replace completed project work. All five scoring
criteria receive 1–5 marks, including Real-World Tools & Cost Efficiency.

Live demonstration means real messages to verified, opted-in classmates. It does
not mean broadcasting synthetic addresses. No live messages have been sent by this
pack and no real purchases, payment or commercial offers are required.
