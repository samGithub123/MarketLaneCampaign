"""Which experiments are ready to be simulated and evaluated.

An experiment is ready only when its plan is frozen, its customers are assigned and its health checks have been
run. The others are skipped, each with the reasons, so the page can tell people what is still waiting.
"""
# text() marks a string as SQL
from sqlalchemy import text

# The three health checks that run_diagnostics records (a FLAGGED result still counts as done)
CHECKS = ("SRM", "POWER", "IDENTICAL_VARIANTS")

# What each reason means and who can fix it
EXPLANATIONS = {
    "NOT_FROZEN": "the plan is not frozen yet (a manager must freeze it)",
    "NOT_ASSIGNED": "customers are not assigned yet (a manager must assign them)",
    "HEALTH_CHECK_MISSING": "the health checks have not been run (an analyst, manager or approver can run them)",
}


def check(conn) -> list[dict]:
    """One answer per experiment: ready or not, with the reasons and a sentence that says what is missing."""
    # The newest plan of each experiment, with its campaign name
    newest = conn.execute(text(
        "SELECT DISTINCT ON (p.experiment_id) p.experiment_id, p.version, p.status, c.name AS campaign "
        "FROM experiment.plans p JOIN campaign.campaigns c USING (campaign_id) "
        "ORDER BY p.experiment_id, p.version DESC")).mappings().all()
    # The newest version that has customers assigned (an earlier version may be the one that counts)
    assigned = dict(conn.execute(text(
        "SELECT experiment_id, max(experiment_version) FROM experiment.assignments GROUP BY experiment_id")).all())
    answers = []
    for row in newest:
        version = assigned.get(row["experiment_id"])
        reasons = []
        if version is None:
            # Nothing assigned: say what comes first
            version = row["version"]
            reasons.append("NOT_FROZEN" if row["status"] != "FROZEN" else "NOT_ASSIGNED")
        else:
            status = conn.execute(text("SELECT status FROM experiment.plans WHERE experiment_id = :e AND version = :v"),
                                  {"e": row["experiment_id"], "v": version}).scalar_one()
            if status != "FROZEN":
                reasons.append("NOT_FROZEN")
            done = set(conn.execute(text(
                "SELECT DISTINCT kind FROM experiment.diagnostics WHERE experiment_id = :e AND experiment_version = :v AND kind = ANY(:k)"),
                {"e": row["experiment_id"], "v": version, "k": list(CHECKS)}).scalars())
            if done != set(CHECKS):
                reasons.append("HEALTH_CHECK_MISSING")
        answers.append({"experiment_id": row["experiment_id"], "version": version, "campaign": row["campaign"],
                        "ready": not reasons, "reasons": reasons,
                        "message": f"{row['campaign']}: " + "; ".join(EXPLANATIONS[r] for r in reasons) if reasons else ""})
    return answers
