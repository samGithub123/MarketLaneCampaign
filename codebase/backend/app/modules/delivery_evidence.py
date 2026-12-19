"""Write the Phase 7 evidence: what really happened with real email, and the safety scenarios.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.delivery_evidence

It writes two files in evidence/live_integration_receipts/:
  live_send_receipt.md  the real Gmail sends and recipient actions, read from the database, with no names or addresses
  delivery_safety.md    SC05, SC06, SC15, SC16, SC17, SC19 and SC23 with a pretend provider, then rolled back
No email is sent by this script.
"""
# Turns values into readable text
import json
# A stand-in for the save-as-you-go transaction
from contextlib import contextmanager
# Fixed times for the rehearsal
from datetime import datetime, timedelta, timezone
# Path handles file locations
from pathlib import Path

# Builds the tables
import pandas as pd
# A fake browser for the link pages and the campaign API
from fastapi.testclient import TestClient
# text() marks a string as SQL
from sqlalchemy import text

# Limits and the allowlist
from app.core.config import settings
# Connection dependencies of both applications
from app.db.deps import get_conn, get_tx
from app.db.session import engine
from app.main import app
from app.public_main import app as public_app
# The Markdown table helper
from app.modules.analytics.choose_k import markdown
# Creates an approved campaign through the real API, and remembers what to clean from the audit log
from app.modules.experiment_evidence import MADE_IDS, TRACES, approved_campaign
from app.modules.campaign_flow import FlowError
from app.modules.delivery import dispatch, links, recipients
from app.modules.delivery.providers import FixtureProvider, RejectedError, RetryableError, UnknownOutcomeError

FOLDER = Path(__file__).resolve().parents[4] / "evidence" / "live_integration_receipts"
# 12:00 in India, inside the allowed sending hours
NOON = datetime(2026, 12, 19, 6, 30, tzinfo=timezone.utc)
# A made-up mailbox used only with the pretend provider
PEER = "marketlane.demo.peer@gmail.com"


def table(rows) -> str:
    # A Markdown table, or a note when there is nothing to show
    return markdown(pd.DataFrame([dict(r) for r in rows])) if rows else "_None recorded._"


def rows(conn, sql: str, **values) -> list:
    return conn.execute(text(sql), values).mappings().all()


def live_receipt(conn) -> str:
    """Only real (Gmail) activity; internal IDs only."""
    sends = "SELECT send_id FROM delivery.attempts WHERE provider = 'gmail'"
    out = ["# Live email receipt (redacted)", "",
           "Read from the database. Recipients appear only as internal IDs: no names, addresses, links or passwords. "
           "`ACCEPTED` means Gmail took the message; delivery and opening are **not** reported by Gmail and are never claimed.", "",
           "## Recipients", "", table(rows(conn, "SELECT recipient_id, consent_status, created_at FROM delivery.recipients ORDER BY created_at")), "",
           "## Consent history", "", table(rows(conn, "SELECT recipient_id, status, how, trace_id, changed_at FROM delivery.consent_log ORDER BY changed_at")), "",
           "## Logical sends made through Gmail", "",
           table(rows(conn, f"SELECT send_id, campaign_id, recipient_id, snapshot_id, variant_label, routing, mode, state, attempts, "
                            f"queued_at, accepted_at, trace_id FROM delivery.sends WHERE send_id IN ({sends}) ORDER BY queued_at")), "",
           "## Provider attempts (request and response)", "",
           "`provider_message_id` is the Message-ID this project put on the email; it can be searched for in the sending mailbox.", "",
           table(rows(conn, "SELECT send_id, attempt_number, provider, outcome, provider_message_id, latency_ms, cost_inr, attempted_at "
                            "FROM delivery.attempts WHERE provider = 'gmail' ORDER BY attempted_at")), "",
           "## What the recipient did", "",
           table(rows(conn, f"SELECT event_id, send_id, event_type, mode, occurred_at FROM delivery.events "
                            f"WHERE send_id IN ({sends}) ORDER BY occurred_at")), "",
           "## Audit trail", "",
           table(rows(conn, "SELECT occurred_at, action, outcome, reason_code, entity_id, trace_id FROM audit.trace_log "
                            "WHERE mode = 'LIVE_TEST' ORDER BY occurred_at")), "",
           "## Limits of this evidence", "",
           "- The links pointed at this computer (localhost) unless a tunnel address was set, so it does not show a message opened on another person's device.",
           "- Recipient-side screenshots are taken by hand; blur addresses and links before adding them here.", ""]
    return "\n".join(out)


def refused(call) -> str:
    # What a forbidden action answers
    try:
        call()
    except (FlowError, RejectedError) as error:
        return ", ".join(error.reasons) if isinstance(error, FlowError) else str(error)
    return "NOT REFUSED (a problem)"


def safety(conn) -> str:
    """Each scenario with a pretend provider, inside the transaction that is rolled back."""
    @contextmanager
    def tx():
        with conn.begin_nested():
            yield conn

    client = TestClient(app)
    campaigns = [approved_campaign(client, f"Evidence: delivery {n}", 1) for n in (1, 2, 3, 4)]
    out = ["# Delivery safety scenarios", "",
           "Run with a pretend provider (nothing left the computer), on the real campaign, consent and dispatch code, then rolled back. "
           "The two-worker check is in [concurrency_check.md](concurrency_check.md).", ""]

    def say(title: str, *lines: str) -> None:
        out.extend([f"## {title}", ""] + [f"- {line}" for line in lines] + [""])

    def state(send_id: str) -> str:
        r = conn.execute(text("SELECT state, hold_reason, attempts FROM delivery.sends WHERE send_id = :s"), {"s": send_id}).one()
        return f"{r.state} {r.hold_reason or ''} after {r.attempts} attempt(s)"

    def person(name: str, address: str) -> str:
        who = recipients.register(conn, name, address, 1, "manager", "trc_evidence")["recipient_id"]
        recipients.set_consent(conn, who, "OPTED_IN", "evidence rehearsal", "trc_evidence")
        return who

    def address(n: int) -> str:
        return f"marketlane.demo.{n}@gmail.com"

    settings.live_recipient_allowlist = ",".join([PEER] + [address(n) for n in range(1, 8)])

    say("SC16: a synthetic identity cannot reach the live route",
        f"Registering the seed customer's `.test` address: **{refused(lambda: recipients.register(conn, 'x', 'user000001@example.test', 1, 'manager', 't'))}**",
        f"Registering a `TEST_PUSH_` token: **{refused(lambda: recipients.register(conn, 'x', 'TEST_PUSH_000001', 1, 'manager', 't'))}**",
        f"Queueing a send to the synthetic customer CU000001: **{refused(lambda: dispatch.enqueue(conn, campaigns[0], 'A', 'CU000001', 't', NOON))}**")

    peer = person("Peer", PEER)
    again = recipients.register(conn, "Peer again", "Marketlane.Demo.Peer+two@googlemail.com", 3, "manager", "t")
    first = dispatch.enqueue(conn, campaigns[0], "A", peer, "trc_ev1", NOON)
    second = dispatch.enqueue(conn, campaigns[1], "A", peer, "trc_ev2", NOON)
    say("SC17: two personas, one mailbox",
        f"The same mailbox written another way (capitals, dots, `+tag`, googlemail) gave the same person: **{again['recipient_id'] == peer}**, "
        f"new person created: **{again['new_person']}**",
        f"Two campaigns queued ({first['send_id']}, {second['send_id']}); a third this week: "
        f"**{refused(lambda: dispatch.enqueue(conn, campaigns[2], 'A', peer, 't', NOON))}**")

    repeat = dispatch.enqueue(conn, campaigns[0], "A", peer, "trc_ev_repeat", NOON)
    provider = FixtureProvider([UnknownOutcomeError("timed out")])
    dispatch.process_due(tx, provider, NOON)
    dispatch.process_due(tx, provider, NOON + timedelta(hours=1))
    public_app.dependency_overrides[get_tx] = lambda: conn
    browser = TestClient(public_app)
    link = f"/l/{links.make_token('click', peer, second['send_id'])}"
    browser.post(link)
    browser.post(link)
    clicks = conn.execute(text("SELECT count(*) FROM delivery.events WHERE send_id = :s"), {"s": second["send_id"]}).scalar_one()
    say("SC06: timeout, repeated request and duplicate callback",
        f"Asking for the same send again returned the same one: **{repeat['duplicate']}** ({repeat['send_id']})",
        f"The send whose provider call timed out: **{state(first['send_id'])}**; a later run did not send it again "
        f"(messages accepted by the pretend provider: {len(provider.sent)}, both runs together)",
        f"The same click callback delivered twice: **{clicks} event** stored",
        "Gmail offers no webhooks, so the callback that can repeat is the recipient's link press.")

    quiet, gone, bad = person("Quiet", address(1)), person("Gone", address(2)), person("Bad", address(3))
    silent = dispatch.enqueue(conn, campaigns[0], "A", quiet, "t", NOON)
    leaving = dispatch.enqueue(conn, campaigns[0], "A", gone, "t", NOON)
    dispatch.process_due(tx, FixtureProvider(), NOON)
    held = dispatch.enqueue(conn, campaigns[1], "A", gone, "t", NOON)
    browser.post(f"/l/{links.make_token('optout', gone, leaving['send_id'])}")
    failing = dispatch.enqueue(conn, campaigns[0], "A", bad, "t", NOON)
    after = FixtureProvider([RejectedError("smtp 550")])
    dispatch.process_due(tx, after, NOON)
    none = conn.execute(text("SELECT count(*) FROM delivery.events WHERE send_id = :s"), {"s": silent["send_id"]}).scalar_one()
    say("SC15 and SC05: no response, rejection and opt-out are different states",
        f"Accepted, recipient did nothing: **{state(silent['send_id'])}**, {none} events (no delivery or open is assumed)",
        f"Refused by the provider: **{state(failing['send_id'])}**",
        f"Queued, then the person opted out: **{state(held['send_id'])}**",
        "A bounce that arrives after acceptance is only visible in the sending mailbox; this project does not read it and never sets DELIVERED or BOUNCED.")

    restart = person("Restart", address(4))
    crashed = dispatch.enqueue(conn, campaigns[0], "A", restart, "t", NOON)
    dispatch.claim_next(conn, FixtureProvider(), NOON, set())
    fresh = FixtureProvider()
    dispatch.process_due(tx, fresh, NOON + timedelta(hours=1))
    say("SC19: restart in the middle of a send",
        f"A worker stopped after marking the send and before recording the answer: **{state(crashed['send_id'])}**",
        f"Messages the restarted worker sent: **{len(fresh.sent)}** (a person must check the mailbox before anything is resent)")

    busy, poor = person("Busy", address(5)), person("Poor", address(6))
    limited = dispatch.enqueue(conn, campaigns[0], "A", busy, "t", NOON)
    throttled = FixtureProvider([RetryableError("smtp 421")] * 5)
    for minutes in (0, 10, 20, 30, 40):
        dispatch.process_due(tx, throttled, NOON + timedelta(minutes=minutes))
    broke = dispatch.enqueue(conn, campaigns[0], "A", poor, "t", NOON)
    keep, settings.max_demo_spend_inr = settings.max_demo_spend_inr, 0
    dispatch.process_due(tx, FixtureProvider(), NOON + timedelta(hours=1))
    settings.max_demo_spend_inr = keep
    cost = rows(conn, "SELECT attempt_number, outcome, error, cost_inr, attempted_at FROM delivery.attempts WHERE send_id = :s "
                      "ORDER BY attempt_number", s=limited["send_id"])
    say("SC23: provider limit and budget",
        f"Provider keeps answering \"try later\": **{state(limited['send_id'])}**, with waits of 1 and 2 minutes",
        f"Budget used up: **{state(broke['send_id'])}**",
        "Gmail costs nothing per message, so the cost below is the pretend provider's nominal INR 0.08. The model-call budget is Phase 8.")
    out.extend([table(cost), ""])
    return "\n".join(out)


def main() -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    with engine.connect() as conn:
        receipt = live_receipt(conn)
    # Refuse to write the file if any address slipped in
    with engine.connect() as conn:
        secret = [r.destination for r in conn.execute(text("SELECT destination FROM delivery.recipients"))] + [settings.gmail_address]
    if any(value and value.lower() in receipt.lower() for value in secret):
        raise SystemExit("stopped: an email address would have been written into the receipt")
    (FOLDER / "live_send_receipt.md").write_text(receipt, encoding="utf-8")

    allowed = settings.live_recipient_allowlist
    with engine.connect() as conn:
        transaction = conn.begin()
        app.dependency_overrides[get_tx] = lambda: conn
        app.dependency_overrides[get_conn] = lambda: conn
        try:
            (FOLDER / "delivery_safety.md").write_text(safety(conn), encoding="utf-8")
        finally:
            app.dependency_overrides.clear()
            public_app.dependency_overrides.clear()
            settings.live_recipient_allowlist = allowed
            transaction.rollback()
    # Refusals were logged on their own connection: remove the rows this run caused
    with engine.begin() as own:
        own.execute(text("DELETE FROM audit.trace_log WHERE entity_id = ANY(:ids) OR trace_id = ANY(:t)"), {"ids": MADE_IDS, "t": TRACES})
    print(f"written 2 files in {FOLDER}")


if __name__ == "__main__":
    main()
