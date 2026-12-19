"""Shared test helper: let a rolled-back test start from empty campaign, experiment and simulation tables."""
# text() marks a string as SQL
from sqlalchemy import text

# Tables that fill up when the app is used for real. Tests must not depend on what is in them.
SAVED_WORK = [
    "delivery.attempts", "delivery.events", "delivery.sends", "delivery.personas", "delivery.consent_log", "delivery.recipients",
    "experiment.results", "experiment.decisions", "sim.events", "sim.runs", "experiment.diagnostics", "experiment.assignments", "experiment.plans",
    "campaign.audience_rechecks", "campaign.budget_commitments", "campaign.audience", "campaign.approvals",
    "campaign.variants", "campaign.message_snapshots", "campaign.contact_reservations", "campaign.campaigns",
]


def clean_slate(connection) -> None:
    """Empty those tables INSIDE the test's transaction. Only for connections that are rolled back: nothing is lost."""
    # Switches off the "no delete" triggers for this transaction only (the tests connect as the database owner)
    connection.execute(text("SET LOCAL session_replication_role = replica"))
    for table in SAVED_WORK:
        connection.execute(text(f"DELETE FROM {table}"))
    # Turn the protections back on before the test runs
    connection.execute(text("SET LOCAL session_replication_role = origin"))
