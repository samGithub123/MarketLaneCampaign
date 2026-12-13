"""Role checks happen on the server (basis for SC24), and eligibility fails closed."""
from datetime import datetime

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.core.security import Role, create_token, require_roles
from app.modules.eligibility import eligibility

demo = FastAPI()


@demo.post("/approve")
def approve(user: dict = Depends(require_roles(Role.APPROVER))):
    return {"approved_by": user["user_id"]}


client = TestClient(demo)


def call_as(token):
    return client.post("/approve", headers={"Authorization": f"Bearer {token}"}).status_code


def test_no_login_is_refused():
    assert client.post("/approve").status_code == 401


def test_viewer_cannot_approve():
    assert call_as(create_token("u1", Role.VIEWER)) == 403


def test_forged_token_is_refused():
    assert call_as("not-a-real-token") == 401


def test_approver_can_approve():
    assert call_as(create_token("u2", Role.APPROVER)) == 200


def test_nobody_is_eligible_until_rules_exist():
    result = eligibility("CU000001", "EMAIL", datetime(2026, 1, 5, 10, 0))
    assert result.allowed is False
    assert result.reasons
