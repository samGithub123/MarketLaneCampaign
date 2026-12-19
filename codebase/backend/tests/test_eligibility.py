"""Eligibility rules, tested on the real data. SC03, SC04, SC07 and SC14."""
# Date and time tools
from datetime import datetime, timezone

# The test framework
import pytest
# text() marks a string as SQL
from sqlalchemy import text

# The code being tested
# Gives each test empty campaign tables
from tests.conftest import clean_slate
from app.modules.eligibility import eligibility, reserve
# The database connection
from app.db.session import engine

# A time inside allowed hours, and one inside quiet hours
NOON = datetime(2026, 1, 5, 10, 0)
NIGHT = datetime(2026, 1, 5, 23, 0)
# Nothing blocks a customer when these three conditions all hold
CLEAN = ("c.channel = 'EMAIL' AND c.status = 'OPTED_IN' "
         "AND NOT EXISTS (SELECT 1 FROM source.suppression_list s WHERE s.customer_id = c.customer_id) "
         "AND NOT EXISTS (SELECT 1 FROM source.support_tickets t WHERE t.customer_id = c.customer_id "
         "AND NULLIF(t.resolved_at, '') IS NULL)")


@pytest.fixture
def conn():
    """Everything a test saves is rolled back."""
    with engine.connect() as connection:
        transaction = connection.begin()
        # Ignore anything saved by real use; undone with the rollback
        clean_slate(connection)
        yield connection
        transaction.rollback()


def pick(conn, where: str) -> str:
    """The first customer whose EMAIL consent row matches the condition."""
    return conn.execute(text(
        f"SELECT c.customer_id FROM source.channel_consents c WHERE {where} ORDER BY c.customer_id LIMIT 1"
    )).scalar_one()


def test_clean_customer_is_allowed(conn):
    customer = pick(conn, CLEAN)
    result = eligibility(customer, "EMAIL", NOON, conn=conn)
    assert result.allowed and result.reasons == () and result.send_at == NOON


def test_sc03_opt_out_blocks_that_channel_only(conn):
    customer = pick(conn, CLEAN)
    # The customer opts out of email a day earlier
    conn.execute(text("INSERT INTO campaign.consent_updates (customer_id, channel, status, effective_at, trace_id) "
                      "VALUES (:c, 'EMAIL', 'OPTED_OUT', '2026-01-04 09:00', 't1')"), {"c": customer})
    assert eligibility(customer, "EMAIL", NOON, conn=conn).reasons == ("CONSENT_OPTED_OUT",)


def test_sc03_unknown_consent_is_not_consent(conn):
    customer = pick(conn, "c.channel = 'EMAIL' AND c.status = 'UNKNOWN'")
    assert "CONSENT_UNKNOWN" in eligibility(customer, "EMAIL", NOON, conn=conn).reasons


def test_sc03_a_preferred_channel_does_not_grant_permission(conn):
    # The customer prefers email, but did not opt in to it
    customer = pick(conn, "c.channel = 'EMAIL' AND c.status <> 'OPTED_IN' AND EXISTS ("
                          "SELECT 1 FROM source.customer_preferences p WHERE p.customer_id = c.customer_id "
                          "AND p.preferred_channel = 'EMAIL')")
    assert not eligibility(customer, "EMAIL", NOON, conn=conn).allowed


def test_sc04_open_support_case_blocks_promotion(conn):
    customer = pick(conn, "c.channel = 'EMAIL' AND c.status = 'OPTED_IN' "
                          "AND NOT EXISTS (SELECT 1 FROM source.suppression_list s WHERE s.customer_id = c.customer_id) "
                          "AND EXISTS (SELECT 1 FROM source.support_tickets t WHERE t.customer_id = c.customer_id "
                          "AND NULLIF(t.resolved_at, '') IS NULL)")
    assert eligibility(customer, "EMAIL", NOON, conn=conn).reasons == ("OPEN_SUPPORT_TICKET",)


def test_complaint_suppression_blocks_every_channel(conn):
    customer = conn.execute(text("SELECT customer_id FROM source.suppression_list WHERE channel = 'ALL' "
                                 "ORDER BY customer_id LIMIT 1")).scalar_one()
    for channel in ("EMAIL", "PUSH"):
        assert "SUPPRESSED_COMPLAINT" in eligibility(customer, channel, NOON, conn=conn).reasons


def test_sc14_night_send_is_queued_to_morning(conn):
    customer = pick(conn, CLEAN)
    result = eligibility(customer, "EMAIL", NIGHT, conn=conn)
    assert result.allowed and result.queued_reason == "QUIET_HOURS"
    assert result.send_at == datetime(2026, 1, 6, 8, 0)


def test_early_morning_send_waits_until_the_same_morning(conn):
    customer = pick(conn, CLEAN)
    assert eligibility(customer, "EMAIL", datetime(2026, 1, 5, 3, 0), conn=conn).send_at == datetime(2026, 1, 5, 8, 0)


def test_time_with_a_zone_is_read_as_kolkata_time(conn):
    customer = pick(conn, CLEAN)
    # 04:30 UTC is 10:00 in Kolkata
    result = eligibility(customer, "EMAIL", datetime(2026, 1, 5, 4, 30, tzinfo=timezone.utc), conn=conn)
    assert result.send_at == NOON


def test_sc07_third_promotion_in_seven_days_is_refused(conn):
    customer = pick(conn, CLEAN)
    first, first_id = reserve(customer, "EMAIL", "CAMPAIGN-1", datetime(2026, 1, 5, 10, 0), "t1", conn=conn)
    second, _ = reserve(customer, "EMAIL", "CAMPAIGN-2", datetime(2026, 1, 6, 10, 0), "t2", conn=conn)
    third, third_id = reserve(customer, "EMAIL", "CAMPAIGN-3", datetime(2026, 1, 7, 10, 0), "t3", conn=conn)
    assert first.allowed and second.allowed
    assert third.reasons == ("FREQUENCY_CAP_REACHED",) and third_id is None
    # Eight days after the first, that one has left the window
    later, _ = reserve(customer, "EMAIL", "CAMPAIGN-4", datetime(2026, 1, 13, 10, 0), "t4", conn=conn)
    assert later.allowed


def test_released_reservation_frees_the_allowance(conn):
    customer = pick(conn, CLEAN)
    reserve(customer, "EMAIL", "CAMPAIGN-1", datetime(2026, 1, 5, 10, 0), "t1", conn=conn)
    reserve(customer, "EMAIL", "CAMPAIGN-2", datetime(2026, 1, 6, 10, 0), "t2", conn=conn)
    conn.execute(text("UPDATE campaign.contact_reservations SET status = 'RELEASED' "
                      "WHERE campaign_id = 'CAMPAIGN-1'"))
    assert reserve(customer, "EMAIL", "CAMPAIGN-3", datetime(2026, 1, 7, 10, 0), "t3", conn=conn)[0].allowed


def test_simulated_reservations_do_not_use_up_the_live_allowance(conn):
    customer = pick(conn, CLEAN)
    reserve(customer, "EMAIL", "CAMPAIGN-1", NOON, "t1", conn=conn)
    reserve(customer, "EMAIL", "CAMPAIGN-2", datetime(2026, 1, 6, 10, 0), "t2", conn=conn)
    assert eligibility(customer, "EMAIL", datetime(2026, 1, 7, 10, 0), mode="LIVE_TEST", conn=conn).allowed


def test_refused_customer_gets_no_reservation(conn):
    customer = pick(conn, "c.channel = 'EMAIL' AND c.status = 'UNKNOWN'")
    result, reservation_id = reserve(customer, "EMAIL", "CAMPAIGN-1", NOON, "t1", conn=conn)
    assert not result.allowed and reservation_id is None
    assert conn.execute(text("SELECT count(*) FROM campaign.contact_reservations")).scalar_one() == 0


def test_unknown_customer_and_channel_fail_closed(conn):
    assert eligibility("NOT-A-CUSTOMER", "EMAIL", NOON, conn=conn).reasons == ("UNKNOWN_CUSTOMER",)
    assert eligibility("CU000001", "SMS", NOON, conn=conn).reasons == ("INVALID_CHANNEL",)
