"""The database must enforce the campaign lifecycle and freeze approved work."""
# The test framework
import pytest
# text() marks a string as SQL
from sqlalchemy import text
# The error raised when the database refuses something
from sqlalchemy.exc import DBAPIError

# The database connection
# Gives each test empty campaign tables
from tests.conftest import clean_slate
from app.db.session import engine

# The saved grouping run from Phase 2
RUN = "run_046760e57cad"


@pytest.fixture
def conn():
    """Everything a test saves is rolled back."""
    with engine.connect() as connection:
        transaction = connection.begin()
        # Ignore anything saved by real use; undone with the rollback
        clean_slate(connection)
        yield connection
        transaction.rollback()


def run(conn, sql, **values):
    # Execute one statement with named values
    return conn.execute(text(sql), values)


def refused(conn, sql, **values):
    """True if the database rejects the statement."""
    try:
        # A savepoint, so the failure does not spoil the outer transaction
        with conn.begin_nested():
            run(conn, sql, **values)
    except DBAPIError:
        return True
    return False


def add_campaign(conn, campaign_id="CMP1"):
    run(conn, "INSERT INTO campaign.campaigns (campaign_id, name, cluster_run_id, cluster_id, hypothesis, channel, "
              "created_by, trace_id) VALUES (:id, 'Test', :run, 1, 'An idea', 'EMAIL', 'manager', 't1')",
        id=campaign_id, run=RUN)


def add_variant(conn, label="A", campaign_id="CMP1"):
    run(conn, "INSERT INTO campaign.variants (variant_id, campaign_id, label, offer_id, language, body) "
              "VALUES (:v, :c, :label, 'OF05-I', 'English', 'Hello')", v=f"{campaign_id}-{label}", c=campaign_id, label=label)


def move(conn, status, campaign_id="CMP1"):
    run(conn, "UPDATE campaign.campaigns SET status = :s WHERE campaign_id = :c", s=status, c=campaign_id)


def test_campaign_must_start_as_draft(conn):
    assert refused(conn, "INSERT INTO campaign.campaigns (campaign_id, name, cluster_run_id, cluster_id, hypothesis, "
                         "channel, status, created_by, trace_id) VALUES ('X', 'T', :run, 1, 'h', 'EMAIL', 'APPROVED', 'm', 't')",
                   run=RUN)


def test_full_lifecycle_path_is_allowed(conn):
    add_campaign(conn)
    for status in ["PENDING_APPROVAL", "APPROVED", "SCHEDULED", "RUNNING", "PAUSED", "RUNNING", "COMPLETED"]:
        move(conn, status)
    assert run(conn, "SELECT status FROM campaign.campaigns").scalar_one() == "COMPLETED"


def test_illegal_status_changes_are_refused(conn):
    add_campaign(conn)
    # A draft cannot jump to approved
    assert refused(conn, "UPDATE campaign.campaigns SET status = 'APPROVED'")
    for status in ["PENDING_APPROVAL", "APPROVED", "SCHEDULED", "RUNNING", "COMPLETED"]:
        move(conn, status)
    # A completed campaign is final
    assert refused(conn, "UPDATE campaign.campaigns SET status = 'RUNNING'")


def test_rejected_campaign_can_be_revised(conn):
    add_campaign(conn)
    move(conn, "PENDING_APPROVAL")
    move(conn, "REJECTED")
    move(conn, "DRAFT")
    run(conn, "UPDATE campaign.campaigns SET name = 'Revised'")


def test_draft_can_be_edited_but_a_submitted_campaign_is_frozen(conn):
    add_campaign(conn)
    run(conn, "UPDATE campaign.campaigns SET name = 'New name'")
    move(conn, "PENDING_APPROVAL")
    assert refused(conn, "UPDATE campaign.campaigns SET name = 'Sneaky change'")
    assert refused(conn, "UPDATE campaign.campaigns SET control_share = 0")


def test_campaign_cannot_be_deleted(conn):
    add_campaign(conn)
    assert refused(conn, "DELETE FROM campaign.campaigns")


def test_control_share_is_limited(conn):
    assert refused(conn, "INSERT INTO campaign.campaigns (campaign_id, name, cluster_run_id, cluster_id, hypothesis, "
                         "channel, control_share, created_by, trace_id) VALUES ('X', 'T', :run, 1, 'h', 'EMAIL', 0.9, 'm', 't')",
                   run=RUN)


def test_variants_can_change_only_while_draft(conn):
    add_campaign(conn)
    add_variant(conn, "A")
    run(conn, "UPDATE campaign.variants SET body = 'Edited'")
    move(conn, "PENDING_APPROVAL")
    assert refused(conn, "UPDATE campaign.variants SET body = 'Sneaky'")
    assert refused(conn, "DELETE FROM campaign.variants")
    assert refused(conn, "INSERT INTO campaign.variants (variant_id, campaign_id, label, offer_id, language, body) "
                         "VALUES ('CMP1-B', 'CMP1', 'B', 'OF05-I', 'English', 'Late addition')")


def test_one_variant_per_label(conn):
    add_campaign(conn)
    add_variant(conn, "A")
    assert refused(conn, "INSERT INTO campaign.variants (variant_id, campaign_id, label, offer_id, language, body) "
                         "VALUES ('OTHER', 'CMP1', 'A', 'OF05-I', 'English', 'Duplicate label')")


def test_only_approved_offers_can_be_attached(conn):
    add_campaign(conn)
    assert refused(conn, "INSERT INTO campaign.variants (variant_id, campaign_id, label, offer_id, language, body) "
                         "VALUES ('V', 'CMP1', 'A', 'OF99-FAKE', 'English', 'Hello')")


def test_only_one_open_approval_request_per_campaign(conn):
    add_campaign(conn)
    request = "INSERT INTO campaign.approvals (approval_id, campaign_id, requested_by, trace_id) VALUES (:a, 'CMP1', 'manager', 't')"
    run(conn, request, a="AP1")
    assert refused(conn, request, a="AP2")


def test_a_decision_needs_a_decider_and_an_approval_needs_a_frozen_copy(conn):
    add_campaign(conn)
    run(conn, "INSERT INTO campaign.approvals (approval_id, campaign_id, requested_by, trace_id) VALUES ('AP1', 'CMP1', 'm', 't')")
    # Approved without saying who
    assert refused(conn, "UPDATE campaign.approvals SET status = 'APPROVED', frozen = '{}'")
    # Approved by someone, but nothing frozen
    assert refused(conn, "UPDATE campaign.approvals SET status = 'APPROVED', decided_by = 'approver', decided_at = now()")


def test_a_decided_approval_is_final(conn):
    add_campaign(conn)
    run(conn, "INSERT INTO campaign.approvals (approval_id, campaign_id, requested_by, trace_id) VALUES ('AP1', 'CMP1', 'm', 't')")
    run(conn, "UPDATE campaign.approvals SET status = 'APPROVED', decided_by = 'approver', decided_at = now(), "
              "frozen = '{\"offer\": \"OF05-I\"}'")
    assert refused(conn, "UPDATE campaign.approvals SET frozen = '{\"offer\": \"OF05-D20\"}'")
    assert refused(conn, "DELETE FROM campaign.approvals")


def test_frozen_audience_cannot_be_changed(conn):
    add_campaign(conn)
    run(conn, "INSERT INTO campaign.audience (campaign_id, customer_id, eligible, reasons) "
              "VALUES ('CMP1', 'CU000001', false, ARRAY['CONSENT_OPTED_OUT'])")
    assert refused(conn, "UPDATE campaign.audience SET eligible = true")
    assert refused(conn, "DELETE FROM campaign.audience")
