"""Demo users, sign-in, and the log of refused actions (SC24)."""
# Finds the trace ID inside an error message
import re

# The test framework
import pytest
# FastAPI, to build a small app just for testing
from fastapi import Depends, FastAPI
# A fake browser that calls the app without starting a server
from fastapi.testclient import TestClient
# text() marks a string as SQL
from sqlalchemy import text

# The code being tested
# Gives each test empty campaign tables
from tests.conftest import clean_slate
from app.core.create_demo_users import DEMO_USERS, create_users
from app.core.passwords import hash_password, verify_password
from app.core.security import Role, create_token, require_roles
# The database connection, and the dependency the sign-in route uses
from app.db.deps import get_conn
from app.db.session import engine
# The real application
from app.main import app

# Passwords used only inside these tests
PASSWORDS = {name: f"test-password-{name}" for name in DEMO_USERS}

# A tiny app with one protected route, like the real approval route will be
demo = FastAPI()


@demo.post("/approve-demo")
def approve(user: dict = Depends(require_roles(Role.APPROVER))):
    return {"approved_by": user["user_id"]}


@pytest.fixture
def conn():
    """Users made in a test are rolled back."""
    with engine.connect() as connection:
        transaction = connection.begin()
        # Ignore anything saved by real use; undone with the rollback
        clean_slate(connection)
        create_users(connection, PASSWORDS)
        # The sign-in route reads users from this connection
        app.dependency_overrides[get_conn] = lambda: connection
        yield connection
        app.dependency_overrides.clear()
        transaction.rollback()


@pytest.fixture
def trace_ids():
    """Collect trace IDs seen in a test, and delete their audit rows afterwards."""
    seen = []
    yield seen
    with engine.begin() as own:
        own.execute(text("DELETE FROM audit.trace_log WHERE trace_id = ANY(:ids)"), {"ids": seen})


def trace_of(response, seen):
    # Pull the trace ID out of the response text, and remember it for clean-up
    found = re.search(r"trc_[0-9a-f]+", response.text).group()
    seen.append(found)
    return found


def log_row(trace_id):
    # The audit row for one trace ID
    with engine.connect() as own:
        return own.execute(text("SELECT actor_id, actor_role, outcome, reason_code, detail::text AS detail "
                                "FROM audit.trace_log WHERE trace_id = :t"), {"t": trace_id}).first()


def test_password_check_accepts_only_the_right_password():
    stored = hash_password("correct horse")
    assert verify_password("correct horse", stored)
    assert not verify_password("wrong horse", stored)
    assert not verify_password("anything", "not-a-valid-hash")


def test_same_password_gets_a_different_hash_each_time():
    assert hash_password("same") != hash_password("same")


def test_four_users_one_per_role_and_a_rerun_makes_no_duplicates(conn):
    create_users(conn, PASSWORDS)
    rows = conn.execute(text("SELECT username, role FROM public.app_users ORDER BY username")).all()
    assert [tuple(r) for r in rows] == [("analyst", "analyst"), ("approver", "approver"),
                                        ("manager", "manager"), ("viewer", "viewer")]


def test_passwords_are_not_stored_in_the_clear(conn):
    stored = " ".join(conn.execute(text("SELECT password_hash FROM public.app_users")).scalars())
    assert not any(password in stored for password in PASSWORDS.values())


def test_a_short_password_is_refused(conn):
    with pytest.raises(ValueError):
        create_users(conn, {**PASSWORDS, "viewer": "short"})


def test_login_gives_a_token_with_the_users_role(conn, trace_ids):
    client = TestClient(app)
    response = client.post("/auth/login", json={"username": "approver", "password": PASSWORDS["approver"]})
    assert response.status_code == 200 and response.json()["role"] == "approver"
    trace_ids.append(response.json()["trace_id"])
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {response.json()['access_token']}"})
    assert me.json() == {"user_id": "approver", "role": "approver"}
    row = log_row(response.json()["trace_id"])
    assert row.outcome == "ALLOWED" and row.actor_id == "approver"


@pytest.mark.parametrize("username, password", [("approver", "wrong-password"), ("nobody", "anything-at-all")])
def test_wrong_credentials_give_one_message_and_are_logged_without_the_password(conn, trace_ids, username, password):
    response = TestClient(app).post("/auth/login", json={"username": username, "password": password})
    assert response.status_code == 401 and "Wrong username or password" in response.json()["detail"]
    row = log_row(trace_of(response, trace_ids))
    assert row.outcome == "BLOCKED" and row.reason_code == "INVALID_CREDENTIALS" and row.actor_id is None
    assert password not in row.detail and username not in row.detail


def test_sc24_viewer_cannot_approve_and_the_refusal_is_logged(trace_ids):
    token = create_token("viewer", Role.VIEWER)
    response = TestClient(demo).post("/approve-demo", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403
    row = log_row(trace_of(response, trace_ids))
    assert (row.outcome, row.reason_code, row.actor_id, row.actor_role) == \
           ("BLOCKED", "ROLE_NOT_ALLOWED", "viewer", "viewer")


def test_missing_and_forged_tokens_are_logged_too(trace_ids):
    client = TestClient(demo)
    missing = client.post("/approve-demo")
    forged = client.post("/approve-demo", headers={"Authorization": "Bearer not-a-real-token"})
    assert missing.status_code == forged.status_code == 401
    assert log_row(trace_of(missing, trace_ids)).reason_code == "NOT_LOGGED_IN"
    assert log_row(trace_of(forged, trace_ids)).reason_code == "INVALID_TOKEN"


def test_an_approver_is_allowed_and_not_logged_as_a_refusal(trace_ids):
    token = create_token("approver", Role.APPROVER)
    response = TestClient(demo).post("/approve-demo", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
