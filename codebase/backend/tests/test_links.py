"""Recipient links: confirm, opt-out (SC15), click and mock checkout once each (SC06), expiry and forgery."""
# The test framework
import pytest
# A fake browser
from fastapi.testclient import TestClient
# text() marks a string as SQL
from sqlalchemy import text

# Shared fixtures and helpers
from tests.test_approval_flow import conn, remove_logged_refusals  # noqa: F401
from tests.test_dispatch import NOON, PEER, allow_peer, peer, queued, tx_for  # noqa: F401
# The code being tested
from app.core.config import settings
from app.core.security import Role, create_token
from app.db.deps import get_tx
from app.modules.campaign_flow import FlowError
from app.modules.delivery import dispatch, links, live, recipients
from app.modules.delivery.providers import FixtureProvider
from app.public_main import app as public_app


@pytest.fixture
def browser(conn, monkeypatch):
    # The link server uses the test's own connection, so everything is rolled back
    monkeypatch.setattr(settings, "public_base_url", "https://links.example.org")
    public_app.dependency_overrides[get_tx] = lambda: conn
    yield TestClient(public_app)
    public_app.dependency_overrides.clear()


def status(conn, who):
    return recipients.get(conn, who).consent_status


def events(conn):
    return sorted(conn.execute(text("SELECT event_type FROM delivery.events")).scalars())


def paths(message):
    # The link paths written in an email
    return [line.split("https://links.example.org")[1] for line in message["body"].split() if line.startswith("https://links.example.org")]


def test_opening_a_link_changes_nothing_and_pressing_confirms(conn, browser):
    who = peer(conn, confirmed=False)
    provider = FixtureProvider()
    live.send_confirmation(conn, provider, who, "t")
    confirm, _ = paths(provider.sent[0])
    assert browser.get(confirm).status_code == 200 and status(conn, who) == "PENDING"
    assert "confirmed" in browser.post(confirm).text and status(conn, who) == "OPTED_IN"
    # No second confirmation email once confirmed
    with pytest.raises(FlowError):
        live.send_confirmation(conn, provider, who, "t")


def test_click_and_mock_checkout_are_recorded_once(conn, browser):
    queued(conn)
    provider = FixtureProvider()
    dispatch.process_due(tx_for(conn), provider, NOON, live.footer)
    click, _ = paths(provider.sent[0])
    browser.get(click)
    assert events(conn) == []
    first = browser.post(click)
    browser.post(click)
    # The page after the click holds the checkout button
    checkout = first.text.split('action="')[1].split('"')[0]
    browser.post(checkout)
    browser.post(checkout)
    assert events(conn) == ["CLICKED", "MOCK_CHECKOUT"]


def test_sc15_opting_out_by_link_stops_a_queued_message_and_is_final(conn, browser):
    who, campaign, send = queued(conn)
    assert browser.post(f"/l/{links.make_token('optout', who, send['send_id'])}").status_code == 200
    provider = FixtureProvider()
    assert dispatch.process_due(tx_for(conn), provider, NOON)[0]["state"] == "BLOCKED" and provider.sent == []
    assert events(conn) == ["OPTED_OUT"]
    # An old confirmation link cannot bring them back
    assert browser.post(f"/l/{links.make_token('confirm', who)}").status_code == 409
    assert status(conn, who) == "OPTED_OUT"


def test_expired_forged_or_borrowed_links_are_refused(conn, browser):
    who = peer(conn, confirmed=False)
    assert browser.post(f"/l/{links.make_token('confirm', who, hours=-1)}").status_code == 410
    token = links.make_token("confirm", who)
    assert browser.post(f"/l/{token[:-4]}AAAA").status_code == 400
    # A login token is not a link, and a link for a send that is not yours does nothing
    assert browser.post(f"/l/{create_token('manager', Role.MANAGER)}").status_code == 400
    assert browser.post(f"/l/{links.make_token('click', who, 'SND-nothing')}").status_code == 400
    assert status(conn, who) == "PENDING" and events(conn) == []


def test_the_public_server_has_only_the_link_pages():
    client = TestClient(public_app)
    assert [client.get(p).status_code for p in ("/docs", "/openapi.json", "/campaigns", "/auth/login", "/health")] == [404] * 5


def test_the_overview_masks_addresses(conn):
    queued(conn)
    shown = "\n".join(live.overview(conn))
    assert PEER not in shown and "p***@gmail.com" in shown and "QUEUED" in shown
