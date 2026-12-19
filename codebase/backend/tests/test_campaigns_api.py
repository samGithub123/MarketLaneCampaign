"""The campaign API, with roles enforced by the server. SC18 and SC24 on real routes."""
# Finds trace IDs inside error text
import re
# Date and time tools
from datetime import datetime

# The test framework
import pytest
# A fake browser that calls the app without starting a server
from fastapi.testclient import TestClient
# text() marks a string as SQL
from sqlalchemy import text

# The code being tested
# Gives each test empty campaign tables
from tests.conftest import clean_slate
from app.core.security import Role, create_token
from app.db.deps import get_conn, get_tx
from app.db.session import engine
from app.main import app
from app.modules.eligibility import eligibility, eligibility_many, reserve

NOON = datetime(2026, 1, 5, 10, 0)
NIGHT = datetime(2026, 1, 5, 23, 0)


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


def headers(role: Role):
    # A signed-in user of the given role
    return {"Authorization": f"Bearer {create_token(role.value, role)}"}


def api():
    return TestClient(app)


def new_campaign(role=Role.MANAGER, cluster_id=1, channel="EMAIL"):
    response = api().post("/campaigns", headers=headers(role),
                          json={"name": "Spring test", "cluster_id": cluster_id, "channel": channel})
    assert response.status_code == 201, response.text
    return response.json()["campaign_id"]


def add_variant(campaign_id, label="A", offer="OF05-D10", body="Get 10% off Home Essentials.", role=Role.MANAGER):
    return api().post(f"/campaigns/{campaign_id}/variants", headers=headers(role),
                      json={"label": label, "offer_id": offer, "language": "English", "subject": "Hello", "body": body})


def test_sc24_viewer_cannot_create_a_campaign_and_it_is_logged(conn, cleanup):
    response = api().post("/campaigns", headers=headers(Role.VIEWER),
                          json={"name": "Nope", "cluster_id": 1, "channel": "EMAIL"})
    assert response.status_code == 403
    trace = re.search(r"trc_[0-9a-f]+", response.text).group()
    cleanup.append(trace)
    with engine.connect() as own:
        row = own.execute(text("SELECT outcome, reason_code, actor_id FROM audit.trace_log WHERE trace_id = :t"),
                          {"t": trace}).one()
    assert tuple(row) == ("BLOCKED", "ROLE_NOT_ALLOWED", "viewer")
    assert conn.execute(text("SELECT count(*) FROM campaign.campaigns")).scalar_one() == 0


def test_analyst_and_manager_can_draft_with_the_groups_hypothesis(conn):
    for role in (Role.ANALYST, Role.MANAGER):
        created = api().post("/campaigns", headers=headers(role),
                             json={"name": "Win back", "cluster_id": 3, "channel": "EMAIL"})
        assert created.status_code == 201 and created.json()["group"] == "Lapsed buyers"
        assert "win-back" in created.json()["hypothesis"]


def test_unknown_group_is_refused(conn):
    response = api().post("/campaigns", headers=headers(Role.MANAGER),
                          json={"name": "Nope", "cluster_id": 99, "channel": "EMAIL"})
    assert response.status_code == 422 and "UNKNOWN_CLUSTER" in response.text


def test_creating_a_campaign_is_logged_with_who_and_what(conn):
    campaign_id = new_campaign()
    row = conn.execute(text("SELECT actor_id, actor_role, action, outcome FROM audit.trace_log WHERE entity_id = :c"),
                       {"c": campaign_id}).one()
    assert tuple(row) == ("manager", "manager", "CREATE_CAMPAIGN", "ALLOWED")


def test_viewer_can_read_campaigns_and_the_audience(conn):
    campaign_id = new_campaign()
    assert api().get("/campaigns", headers=headers(Role.VIEWER)).status_code == 200
    detail = api().get(f"/campaigns/{campaign_id}", headers=headers(Role.VIEWER)).json()
    assert detail["group"] == "Engaged regulars" and detail["group_size"] == 1704 and detail["status"] == "DRAFT"
    assert api().get(f"/campaigns/{campaign_id}/audience", headers=headers(Role.VIEWER)).status_code == 200


def test_reading_needs_a_login(conn, cleanup):
    response = api().get("/campaigns")
    assert response.status_code == 401
    cleanup.append(re.search(r"trc_[0-9a-f]+", response.text).group())


def test_audience_shows_eligible_counts_and_exclusion_reasons(conn):
    campaign_id = new_campaign(cluster_id=1)
    audience = api().get(f"/campaigns/{campaign_id}/audience", headers=headers(Role.VIEWER)).json()
    assert audience["members"] == 1704 and audience["eligible"] == 1113
    assert audience["eligible"] + audience["excluded"] == audience["members"]
    assert set(audience["exclusion_reasons"]) <= {"CONSENT_OPTED_OUT", "CONSENT_UNKNOWN", "OPEN_SUPPORT_TICKET",
                                                 "SUPPRESSED_COMPLAINT", "NO_CONSENT_RECORD"}
    assert audience["small_group_warning"] is False


def test_a_tiny_group_gets_a_warning(conn):
    campaign_id = new_campaign(cluster_id=2)
    audience = api().get(f"/campaigns/{campaign_id}/audience", headers=headers(Role.VIEWER)).json()
    assert audience["members"] == 139 and audience["small_group_warning"] is True


def test_valid_variants_can_be_added_and_a_label_is_used_once(conn):
    campaign_id = new_campaign()
    assert add_variant(campaign_id, "A").status_code == 201
    assert add_variant(campaign_id, "A").status_code == 409


def test_sc18_unapproved_offer_is_refused(conn):
    response = add_variant(new_campaign(), offer="OF99-FAKE")
    assert response.status_code == 422 and "UNKNOWN_OFFER" in response.text


def test_sc18_copy_promising_more_than_the_offer_is_refused(conn):
    response = add_variant(new_campaign(), body="Get 90% off everything today!")
    assert response.status_code == 422 and "UNSUPPORTED_DISCOUNT_CLAIM" in response.text


def test_a_variant_can_be_removed_while_draft(conn):
    campaign_id = new_campaign()
    add_variant(campaign_id, "A")
    assert api().delete(f"/campaigns/{campaign_id}/variants/A", headers=headers(Role.MANAGER)).status_code == 200
    assert api().delete(f"/campaigns/{campaign_id}/variants/A", headers=headers(Role.MANAGER)).status_code == 404


def test_approval_needs_both_variants(conn):
    campaign_id = new_campaign()
    add_variant(campaign_id, "A")
    response = api().post(f"/campaigns/{campaign_id}/request-approval", headers=headers(Role.MANAGER))
    assert response.status_code == 422 and "MISSING_VARIANT_B" in response.text


def test_only_a_manager_can_request_approval(conn, cleanup):
    campaign_id = new_campaign()
    add_variant(campaign_id, "A")
    add_variant(campaign_id, "B", offer="OF05-I", body="New Home Essentials have arrived.")
    denied = api().post(f"/campaigns/{campaign_id}/request-approval", headers=headers(Role.ANALYST))
    assert denied.status_code == 403
    cleanup.append(re.search(r"trc_[0-9a-f]+", denied.text).group())


def test_requesting_approval_freezes_the_draft_and_creates_one_pending_request(conn):
    campaign_id = new_campaign()
    add_variant(campaign_id, "A")
    add_variant(campaign_id, "B", offer="OF05-I", body="New Home Essentials have arrived.")
    response = api().post(f"/campaigns/{campaign_id}/request-approval", headers=headers(Role.MANAGER))
    assert response.status_code == 200 and response.json()["status"] == "PENDING_APPROVAL"
    assert conn.execute(text("SELECT status FROM campaign.approvals WHERE campaign_id = :c"),
                        {"c": campaign_id}).scalar_one() == "PENDING"
    # Now frozen: no new variants, no second request
    assert add_variant(campaign_id, "C").status_code == 409
    assert api().post(f"/campaigns/{campaign_id}/request-approval", headers=headers(Role.MANAGER)).status_code == 409


def test_offer_that_runs_out_of_stock_before_approval_is_caught(conn):
    campaign_id = new_campaign(cluster_id=1)
    add_variant(campaign_id, "A", offer="OF08-D10", body="Get 10% off Pet Supplies.")
    add_variant(campaign_id, "B", offer="OF08-I", body="New Pet Supplies have arrived.")
    # Stock of every Pet Supplies product drops to zero after the variants were added (SC13)
    conn.execute(text("ALTER TABLE source.product_inventory DISABLE TRIGGER trg_read_only"))
    conn.execute(text("UPDATE source.product_inventory SET available_pieces = 0 WHERE sku IN "
                      "(SELECT sku FROM source.products WHERE category = 'Pet Supplies')"))
    response = api().post(f"/campaigns/{campaign_id}/request-approval", headers=headers(Role.MANAGER))
    assert response.status_code == 422 and "A:NO_STOCK_IN_CATEGORY" in response.text


def test_the_fast_audience_check_gives_the_same_answers_as_the_one_customer_check(conn):
    # A sample of customers, plus some with an opt-out and some with the cap used up
    ids = list(conn.execute(text("SELECT customer_id FROM source.customers ORDER BY customer_id")).scalars())[::25]
    clean = list(conn.execute(text(
        "SELECT customer_id FROM source.channel_consents WHERE channel = 'EMAIL' AND status = 'OPTED_IN' "
        "ORDER BY customer_id LIMIT 30")).scalars())[::10]
    conn.execute(text("INSERT INTO campaign.consent_updates (customer_id, channel, status, effective_at, trace_id) "
                      "VALUES (:c, 'EMAIL', 'OPTED_OUT', '2026-01-04 09:00', 't')"), {"c": clean[0]})
    for n in range(2):
        reserve(clean[1], "EMAIL", f"C{n}", datetime(2026, 1, 3 + n, 10, 0), "t", conn=conn)
    ids = ids + clean + ["NOT-A-CUSTOMER"]
    for channel, at in [("EMAIL", NOON), ("PUSH", NOON), ("EMAIL", NIGHT)]:
        fast = eligibility_many(ids, channel, at, conn=conn)
        assert fast == {cid: eligibility(cid, channel, at, conn=conn) for cid in ids}
    assert eligibility_many(ids, "SMS", NOON, conn=conn)["CU000001"].reasons == ("INVALID_CHANNEL",)
