"""Role checks happen on the server (basis for SC24), and eligibility fails closed."""
# Used to give a test time to eligibility()
from datetime import datetime

# FastAPI, to build a small app just for testing
from fastapi import Depends, FastAPI
# A fake browser that calls the app without starting a server
from fastapi.testclient import TestClient
# Used to clean up the audit rows these tests create
import pytest
from sqlalchemy import text
from app.db.session import engine

# The role code being tested
from app.core.security import Role, create_token, require_roles
# The eligibility code being tested
from app.modules.eligibility import eligibility

# A throwaway app
demo = FastAPI()


# Give it one route: POST /approve
@demo.post("/approve")
# Only an approver may use it
def approve(user: dict = Depends(require_roles(Role.APPROVER))):
    # Return who approved
    return {"approved_by": user["user_id"]}


# The fake browser for this app
client = TestClient(demo)


# Call the route with a token and return the status code
def call_as(token):
    # The token goes in the Authorization header
    return client.post("/approve", headers={"Authorization": f"Bearer {token}"}).status_code


# Test: no token
def test_no_login_is_refused():
    # Expect 401, not logged in
    assert client.post("/approve").status_code == 401


# Test: a viewer tries to approve
def test_viewer_cannot_approve():
    # Expect 403, not allowed
    assert call_as(create_token("u1", Role.VIEWER)) == 403


# Test: a made-up token
def test_forged_token_is_refused():
    # Expect 401
    assert call_as("not-a-real-token") == 401


# Test: a real approver
def test_approver_can_approve():
    # Expect 200, success
    assert call_as(create_token("u2", Role.APPROVER)) == 200


# Test: an unknown customer is refused (the full rules are tested in test_eligibility.py)
def test_unknown_customer_is_refused():
    # Ask about a customer that does not exist, at the experiment start time
    result = eligibility("NOT-A-CUSTOMER", "EMAIL", datetime(2026, 1, 5, 10, 0))
    # The answer is no
    assert result.allowed is False
    # And it gives a reason
    assert result.reasons


@pytest.fixture(autouse=True)
def clean_audit_rows():
    """Refusals are logged for real, so remove the ones made by this file's demo route."""
    yield
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM audit.trace_log WHERE action = 'POST /approve'"))
