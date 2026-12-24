"""Create one saved, approved, frozen, assigned and health-checked experiment for each testable customer group.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.simulation.setup_experiments

It goes through the real API with the manager and approver roles, so every rule, check and audit entry
applies. It is safe to run again: finished steps are skipped. Unlike the evidence scripts, this SAVES data.
"""
# Lets a caller supply the database connection
from contextlib import contextmanager

# A fake browser that calls the app without starting a server
from fastapi.testclient import TestClient
# text() marks a string as SQL
from sqlalchemy import text

# Role names and tokens
from app.core.security import Role, create_token
# The shared database connection
from app.db.session import engine
# The real application
from app.main import app
from app.routers import campaigns
# Group names and the named grouping run
from app.modules.analytics.profiling import NAMED_RUN, PROFILES

# The four groups large enough to test (Browsers yet to buy is too small)
TESTABLE_GROUPS = (1, 4, 3, 0)
# The campaign IDs the submitted results were produced with, per group. The arm draw is a hash that includes
# the experiment ID, so a fresh database needs the same IDs to give the same arms, outcomes and verdicts.
RECORDED_IDS = {1: "CMP-a2f4ca7e", 4: "CMP-6e8277c7", 3: "CMP-2f6dbbe7", 0: "CMP-a8fb7ff1"}


@contextmanager
def recorded_id(cluster_id: int):
    """The next campaign created gets this group's recorded ID. Put back to random afterwards."""
    usual = campaigns.new_campaign_id
    campaigns.new_campaign_id = lambda: RECORDED_IDS[cluster_id]
    try:
        yield
    finally:
        campaigns.new_campaign_id = usual


@contextmanager
def own_reader():
    # A short read-only connection
    with engine.connect() as conn:
        yield conn


def call(client, method: str, path: str, role: Role, body=None) -> dict:
    """Call the API as `role`; stop with the server's explanation if it refuses."""
    headers = {"Authorization": f"Bearer {create_token(role.value, role)}"}
    response = getattr(client, method)(path, headers=headers, **({"json": body} if body is not None else {}))
    if response.status_code >= 300:
        raise SystemExit(f"{method.upper()} {path} refused ({response.status_code}): {response.text}")
    return response.json()


def top_category(reader, cluster_id: int) -> str:
    # The product category most of this group's customers buy or say they like
    with reader() as conn:
        return conn.execute(text(
            "SELECT COALESCE(f.top_category, f.declared_category) AS category FROM segments.assignments a "
            "JOIN features.customer_features_v1 f USING (customer_id) WHERE a.cluster_run_id = :r AND a.cluster_id = :g "
            "GROUP BY 1 HAVING COALESCE(f.top_category, f.declared_category) IS NOT NULL ORDER BY count(*) DESC, 1 LIMIT 1"),
            {"r": NAMED_RUN, "g": cluster_id}).scalar_one()


def ensure_experiment(client, cluster_id: int, reader=own_reader) -> str:
    """Take one group's campaign and experiment as far as 'assigned', skipping what is already done."""
    name = f"Sim test: {PROFILES[cluster_id]['name']}"[:80]
    with reader() as conn:
        found = conn.execute(text("SELECT campaign_id, status FROM campaign.campaigns WHERE name = :n ORDER BY created_at LIMIT 1"),
                             {"n": name}).first()
    if found is None:
        with recorded_id(cluster_id):
            made = call(client, "post", "/campaigns", Role.MANAGER, {"name": name, "cluster_id": cluster_id, "channel": "EMAIL"})
        campaign_id, status = made["campaign_id"], "DRAFT"
    else:
        campaign_id, status = found.campaign_id, found.status
    if status == "DRAFT":
        category = top_category(reader, cluster_id)
        offers = {o["offer_type"] + str(o["discount_pct"]): o["offer_id"] for o in call(client, "get", "/offers", Role.MANAGER) if o["category"] == category}
        have = {v["label"] for v in call(client, "get", f"/campaigns/{campaign_id}", Role.MANAGER)["variants"]}
        # A: a 10% discount. B: news only, no discount
        wanted = [("A", offers["DISCOUNT0.1"], f"Get 10% off {category}."), ("B", offers["INFORMATION0.0"], f"New {category} picks have arrived.")]
        for label, offer_id, body in wanted:
            if label not in have:
                call(client, "post", f"/campaigns/{campaign_id}/variants", Role.MANAGER,
                     {"label": label, "offer_id": offer_id, "language": "English", "subject": f"{category} for you", "body": body})
        call(client, "post", f"/campaigns/{campaign_id}/request-approval", Role.MANAGER)
        status = "PENDING_APPROVAL"
    if status == "PENDING_APPROVAL":
        call(client, "post", f"/campaigns/{campaign_id}/approve", Role.APPROVER, {"note": "Simulation experiment"})
    experiment_id = f"EXP-{campaign_id}"
    with reader() as conn:
        plan = conn.execute(text("SELECT version, status FROM experiment.plans WHERE experiment_id = :e ORDER BY version DESC LIMIT 1"),
                            {"e": experiment_id}).first()
    if plan is None:
        call(client, "post", "/experiments", Role.MANAGER, {"campaign_id": campaign_id})
        version, state = 1, "DRAFT"
    else:
        version, state = plan.version, plan.status
    if state == "DRAFT":
        call(client, "post", f"/experiments/{experiment_id}/versions/{version}/freeze", Role.MANAGER)
    with reader() as conn:
        assigned = conn.execute(text("SELECT count(*) FROM experiment.assignments WHERE experiment_id = :e AND experiment_version = :v"),
                                {"e": experiment_id, "v": version}).scalar_one()
    if not assigned:
        call(client, "post", f"/experiments/{experiment_id}/versions/{version}/assign", Role.MANAGER)
    # The health checks must be on record before the experiment can be simulated and evaluated
    with reader() as conn:
        checked = conn.execute(text("SELECT count(*) FROM experiment.diagnostics WHERE experiment_id = :e AND experiment_version = :v "
                                    "AND kind IN ('SRM', 'POWER', 'IDENTICAL_VARIANTS')"), {"e": experiment_id, "v": version}).scalar_one()
    if not checked:
        call(client, "post", f"/experiments/{experiment_id}/versions/{version}/diagnostics", Role.MANAGER)
    return experiment_id


def main() -> None:
    client = TestClient(app)
    for cluster_id in TESTABLE_GROUPS:
        print(f"{PROFILES[cluster_id]['name']}: {ensure_experiment(client, cluster_id)} is assigned")


if __name__ == "__main__":
    main()
