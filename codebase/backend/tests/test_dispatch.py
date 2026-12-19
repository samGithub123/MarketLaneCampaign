"""Dispatch safety: duplicates (SC06), recheck at send (SC05), crash and timeout (SC19), quiet hours, limits and budget (SC23)."""
# A transaction stand-in for the tests
from contextlib import contextmanager
# Real times
from datetime import datetime, timedelta, timezone

# The test framework
import pytest
# text() marks a string as SQL
from sqlalchemy import text

# The rolled-back connection and the approved-campaign helper
from tests.test_approval_flow import approved_campaign, conn, pending_campaign, remove_logged_refusals  # noqa: F401
# The code being tested
from app.core.config import settings
from app.modules.campaign_flow import FlowError
from app.modules.delivery import dispatch, recipients
from app.modules.delivery.providers import FixtureProvider, RejectedError, RetryableError, UnknownOutcomeError

# 12:00 in India on a fixed day, so quiet hours do not interfere
NOON = datetime(2026, 12, 19, 6, 30, tzinfo=timezone.utc)
PEER = "peer.one@gmail.com"


@pytest.fixture(autouse=True)
def allow_peer(monkeypatch):
    monkeypatch.setattr(settings, "live_recipient_allowlist", PEER)
    monkeypatch.setattr(settings, "max_send_attempts", 3)
    monkeypatch.setattr(settings, "max_demo_spend_inr", 500)


def tx_for(conn):
    # Each "transaction" is a savepoint inside the test's transaction
    @contextmanager
    def transaction():
        with conn.begin_nested():
            yield conn
    return transaction


def peer(conn, confirmed=True):
    who = recipients.register(conn, "Peer 1", PEER, 1, "manager", "trc_test")["recipient_id"]
    if confirmed:
        recipients.set_consent(conn, who, "OPTED_IN", "confirmation link", "trc_test")
    return who


def queued(conn, label="A"):
    who, campaign = peer(conn), approved_campaign()
    return who, campaign, dispatch.enqueue(conn, campaign, label, who, "trc_test", NOON)


def run(conn, provider, at=NOON):
    return dispatch.process_due(tx_for(conn), provider, at)


def state(conn, send_id):
    return conn.execute(text("SELECT state, hold_reason, attempts FROM delivery.sends WHERE send_id = :s"), {"s": send_id}).one()


def refusal(call):
    with pytest.raises(FlowError) as error:
        call()
    return error.value.reasons


def test_approved_copy_is_sent_once_and_marked_as_a_demonstration(conn):
    _, _, send = queued(conn)
    provider = FixtureProvider()
    assert run(conn, provider)[0]["state"] == "ACCEPTED"
    [message] = provider.sent
    assert message["to"] == PEER and message["subject"].startswith("[Classroom demonstration]")
    assert "Get 10% off Home Essentials." in message["body"] and "fictional" in message["body"]
    assert state(conn, send["send_id"]).attempts == 1
    # A second run has nothing to do
    assert run(conn, provider) == [] and len(provider.sent) == 1


def test_sc06_asking_twice_gives_one_logical_send(conn):
    who, campaign, first = queued(conn)
    again = dispatch.enqueue(conn, campaign, "A", who, "trc_again", NOON)
    assert again["duplicate"] is True and again["send_id"] == first["send_id"]
    assert conn.execute(text("SELECT count(*) FROM delivery.sends")).scalar_one() == 1


def test_an_unconfirmed_person_or_unapproved_campaign_cannot_be_queued(conn):
    who = peer(conn, confirmed=False)
    assert refusal(lambda: dispatch.enqueue(conn, approved_campaign(), "A", who, "t", NOON)) == ["NOT_CONFIRMED"]
    recipients.set_consent(conn, who, "OPTED_IN", "link", "t")
    assert refusal(lambda: dispatch.enqueue(conn, pending_campaign(), "A", who, "t", NOON)) == ["CAMPAIGN_NOT_APPROVED", "NO_APPROVED_MESSAGE"]


def test_sc05_opt_out_after_queueing_blocks_before_the_provider_call(conn):
    who, _, send = queued(conn)
    recipients.set_consent(conn, who, "OPTED_OUT", "opt-out link", "t")
    provider = FixtureProvider()
    assert run(conn, provider)[0]["state"] == "BLOCKED" and provider.sent == []
    assert state(conn, send["send_id"]).hold_reason == "OPTED_OUT"


def test_sc19_a_send_left_attempted_by_a_crash_is_never_resent(conn):
    _, _, send = queued(conn)
    # The worker claimed it and then "crashed" before recording anything
    provider = FixtureProvider()
    assert dispatch.claim_next(conn, provider, NOON, set())["state"] == "ATTEMPTED"
    assert run(conn, provider, NOON + timedelta(hours=1)) == [] and provider.sent == []


def test_a_timeout_is_not_retried(conn):
    _, _, send = queued(conn)
    provider = FixtureProvider([UnknownOutcomeError("timed out")])
    run(conn, provider)
    assert state(conn, send["send_id"]) == ("ATTEMPTED", "OUTCOME_UNKNOWN_DO_NOT_RESEND", 1)
    assert run(conn, provider, NOON + timedelta(hours=1)) == [] and provider.sent == []


def test_retries_are_bounded(conn):
    _, _, send = queued(conn)
    provider = FixtureProvider([RetryableError("busy")] * 5)
    for minutes in (0, 10, 20, 30, 40):
        run(conn, provider, NOON + timedelta(minutes=minutes))
    assert state(conn, send["send_id"]) == ("FAILED", "RETRIES_EXHAUSTED", 3)
    assert conn.execute(text("SELECT count(*) FROM delivery.attempts")).scalar_one() == 3


def test_a_rejection_is_final(conn):
    _, _, send = queued(conn)
    run(conn, FixtureProvider([RejectedError("no such mailbox")]))
    assert state(conn, send["send_id"]) == ("FAILED", "REJECTED", 1)


def test_quiet_hours_hold_the_message_until_morning(conn):
    _, _, send = queued(conn)
    # 23:00 in India
    night = datetime(2026, 12, 19, 17, 30, tzinfo=timezone.utc)
    provider = FixtureProvider()
    run(conn, provider, night)
    assert provider.sent == [] and state(conn, send["send_id"]).hold_reason == "QUIET_HOURS"
    # 08:00 in India the next day
    run(conn, provider, night + timedelta(hours=9))
    assert len(provider.sent) == 1


def test_sc23_an_exhausted_budget_keeps_the_message_queued(conn, monkeypatch):
    _, _, send = queued(conn)
    monkeypatch.setattr(settings, "max_demo_spend_inr", 0)
    provider = FixtureProvider()
    run(conn, provider)
    assert provider.sent == [] and state(conn, send["send_id"]) == ("QUEUED", "BUDGET_EXHAUSTED", 0)


def test_sc19_a_send_in_flight_already_counts_against_the_budget(conn, monkeypatch):
    who, _, _ = queued(conn)
    dispatch.enqueue(conn, approved_campaign(), "A", who, "t", NOON)
    provider = FixtureProvider()
    # Money for exactly one message
    monkeypatch.setattr(settings, "max_demo_spend_inr", provider.cost_per_send_inr)
    # The first is claimed but its answer is not recorded yet, as with a second worker running at the same time
    assert dispatch.claim_next(conn, provider, NOON, set())["state"] == "ATTEMPTED"
    assert dispatch.claim_next(conn, provider, NOON, set())["reasons"] == ["BUDGET_EXHAUSTED"]


def test_the_weekly_cap_counts_across_campaigns(conn):
    who = peer(conn)
    first, second, third = approved_campaign(), approved_campaign(), approved_campaign()
    dispatch.enqueue(conn, first, "A", who, "t", NOON)
    dispatch.enqueue(conn, second, "A", who, "t", NOON)
    assert refusal(lambda: dispatch.enqueue(conn, third, "A", who, "t", NOON)) == ["FREQUENCY_CAP_REACHED"]


def test_a_route_without_a_scale_verdict_is_labelled_a_fixture(conn):
    _, _, send = queued(conn)
    assert conn.execute(text("SELECT routing FROM delivery.sends")).scalar_one() == "FIXTURE"
