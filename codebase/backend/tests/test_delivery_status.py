"""The delivery status route, the trace export and saving verdicts from the terminal."""
# The test framework
import pytest
# A fake browser
from fastapi.testclient import TestClient

# The rolled-back connection and helpers
from tests.test_approval_flow import call, conn, remove_logged_refusals  # noqa: F401
from tests.test_dispatch import NOON, PEER, allow_peer, queued, tx_for  # noqa: F401
# The code being tested
from app.core.security import Role
from app.main import app
from app.modules import trace_export
from app.modules.delivery import dispatch
from app.modules.delivery.providers import FixtureProvider


def test_status_needs_a_login_and_shows_no_address(conn):
    queued(conn)
    assert TestClient(app).get("/delivery/status").status_code == 401
    before = call("get", "/delivery/status", Role.VIEWER).json()
    assert before["states"] == {"QUEUED": 1} and before["sends"][0]["actions"] == []
    dispatch.process_due(tx_for(conn), FixtureProvider(), NOON)
    after = call("get", "/delivery/status", Role.VIEWER)
    assert after.json()["states"] == {"ACCEPTED": 1} and PEER not in after.text and "@" not in after.text


def test_the_trace_links_a_send_to_its_campaign_and_attempt(conn):
    _, campaign, send = queued(conn)
    dispatch.process_due(tx_for(conn), FixtureProvider(), NOON)
    found = trace_export.records(conn)
    sent = next(r for r in found if r["kind"] == "live_send")
    attempt = next(r for r in found if r["kind"] == "provider_attempt")
    assert sent["parent"] == campaign and attempt["parent"] == send["send_id"] == sent["id"]
    assert any(r["kind"] == "campaign" and r["id"] == campaign for r in found)
