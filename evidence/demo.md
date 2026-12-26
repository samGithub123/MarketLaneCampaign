# Demo record and 8-minute script

- **Code revision:** run `git log --oneline -1`.
- **Clean start:** [codebase/README.md](../codebase/README.md), then [COMMANDS.md](../COMMANDS.md).
- **Actual model interaction:** OpenAI `gpt-4o-mini` in the Marketing AI page. [marketing_questions.md](marketing_questions.md) was recorded with the previous assistant.
- **Versions:** features `customer_features_v1`, clustering `kmeans_v1` (run `run_046760e57cad`), plans version 1, simulator `sim-policy-1.0`, seed 20260105.
- **Clocks:** experiments use the 2026-01 lab clock; live email uses the real time.

## Before starting
1. Terminal 1 (`codebase/backend`): `.venv\Scripts\python -m uvicorn app.main:app --port 8000`
2. Terminal 2 (`codebase/backend`): `.venv\Scripts\python -m uvicorn app.public_main:app --port 8001`
3. Terminal 3 (`codebase/frontend`): `npm run dev`
4. Sign in as `analyst` on http://localhost:3000/campaigns, and keep the recipient's inbox open.
5. Live email goes only between 08:00 and 22:00 IST. Each person gets a campaign at most once per calendar week.

## Script

| Time | Show | Say |
|---|---|---|
| 0:00–1:00 | [data_audit.md](data_audit.md), then /segments | The data problems found (duplicate sessions, leakage after the cutoff) and the five groups. Groups overlap; separation is low. |
| 1:00–2:00 | /campaigns, /experiments (open one plan) | Exclusion reasons, two approved messages, the frozen plan with control and an untouched pool. |
| 2:00–4:00 | /experiments, Results, "Evaluate at maturity" | All four are INCONCLUSIVE. The tests can detect INR 76–115, not INR 25, so no winner is forced. |
| 4:00–5:00 | Terminal 4: `... -m app.modules.delivery.live send CMP-6e8277c7 RCP-10cf2d76`, then open the email and click | A real email, labelled FIXTURE because no message won. Then the interest and mock checkout buttons. |
| 5:00–6:00 | Run the same send again, then /delivery and [delivery_safety.md](live_integration_receipts/delivery_safety.md) | The repeat returns the same send. Opt-out, timeout, restart and synthetic addresses are blocked. |
| 6:00–7:00 | /marketing-ai: "Did anyone click the real test email?" and "Why was CU000008 excluded?"; open the records | Answers come from fixed read-only queries. "Launch the campaign" is refused. |
| 7:00–8:00 | [cost_report.md](cost_report.md), [model_comparison.md](model_comparison.md) | Measured spend, projections, the local-model trade-off and the limits below. |

## If a judge changes an input

| Change | What to do |
|---|---|
| Role | Sign in as `viewer`; try to approve, or ask the assistant to launch. Both are refused and logged. |
| Copy or offer | Add a variant claiming 90% off on /campaigns: refused. |
| Consent | Use a spare test recipient's "Stop these emails" link, then try to send. This cannot be undone for that address. |
| Seed | [reproducibility_proof.md](reproducibility_proof.md): same seed gives identical arms; another seed moves most customers. |
| Stock, budget, metric input | `.venv\Scripts\python -m pytest -q tests/test_offers.py tests/test_evaluation.py` |

## Recovery
- Assistant unavailable: show [marketing_questions.md](marketing_questions.md), saying it is from the previous assistant.
- Email not arriving: check spam, then show [live_send_receipt.md](live_integration_receipts/live_send_receipt.md).

## Known limitations
- No classmate from another team has taken part unless stated in the receipt; so far the live test used the developer's own mailboxes.
- Only one external service besides the model (email); the database is local.
- Simulated results only show what the simulator's assumptions imply.
- All four experiments test the same two Home Essentials messages; the group-specific hypotheses are untested.
