"""Health checks on an experiment: split ratio (SRM), sample size, early peeking and identical messages.

Every check is written to experiment.diagnostics, and decision_gate() combines them into one answer to
"may a winner be called yet?". A tiny group, a lopsided split, an early look or two identical messages
all say no. SC08, SC09 and SC22.
"""
# Turns details into text for the database
import json

# Chi-square distribution, used for the split-ratio test
from scipy.stats import chi2
# text() marks a string as SQL
from sqlalchemy import text

# The sample-size rule shared with Phase 2
from app.modules.analytics.group_sizes import detectable_difference
# The refusal type
from app.modules.campaign_flow import FlowError
# The assignment readers and the plan helpers
from app.modules.experiment.assign import stored_assignments
from app.modules.experiment.plans import ARMS, get_plan


def srm_check(counts: dict, split: dict, cutoff: float) -> dict:
    """Sample-ratio mismatch: is the split we see plausible for the split we planned?

    Chi-square goodness of fit. A p-value below the cutoff means this split would be very unlikely by chance,
    so something (a bug, a filter, a dropped group) distorted it and the comparison cannot be trusted.
    """
    total = sum(counts.get(arm, 0) for arm in ARMS)
    # Arms with a planned share of 0 cannot be tested and are skipped
    used = [arm for arm in ARMS if split[arm] > 0]
    # Nothing to test with no customers
    if total == 0:
        return {"status": "FLAGGED", "p_value": None, "reason": "NO_CUSTOMERS", "observed": counts, "expected": {}}
    expected = {arm: split[arm] * total for arm in used}
    # Sum over arms of (observed - expected)^2 / expected
    statistic = sum((counts.get(arm, 0) - expected[arm]) ** 2 / expected[arm] for arm in used)
    # Probability of a gap at least this big by chance (degrees of freedom = arms - 1)
    p_value = float(chi2.sf(statistic, len(used) - 1))
    return {"status": "FLAGGED" if p_value < cutoff else "OK", "p_value": round(p_value, 6), "statistic": round(statistic, 3),
            "cutoff": cutoff, "observed": {arm: counts.get(arm, 0) for arm in ARMS},
            "expected": {arm: round(expected[arm], 1) for arm in used}}


def power_check(counts: dict, min_n: int) -> dict:
    """Is each compared arm big enough? Fewer than the planned minimum means INSUFFICIENT_EVIDENCE, not a forced winner."""
    # The smallest of the three compared arms (the rollout pool is not compared)
    smallest = min(counts.get(arm, 0) for arm in ("A", "B", "CONTROL"))
    # The smallest purchase-rate gap a test this size could usually find, in percentage points
    detectable = detectable_difference(smallest)
    return {"status": "OK" if smallest >= min_n else "FLAGGED", "smallest_arm": smallest, "min_n_per_arm": min_n,
            "detectable_points": None if smallest == 0 else detectable,
            "result": "TESTABLE" if smallest >= min_n else "INSUFFICIENT_EVIDENCE"}


def message_content(conn, snapshot_id: str):
    # The wording and offer of one frozen message, without its label
    return tuple(conn.execute(text("SELECT offer_id, channel, language, COALESCE(subject, ''), body "
                                   "FROM campaign.message_snapshots WHERE snapshot_id = :s"), {"s": snapshot_id}).one())


def identical_check(conn, plan: dict) -> dict:
    """Are messages A and B the same apart from their label? Then any difference between them is just chance."""
    shots = {v["label"]: v["snapshot_id"] for v in plan["bundle"]["variants"]}
    # With fewer than two variants there is nothing to compare
    if "A" not in shots or "B" not in shots:
        return {"status": "OK", "identical": False, "reason": "FEWER_THAN_TWO_VARIANTS"}
    same = message_content(conn, shots["A"]) == message_content(conn, shots["B"])
    return {"status": "FLAGGED" if same else "OK", "identical": same}


def record(conn, plan: dict, kind: str, status: str, details: dict, trace_id: str, user: dict | None = None) -> None:
    # Write one row to the permanent log
    conn.execute(text("INSERT INTO experiment.diagnostics (experiment_id, experiment_version, kind, status, details, checked_by, trace_id) "
                      "VALUES (:e, :v, :k, :s, CAST(:d AS jsonb), :by, :t)"),
                 {"e": plan["experiment_id"], "v": plan["version"], "k": kind, "s": status, "d": json.dumps(details, default=str),
                  "by": user["user_id"] if user else None, "t": trace_id})


def arm_counts(conn, plan: dict) -> dict:
    """Customers per arm as saved. Refuses if nobody has been assigned yet."""
    saved = stored_assignments(conn, plan["experiment_id"], plan["version"])
    if not saved:
        raise FlowError(409, "Assign customers before running diagnostics", ["NOT_ASSIGNED"])
    return {arm: sum(1 for a in saved.values() if a == arm) for arm in ARMS}


def run_diagnostics(conn, experiment_id: str, version: int, trace_id: str, user: dict | None = None, observed: dict | None = None) -> dict:
    """Run and record the split-ratio, sample-size and identical-message checks.

    `observed` lets later phases test the counts that actually reached analysis (for example after dropouts);
    by default the saved assignment counts are used.
    """
    plan = get_plan(conn, experiment_id, version)
    if plan is None:
        raise FlowError(404, "No such plan", ["UNKNOWN_PLAN"])
    counts = observed or arm_counts(conn, plan)
    results = {"SRM": srm_check(counts, plan["split"], float(plan["srm_p_cutoff"])),
               "POWER": power_check(counts, plan["min_n_per_arm"]),
               "IDENTICAL_VARIANTS": identical_check(conn, plan)}
    # Keep every result in the permanent log
    for kind, found in results.items():
        record(conn, plan, kind, found["status"], found, trace_id, user)
    return results


def peek(conn, experiment_id: str, version: int, at, user: dict, trace_id: str) -> dict:
    """Record a look at the results at business time `at`. Before the planned analysis time it is INTERIM and cannot call a winner."""
    plan = get_plan(conn, experiment_id, version)
    if plan is None:
        raise FlowError(404, "No such plan", ["UNKNOWN_PLAN"])
    # There is nothing to look at until customers are assigned
    arm_counts(conn, plan)
    # The one fixed look is at the analysis time (start + maturity window); anything earlier is interim
    final = at >= plan["analysis_at"]
    found = {"at": str(at), "analysis_at": str(plan["analysis_at"]), "winner_allowed": final,
             "note": "Final look at maturity." if final else "Interim look: results are labelled interim and cannot call a winner."}
    record(conn, plan, "PEEK", "FINAL" if final else "INTERIM", found, trace_id, user)
    return found


def peek_count(conn, experiment_id: str, version: int) -> int:
    # How many interim looks have been logged for this plan
    return conn.execute(text("SELECT count(*) FROM experiment.diagnostics WHERE experiment_id = :e AND experiment_version = :v "
                             "AND kind = 'PEEK' AND status = 'INTERIM'"), {"e": experiment_id, "v": version}).scalar_one()


def decision_gate(conn, experiment_id: str, version: int, at, observed: dict | None = None) -> dict:
    """May a winner be called at business time `at`? Returns the answer and every reason it is no. Nothing is recorded."""
    plan = get_plan(conn, experiment_id, version)
    if plan is None:
        raise FlowError(404, "No such plan", ["UNKNOWN_PLAN"])
    counts = observed or arm_counts(conn, plan)
    blockers = []
    # Not mature yet: only one fixed look is allowed to decide (SC22)
    if at < plan["analysis_at"]:
        blockers.append("NOT_MATURE")
    # A distorted split means the arms are not comparable (SC22)
    if srm_check(counts, plan["split"], float(plan["srm_p_cutoff"]))["status"] == "FLAGGED":
        blockers.append("SAMPLE_RATIO_MISMATCH")
    # Too few customers per arm: declare insufficient evidence instead of forcing a winner (SC08)
    if power_check(counts, plan["min_n_per_arm"])["status"] == "FLAGGED":
        blockers.append("INSUFFICIENT_EVIDENCE")
    # Two identical messages cannot have a winner (SC09)
    if identical_check(conn, plan)["status"] == "FLAGGED":
        blockers.append("IDENTICAL_VARIANTS")
    return {"winner_allowed": not blockers, "blockers": blockers}
