"""Save verdicts, read them back, and work out who a supported rollout could reach.

Saving is repeatable: the same outcomes looked at for the same business time give the same IDs, so nothing is
stored twice. Every save also logs a look at the results (interim or final) in the diagnostics log.
"""
# Builds stable IDs
import hashlib
# Turns dictionaries into text for the database
import json

# text() marks a string as SQL
from sqlalchemy import text

# The refusal type
from app.modules.campaign_flow import FlowError
# Consent, suppression, ticket and frequency checks
from app.modules.eligibility import eligibility_many
# Offer and stock check
from app.modules import offers
# Statistics, the look log and the plan reader
from app.modules.experiment import diagnostics, evaluation
from app.modules.experiment.plans import get_plan


def evaluate_and_save(conn, user: dict, trace_id: str, at=None, only=None) -> list:
    """Evaluate every experiment with outcomes (or just those in `only`), save the verdicts and return them."""
    found = evaluation.evaluate_all(conn, at, only)
    if not found:
        raise FlowError(409, "There are no simulated outcomes to evaluate yet", ["NO_OUTCOMES"])
    # One ID for this set of outcomes at this business time
    key = "|".join(sorted(f"{e['run_id']}@{e['as_of'].isoformat()}" for e in found))
    evaluation_id = "EVAL-" + hashlib.sha256(key.encode()).hexdigest()[:12]
    for item in found:
        item["evaluation_id"] = evaluation_id
        item["decision_id"] = f"DEC-{evaluation_id[5:]}-{item['experiment_id']}"
        # Already saved by an earlier, identical evaluation
        if conn.execute(text("SELECT count(*) FROM experiment.decisions WHERE decision_id = :d"), {"d": item["decision_id"]}).scalar_one():
            continue
        # Record that somebody looked, and whether the look was early (SC22)
        diagnostics.peek(conn, item["experiment_id"], item["version"], item["as_of"], user, trace_id)
        conn.execute(text(
            "INSERT INTO experiment.decisions (decision_id, evaluation_id, experiment_id, experiment_version, cluster_id, status, rationale, "
            "numerical_leader, supported_winner, mature, mode, as_of, run_id, family_size, blockers, arms, decided_by, trace_id) VALUES "
            "(:d, :ev, :e, :v, :c, :s, :why, :lead, :win, :mature, :mode, :at, :run, :family, :blockers, CAST(:arms AS jsonb), :by, :t)"),
            {"d": item["decision_id"], "ev": evaluation_id, "e": item["experiment_id"], "v": item["version"], "c": item["cluster_id"],
             "s": item["status"], "why": item["rationale"], "lead": item["numerical_leader"], "win": item["supported_winner"],
             "mature": item["mature"], "mode": item["mode"], "at": item["as_of"], "run": item["run_id"], "family": item["family_size"],
             "blockers": item["blockers"], "arms": json.dumps(item["arms"]), "by": user["user_id"], "t": trace_id})
        for result in item["comparisons"]:
            conn.execute(text("INSERT INTO experiment.results (decision_id, arm, verdict, comparison) "
                              "VALUES (:d, :arm, :v, CAST(:c AS jsonb))"),
                         {"d": item["decision_id"], "arm": result["arm"], "v": result["verdict"], "c": json.dumps(result)})
    return latest_decisions(conn)


def latest_decisions(conn) -> list:
    """The newest verdict for each experiment, with its comparisons and campaign name."""
    rows = conn.execute(text(
        "SELECT DISTINCT ON (d.experiment_id) d.*, c.name AS campaign FROM experiment.decisions d "
        "JOIN experiment.plans p ON p.experiment_id = d.experiment_id AND p.version = d.experiment_version "
        "JOIN campaign.campaigns c ON c.campaign_id = p.campaign_id "
        # A final (mature) verdict is never hidden by a later interim look
        "ORDER BY d.experiment_id, d.mature DESC, d.created_at DESC, d.as_of DESC")).mappings().all()
    decisions = [dict(row) for row in rows]
    for decision in decisions:
        decision["comparisons"] = list(conn.execute(text("SELECT comparison FROM experiment.results WHERE decision_id = :d ORDER BY arm"),
                                                    {"d": decision["decision_id"]}).scalars())
    return decisions


def rollout_candidates(conn, experiment_id: str, at=None) -> dict:
    """Who in the untouched pool could receive the winning message. Only after a SCALE verdict. Nothing is sent."""
    decision = next((d for d in latest_decisions(conn) if d["experiment_id"] == experiment_id), None)
    if decision is None:
        raise FlowError(409, "Evaluate the experiment first", ["NO_DECISION"])
    if decision["status"] != "SCALE":
        raise FlowError(409, f"No rollout: the verdict is {decision['status']}", ["NOT_SUPPORTED"])
    plan = get_plan(conn, experiment_id, decision["experiment_version"])
    when = at or decision["as_of"]
    # Only the pool: tested customers (A, B, CONTROL) are never re-sent, and the control holdout stays protected.
    # Anyone who already has a simulated or reserved message from this experiment is left out too.
    pool = list(conn.execute(text(
        "SELECT a.customer_id FROM experiment.assignments a WHERE a.experiment_id = :e AND a.experiment_version = :v AND a.arm = 'POOL' "
        "AND NOT EXISTS (SELECT 1 FROM sim.events s WHERE s.assignment_id = a.assignment_id AND s.event_type = 'SENT') "
        "ORDER BY a.customer_id"), {"e": experiment_id, "v": decision["experiment_version"]}).scalars())
    # Consent, suppression, tickets and frequency are checked again at rollout time, not remembered from the test
    answers = eligibility_many(pool, plan["bundle"]["channel"], when, plan["bundle"]["mode"], conn)
    eligible = [c for c in pool if answers[c].allowed]
    # The winning offer must still be valid and in stock
    offer_id = next(v["offer_id"] for v in plan["bundle"]["variants"] if v["label"] == decision["supported_winner"])
    offer = offers.check_offer(offer_id, when, until=when, conn=conn)
    return {"experiment_id": experiment_id, "variant": decision["supported_winner"], "offer_id": offer_id, "as_of": str(when),
            "pool": len(pool), "eligible": len(eligible) if offer.ok else 0, "held_back": len(pool) - len(eligible),
            "offer_ok": offer.ok, "offer_reasons": list(offer.reasons), "customers": eligible if offer.ok else []}
