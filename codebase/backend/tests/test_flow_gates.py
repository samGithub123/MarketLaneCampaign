"""The flow is followed in order: every step is refused for the wrong role or the wrong state, with a reason code."""
# The test framework
import pytest

# The connection (rolled back after each test) and the campaign helpers
from tests.test_approval_flow import approved_campaign, call, conn, make_campaign, pending_campaign, remove_logged_refusals  # noqa: F401
# Experiment helpers
from tests.test_decisions import remove_evaluation_audit_rows  # noqa: F401
from tests.test_experiments_api import frozen_and_assigned, new_plan, remove_experiment_audit_rows  # noqa: F401
# The code being tested
from app.core.security import Role


def refusal(response, code: int, reason: str):
    # The refusal has the expected status and reason code
    assert response.status_code == code, response.text
    assert reason in response.json()["detail"]["reasons"], response.text


def evaluate(role=Role.ANALYST):
    return call("post", "/experiments/evaluate", role, json={})


# ---- Evaluate only takes experiments that are frozen, assigned and health-checked ----

def test_evaluate_refuses_a_plan_that_is_not_frozen(conn):
    new_plan()
    refusal(evaluate(), 409, "NOT_FROZEN")


def test_evaluate_refuses_a_frozen_plan_without_customers(conn):
    experiment_id = new_plan()
    assert call("post", f"/experiments/{experiment_id}/versions/1/freeze", Role.MANAGER).status_code == 200
    refusal(evaluate(), 409, "NOT_ASSIGNED")


def test_evaluate_refuses_an_assigned_plan_without_health_checks(conn):
    frozen_and_assigned()
    refusal(evaluate(), 409, "HEALTH_CHECK_MISSING")


def test_readiness_names_what_each_experiment_waits_for(conn):
    waiting = new_plan()
    ready, _ = frozen_and_assigned()
    assert call("post", f"/experiments/{ready}/versions/1/diagnostics", Role.ANALYST).status_code == 200
    state = {r["experiment_id"]: r for r in call("get", "/experiments/readiness", Role.VIEWER).json()}
    assert state[ready]["ready"] is True and state[ready]["reasons"] == []
    assert state[waiting]["ready"] is False and state[waiting]["reasons"] == ["NOT_FROZEN"] and "freeze" in state[waiting]["message"]


def test_evaluate_skips_the_experiments_that_are_not_ready_and_says_so(conn):
    waiting = new_plan()
    ready, _ = frozen_and_assigned()
    assert call("post", f"/experiments/{ready}/versions/1/diagnostics", Role.ANALYST).status_code == 200
    response = evaluate()
    assert response.status_code == 200, response.text
    body = response.json()
    # Only the ready experiment was simulated and has a verdict; the other is listed as skipped with its reason
    assert len(body["simulation"]) == 1 and ready in body["simulation"][0]["run_id"]
    assert [d["experiment_id"] for d in body["decisions"]] == [ready]
    assert [(s["experiment_id"], s["reasons"]) for s in body["skipped"]] == [(waiting, ["NOT_FROZEN"])]


# ---- Roles on the evaluate step ----

@pytest.mark.parametrize("role, allowed", [(Role.VIEWER, False), (Role.ANALYST, True), (Role.MANAGER, True), (Role.APPROVER, True)])
def test_who_may_evaluate(conn, role, allowed):
    experiment_id, _ = frozen_and_assigned()
    assert call("post", f"/experiments/{experiment_id}/versions/1/diagnostics", Role.ANALYST).status_code == 200
    response = evaluate(role)
    assert response.status_code == (200 if allowed else 403), response.text


# ---- Experiment steps out of order or by the wrong role ----

def test_assign_before_freeze_is_refused(conn):
    experiment_id = new_plan()
    refusal(call("post", f"/experiments/{experiment_id}/versions/1/assign", Role.MANAGER), 409, "PLAN_NOT_FROZEN")


def test_diagnostics_before_assignment_are_refused(conn):
    experiment_id = new_plan()
    refusal(call("post", f"/experiments/{experiment_id}/versions/1/diagnostics", Role.ANALYST), 409, "NOT_ASSIGNED")


def test_a_look_at_the_results_before_assignment_is_refused(conn):
    experiment_id = new_plan()
    refusal(call("post", f"/experiments/{experiment_id}/versions/1/peek", Role.ANALYST, json={}), 409, "NOT_ASSIGNED")


def test_rollout_before_a_verdict_is_refused(conn):
    experiment_id, _ = frozen_and_assigned()
    refusal(call("get", f"/experiments/{experiment_id}/rollout", Role.MANAGER), 409, "NO_DECISION")


def test_a_plan_needs_an_approved_campaign(conn):
    campaign_id = pending_campaign()
    refusal(call("post", "/experiments", Role.MANAGER, json={"campaign_id": campaign_id}), 409, "CAMPAIGN_NOT_APPROVED")


def test_only_a_manager_freezes_and_assigns(conn):
    experiment_id = new_plan()
    for role in (Role.VIEWER, Role.ANALYST, Role.APPROVER):
        assert call("post", f"/experiments/{experiment_id}/versions/1/freeze", role).status_code == 403
    assert call("post", f"/experiments/{experiment_id}/versions/1/freeze", Role.MANAGER).status_code == 200
    for role in (Role.VIEWER, Role.ANALYST, Role.APPROVER):
        assert call("post", f"/experiments/{experiment_id}/versions/1/assign", role).status_code == 403


def test_viewers_and_approvers_cannot_draft_a_plan_and_viewers_cannot_run_checks(conn):
    campaign_id = approved_campaign()
    for role in (Role.VIEWER, Role.APPROVER):
        assert call("post", "/experiments", role, json={"campaign_id": campaign_id}).status_code == 403
    experiment_id, _ = frozen_and_assigned()
    assert call("post", f"/experiments/{experiment_id}/versions/1/diagnostics", Role.VIEWER).status_code == 403


# ---- Campaign steps out of order or by the wrong role ----

def test_a_draft_cannot_be_approved_or_scheduled(conn):
    campaign_id = make_campaign("Out of order")
    assert call("post", f"/campaigns/{campaign_id}/approve", Role.APPROVER, json={"note": "x"}).status_code == 409
    assert call("post", f"/campaigns/{campaign_id}/schedule", Role.MANAGER).status_code == 409


def test_only_a_draft_can_be_sent_for_approval(conn):
    campaign_id = pending_campaign()
    assert call("post", f"/campaigns/{campaign_id}/request-approval", Role.MANAGER).status_code == 409


def test_only_a_manager_asks_for_approval_and_schedules(conn):
    campaign_id = make_campaign("Roles")
    for role in (Role.VIEWER, Role.ANALYST, Role.APPROVER):
        assert call("post", f"/campaigns/{campaign_id}/request-approval", role).status_code == 403
        assert call("post", f"/campaigns/{campaign_id}/schedule", role).status_code == 403


def test_a_viewer_cannot_draft_a_campaign(conn):
    assert call("post", "/campaigns", Role.VIEWER, json={"name": "No", "cluster_id": 1, "channel": "EMAIL"}).status_code == 403


# ---- Delivery ----

def test_delivery_status_is_for_signed_in_users_only(conn):
    from fastapi.testclient import TestClient
    from app.main import app
    assert TestClient(app).get("/delivery/status").status_code == 401
    assert call("get", "/delivery/status", Role.VIEWER).status_code == 200
