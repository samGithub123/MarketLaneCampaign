"""The experiment API: roles, the full plan -> freeze -> assign -> check path, and logged refusals."""
# The test framework
import pytest
# text() marks a string as SQL
from sqlalchemy import text

# The connection (rolled back after each test) and the campaign helpers
from tests.test_approval_flow import approved_campaign, call, conn, remove_logged_refusals, CREATED  # noqa: F401
# The code being tested
from app.core.security import Role


@pytest.fixture(autouse=True)
def remove_experiment_audit_rows():
    """Refusals are logged on their own connection, so delete the ones this test caused."""
    yield
    from app.db.session import engine
    with engine.begin() as own:
        own.execute(text("DELETE FROM audit.trace_log WHERE entity_type = 'experiment' AND entity_id = ANY(:ids)"),
                    {"ids": [f"EXP-{c}" for c in CREATED]})


def new_plan(**settings):
    # An approved campaign and a draft plan for it, made by the manager; returns the experiment id
    campaign_id = approved_campaign()
    made = call("post", "/experiments", Role.MANAGER, json={"campaign_id": campaign_id, "settings": settings})
    assert made.status_code == 201, made.text
    return made.json()["experiment_id"]


def frozen_and_assigned():
    experiment_id = new_plan()
    assert call("post", f"/experiments/{experiment_id}/versions/1/freeze", Role.MANAGER).status_code == 200
    assigned = call("post", f"/experiments/{experiment_id}/versions/1/assign", Role.MANAGER)
    assert assigned.status_code == 200, assigned.text
    return experiment_id, assigned.json()


def test_full_path_from_plan_to_diagnostics(conn):
    experiment_id, assigned = frozen_and_assigned()
    # Arms are counted and the manifest repeats them
    assert sum(assigned["arm_counts"].values()) == assigned["total"] > 1000
    manifest = call("get", f"/experiments/{experiment_id}/versions/1/manifest", Role.VIEWER).json()
    assert manifest["assignment_fingerprint"] == assigned["assignment_fingerprint"]
    # The re-run proof agrees
    assert call("get", f"/experiments/{experiment_id}/versions/1/reproducibility", Role.VIEWER).json()["identical"] is True
    # Diagnostics are recorded and readable
    checks = call("post", f"/experiments/{experiment_id}/versions/1/diagnostics", Role.ANALYST)
    assert checks.status_code == 200 and {k: v["status"] for k, v in checks.json()["results"].items()}["SRM"] == "OK"
    log = call("get", f"/experiments/{experiment_id}/versions/1/diagnostics", Role.VIEWER).json()
    assert {row["kind"] for row in log} == {"SRM", "POWER", "IDENTICAL_VARIANTS"}
    # The experiment shows in the list as assigned
    listed = [e for e in call("get", "/experiments", Role.VIEWER).json() if e["experiment_id"] == experiment_id]
    assert listed and listed[0]["assigned"] is True and listed[0]["status"] == "FROZEN"


def test_viewer_cannot_change_anything(conn):
    campaign_id = approved_campaign()
    assert call("post", "/experiments", Role.VIEWER, json={"campaign_id": campaign_id}).status_code == 403
    experiment_id = new_plan()
    for path in ("freeze", "assign", "diagnostics", "peek"):
        assert call("post", f"/experiments/{experiment_id}/versions/1/{path}", Role.VIEWER, json={}).status_code == 403, path


def test_only_a_manager_freezes_and_assigns(conn):
    experiment_id = new_plan()
    assert call("post", f"/experiments/{experiment_id}/versions/1/freeze", Role.ANALYST).status_code == 403
    assert call("post", f"/experiments/{experiment_id}/versions/1/freeze", Role.APPROVER).status_code == 403
    assert call("post", f"/experiments/{experiment_id}/versions/1/freeze", Role.MANAGER).status_code == 200
    assert call("post", f"/experiments/{experiment_id}/versions/1/assign", Role.ANALYST).status_code == 403


def test_draft_can_be_changed_but_frozen_cannot(conn):
    experiment_id = new_plan()
    changed = call("patch", f"/experiments/{experiment_id}/versions/1", Role.ANALYST, json={"settings": {"practical_effect_inr": 40}})
    assert changed.status_code == 200
    assert call("get", f"/experiments/{experiment_id}", Role.VIEWER).json()["plan"]["practical_effect_inr"] == 40
    call("post", f"/experiments/{experiment_id}/versions/1/freeze", Role.MANAGER)
    refused = call("patch", f"/experiments/{experiment_id}/versions/1", Role.MANAGER, json={"settings": {"practical_effect_inr": 1}})
    assert refused.status_code == 409 and refused.json()["detail"]["reasons"] == ["PLAN_FROZEN"]


def test_assigning_before_freezing_is_refused_and_logged(conn):
    experiment_id = new_plan()
    refused = call("post", f"/experiments/{experiment_id}/versions/1/assign", Role.MANAGER)
    assert refused.status_code == 409 and refused.json()["detail"]["reasons"] == ["PLAN_NOT_FROZEN"]
    # The refusal is in the audit log, with the experiment as the entity
    from app.db.session import engine
    with engine.connect() as own:
        row = own.execute(text("SELECT outcome, reason_code FROM audit.trace_log WHERE entity_id = :e AND action = 'ASSIGN_ARMS'"),
                          {"e": experiment_id}).one()
    assert tuple(row) == ("BLOCKED", "PLAN_NOT_FROZEN")


def test_assigning_twice_is_refused(conn):
    experiment_id, _ = frozen_and_assigned()
    again = call("post", f"/experiments/{experiment_id}/versions/1/assign", Role.MANAGER)
    assert again.status_code == 409 and again.json()["detail"]["reasons"] == ["ALREADY_ASSIGNED"]


def test_unapproved_campaign_cannot_be_planned(conn):
    from tests.test_approval_flow import pending_campaign
    campaign_id = pending_campaign()
    refused = call("post", "/experiments", Role.MANAGER, json={"campaign_id": campaign_id})
    assert refused.status_code == 409 and refused.json()["detail"]["reasons"] == ["CAMPAIGN_NOT_APPROVED"]


def test_unknown_experiment_is_404(conn):
    assert call("get", "/experiments/EXP-NOPE", Role.VIEWER).status_code == 404


def test_peek_is_interim_before_maturity_and_the_gate_agrees(conn):
    experiment_id, _ = frozen_and_assigned()
    early = call("post", f"/experiments/{experiment_id}/versions/1/peek", Role.ANALYST, json={}).json()
    assert early["winner_allowed"] is False
    gate = call("get", f"/experiments/{experiment_id}/versions/1/gate", Role.VIEWER).json()
    assert gate == {"winner_allowed": False, "blockers": ["NOT_MATURE"]}
    # At the planned analysis time the gate clears
    plan = call("get", f"/experiments/{experiment_id}", Role.VIEWER).json()["plan"]
    ready = call("get", f"/experiments/{experiment_id}/versions/1/gate", Role.VIEWER, params={"at": plan["analysis_at"]}).json()
    assert ready == {"winner_allowed": True, "blockers": []}


def test_a_new_version_after_freezing(conn):
    campaign_id = approved_campaign()
    experiment_id = call("post", "/experiments", Role.MANAGER, json={"campaign_id": campaign_id}).json()["experiment_id"]
    call("post", f"/experiments/{experiment_id}/versions/1/freeze", Role.MANAGER)
    second = call("post", "/experiments", Role.MANAGER, json={"campaign_id": campaign_id, "settings": {"practical_effect_inr": 50}})
    assert second.status_code == 201 and second.json()["version"] == 2
    versions = call("get", f"/experiments/{experiment_id}", Role.VIEWER).json()["versions"]
    assert [(v["version"], v["status"]) for v in versions] == [(2, "DRAFT"), (1, "FROZEN")]
