"""Approval, freezing and the recheck before sending. SC05, SC13, SC24 and the Phase 3 acceptance rules."""
# Finds trace IDs inside error text
import re

# The test framework
import pytest
# A fake browser that calls the app without starting a server
from fastapi.testclient import TestClient
# text() marks a string as SQL
from sqlalchemy import text
# The error raised when the database refuses something
from sqlalchemy.exc import DBAPIError

# The code being tested
# Gives each test empty campaign tables
from tests.conftest import clean_slate
from app.core.security import Role, create_token
from app.db.deps import get_conn, get_tx
from app.db.session import engine
from app.main import app
from app.modules import offers


@pytest.fixture
def conn():
    """Everything a test saves is rolled back."""
    with engine.connect() as connection:
        transaction = connection.begin()
        # Ignore anything saved by real use; undone with the rollback
        clean_slate(connection)
        app.dependency_overrides[get_tx] = lambda: connection
        app.dependency_overrides[get_conn] = lambda: connection
        yield connection
        app.dependency_overrides.clear()
        transaction.rollback()


@pytest.fixture
def cleanup():
    """Refusals are logged on their own connection, so remove those rows after the test."""
    seen = []
    yield seen
    with engine.begin() as own:
        own.execute(text("DELETE FROM audit.trace_log WHERE trace_id = ANY(:ids)"), {"ids": seen})


# Campaigns made by the current test, so the refusals logged for them can be removed afterwards
CREATED = []


@pytest.fixture(autouse=True)
def remove_logged_refusals():
    """Refusals to approve are logged on their own connection, so delete the ones this test caused."""
    CREATED.clear()
    yield
    with engine.begin() as own:
        own.execute(text("DELETE FROM audit.trace_log WHERE entity_id = ANY(:ids)"), {"ids": list(CREATED)})


def make_campaign(name: str) -> str:
    """Create a draft for 'Engaged regulars' by email and remember its ID."""
    campaign_id = call("post", "/campaigns", Role.MANAGER, json={"name": name, "cluster_id": 1, "channel": "EMAIL"}).json()["campaign_id"]
    CREATED.append(campaign_id)
    return campaign_id


def headers(role: Role):
    return {"Authorization": f"Bearer {create_token(role.value, role)}"}


def call(method, path, role, **kwargs):
    return getattr(TestClient(app), method)(path, headers=headers(role), **kwargs)


def pending_campaign():
    """A campaign for 'Engaged regulars' by email, with an A/B pair, waiting for approval."""
    campaign_id = make_campaign("Spring test")
    for label, offer, body in [("A", "OF05-D10", "Get 10% off Home Essentials."), ("B", "OF05-I", "New Home Essentials have arrived.")]:
        added = call("post", f"/campaigns/{campaign_id}/variants", Role.MANAGER,
                     json={"label": label, "offer_id": offer, "language": "English", "subject": "Hello", "body": body})
        assert added.status_code == 201, added.text
    assert call("post", f"/campaigns/{campaign_id}/request-approval", Role.MANAGER).status_code == 200
    return campaign_id


def approved_campaign():
    campaign_id = pending_campaign()
    response = call("post", f"/campaigns/{campaign_id}/approve", Role.APPROVER, json={"note": "Looks fine"})
    assert response.status_code == 200, response.text
    return campaign_id


def status_of(conn, campaign_id):
    return conn.execute(text("SELECT status FROM campaign.campaigns WHERE campaign_id = :c"), {"c": campaign_id}).scalar_one()


def test_approver_approves_and_the_copy_offer_and_audience_are_frozen(conn):
    campaign_id = pending_campaign()
    response = call("post", f"/campaigns/{campaign_id}/approve", Role.APPROVER, json={"note": "Looks fine"})
    assert response.status_code == 200 and response.json()["eligible"] == 1113
    assert status_of(conn, campaign_id) == "APPROVED"
    approval = conn.execute(text("SELECT status, decided_by, decision_note, frozen FROM campaign.approvals WHERE campaign_id = :c"),
                            {"c": campaign_id}).one()
    assert (approval.status, approval.decided_by, approval.decision_note) == ("APPROVED", "approver", "Looks fine")
    # The approval record names each message by snapshot and fingerprint
    assert [v["label"] for v in approval.frozen["variants"]] == ["A", "B"]
    assert all(len(v["content_hash"]) == 64 for v in approval.frozen["variants"])
    # The frozen copy exists as immutable snapshots
    assert conn.execute(text("SELECT count(*) FROM campaign.message_snapshots WHERE variant_id LIKE :p"), {"p": f"{campaign_id}-%"}).scalar_one() == 2
    # The whole group is in the frozen audience, with the eligible ones marked
    rows = conn.execute(text("SELECT count(*), count(*) FILTER (WHERE eligible) FROM campaign.audience WHERE campaign_id = :c"), {"c": campaign_id}).one()
    assert tuple(rows) == (1704, 1113)


def test_budget_is_set_aside_only_for_the_offer_that_costs_money(conn):
    campaign_id = approved_campaign()
    rows = conn.execute(text("SELECT offer_id, amount_inr FROM campaign.budget_commitments WHERE campaign_id = :c"), {"c": campaign_id}).all()
    # 1,113 eligible, 80% get a message, half of those get variant A, 15% use it, at the INR 200 cap
    assert [(r.offer_id, float(r.amount_inr)) for r in rows] == [("OF05-D10", round(1113 * 0.8 / 2 * 0.15 * 200, 2))]


def test_sc24_only_an_approver_can_approve(conn, cleanup):
    campaign_id = pending_campaign()
    for role in (Role.VIEWER, Role.ANALYST, Role.MANAGER):
        denied = call("post", f"/campaigns/{campaign_id}/approve", role, json={})
        assert denied.status_code == 403
        cleanup.append(re.search(r"trc_[0-9a-f]+", denied.text).group())
    assert status_of(conn, campaign_id) == "PENDING_APPROVAL"


def test_a_draft_cannot_be_approved(conn):
    campaign_id = make_campaign("Draft only")
    assert call("post", f"/campaigns/{campaign_id}/approve", Role.APPROVER, json={}).status_code == 409


def test_sc13_approval_is_refused_when_the_budget_is_used_up(conn):
    campaign_id = pending_campaign()
    offers.commit_budget("OTHER", "OF01-D10", 100000, "t", conn=conn)
    response = call("post", f"/campaigns/{campaign_id}/approve", Role.APPROVER, json={})
    assert response.status_code == 422 and "A:AGGREGATE_BUDGET_EXCEEDED" in response.text
    # Nothing was frozen and the campaign still waits
    assert status_of(conn, campaign_id) == "PENDING_APPROVAL"
    assert conn.execute(text("SELECT count(*) FROM campaign.audience WHERE campaign_id = :c"), {"c": campaign_id}).scalar_one() == 0


def test_sc13_approval_is_refused_when_stock_ran_out_after_the_request(conn):
    campaign_id = pending_campaign()
    conn.execute(text("ALTER TABLE source.product_inventory DISABLE TRIGGER trg_read_only"))
    conn.execute(text("UPDATE source.product_inventory SET available_pieces = 0 WHERE sku IN "
                      "(SELECT sku FROM source.products WHERE category = 'Home Essentials')"))
    response = call("post", f"/campaigns/{campaign_id}/approve", Role.APPROVER, json={})
    assert response.status_code == 422 and "A:NO_STOCK_IN_CATEGORY" in response.text


def test_an_approved_campaign_cannot_be_edited(conn):
    campaign_id = approved_campaign()
    added = call("post", f"/campaigns/{campaign_id}/variants", Role.MANAGER,
                 json={"label": "C", "offer_id": "OF05-I", "language": "English", "body": "Late addition"})
    assert added.status_code == 409
    with pytest.raises(DBAPIError):
        with conn.begin_nested():
            conn.execute(text("UPDATE campaign.message_snapshots SET body = 'Changed after approval'"))
    with pytest.raises(DBAPIError):
        with conn.begin_nested():
            conn.execute(text("UPDATE campaign.approvals SET frozen = '{}' WHERE campaign_id = :c"), {"c": campaign_id})


def test_rejection_needs_a_reason_and_the_campaign_can_be_revised_and_resubmitted(conn):
    campaign_id = pending_campaign()
    assert call("post", f"/campaigns/{campaign_id}/reject", Role.APPROVER, json={}).status_code == 422
    rejected = call("post", f"/campaigns/{campaign_id}/reject", Role.APPROVER, json={"note": "Wrong offer"})
    assert rejected.status_code == 200 and status_of(conn, campaign_id) == "REJECTED"
    assert call("post", f"/campaigns/{campaign_id}/revise", Role.MANAGER).status_code == 200
    assert call("post", f"/campaigns/{campaign_id}/request-approval", Role.MANAGER).status_code == 200
    history = call("get", f"/campaigns/{campaign_id}/approval", Role.VIEWER).json()
    assert [h["status"] for h in history] == ["REJECTED", "PENDING"]


def test_the_approval_record_can_be_read_by_a_viewer(conn):
    campaign_id = approved_campaign()
    record = call("get", f"/campaigns/{campaign_id}/approval", Role.VIEWER).json()[0]
    assert record["status"] == "APPROVED" and record["frozen"]["variants"][0]["snapshot_id"].startswith("SNP-")


def test_sc05_opt_out_after_the_freeze_is_caught_before_sending(conn):
    campaign_id = approved_campaign()
    customer = conn.execute(text("SELECT customer_id FROM campaign.audience WHERE campaign_id = :c AND eligible ORDER BY customer_id LIMIT 1"),
                            {"c": campaign_id}).scalar_one()
    conn.execute(text("INSERT INTO campaign.consent_updates (customer_id, channel, status, effective_at, trace_id) "
                      "VALUES (:c, 'EMAIL', 'OPTED_OUT', '2026-01-04 18:00', 't')"), {"c": customer})
    result = call("post", f"/campaigns/{campaign_id}/recheck", Role.MANAGER, json={}).json()
    assert result["dropped"] == 1 and result["still_eligible"] == result["frozen_eligible"] - 1
    assert result["dropped_reasons"] == {"CONSENT_OPTED_OUT": 1}
    # The skipped customer and the reason are recorded; the frozen audience is untouched
    assert conn.execute(text("SELECT reasons FROM campaign.audience_rechecks WHERE customer_id = :c"), {"c": customer}).scalar_one() == ["CONSENT_OPTED_OUT"]
    assert conn.execute(text("SELECT eligible FROM campaign.audience WHERE campaign_id = :c AND customer_id = :u"),
                        {"c": campaign_id, "u": customer}).scalar_one() is True


def test_recheck_never_adds_customers(conn):
    campaign_id = approved_campaign()
    excluded = conn.execute(text("SELECT customer_id FROM campaign.audience WHERE campaign_id = :c AND NOT eligible AND reasons = ARRAY['CONSENT_OPTED_OUT'] LIMIT 1"),
                            {"c": campaign_id}).scalar_one()
    # An opted-out customer opts back in later
    conn.execute(text("INSERT INTO campaign.consent_updates (customer_id, channel, status, effective_at, trace_id) "
                      "VALUES (:c, 'EMAIL', 'OPTED_IN', '2026-01-04 18:00', 't')"), {"c": excluded})
    result = call("post", f"/campaigns/{campaign_id}/recheck", Role.APPROVER, json={}).json()
    assert result["frozen_eligible"] == 1113 and result["dropped"] == 0


def test_a_draft_has_no_frozen_audience_to_recheck(conn):
    campaign_id = pending_campaign()
    assert call("post", f"/campaigns/{campaign_id}/recheck", Role.MANAGER, json={}).status_code == 409


def test_an_approved_campaign_can_be_scheduled(conn):
    campaign_id = approved_campaign()
    response = call("post", f"/campaigns/{campaign_id}/schedule", Role.MANAGER)
    assert response.status_code == 200 and response.json()["status"] == "SCHEDULED"
    assert status_of(conn, campaign_id) == "SCHEDULED"


def test_nothing_can_be_scheduled_without_approval(conn):
    campaign_id = pending_campaign()
    assert call("post", f"/campaigns/{campaign_id}/schedule", Role.MANAGER).status_code == 409
    assert status_of(conn, campaign_id) == "PENDING_APPROVAL"


def test_sc13_scheduling_blocks_the_campaign_when_stock_runs_out(conn):
    campaign_id = approved_campaign()
    conn.execute(text("ALTER TABLE source.product_inventory DISABLE TRIGGER trg_read_only"))
    conn.execute(text("UPDATE source.product_inventory SET available_pieces = 0 WHERE sku IN "
                      "(SELECT sku FROM source.products WHERE category = 'Home Essentials')"))
    response = call("post", f"/campaigns/{campaign_id}/schedule", Role.MANAGER).json()
    assert response["status"] == "BLOCKED" and "A:NO_STOCK_IN_CATEGORY" in response["reasons"]
    assert status_of(conn, campaign_id) == "BLOCKED"


def test_every_decision_is_in_the_audit_log(conn):
    campaign_id = approved_campaign()
    call("post", f"/campaigns/{campaign_id}/schedule", Role.MANAGER)
    actions = conn.execute(text("SELECT action, actor_id FROM audit.trace_log WHERE entity_id = :c ORDER BY id"), {"c": campaign_id}).all()
    assert [tuple(a) for a in actions] == [
        ("CREATE_CAMPAIGN", "manager"), ("ADD_VARIANT", "manager"), ("ADD_VARIANT", "manager"),
        ("REQUEST_APPROVAL", "manager"), ("APPROVE_CAMPAIGN", "approver"), ("SCHEDULE_CAMPAIGN", "manager")]
