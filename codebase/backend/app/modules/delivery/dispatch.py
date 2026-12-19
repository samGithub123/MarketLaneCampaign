"""Queue and send approved messages to registered test recipients, safely.

Rules:
- Only copy frozen by an approval is sent, and only to a confirmed, allowlisted person with that persona.
- One logical send per campaign, person, message and week, however often it is asked for (SC06).
- The send is marked ATTEMPTED and saved BEFORE the provider is called, so a crash or restart cannot
  cause a second copy (SC19). An unknown outcome is never resent automatically.
- Everything is checked again immediately before the provider call (SC05).
- Retries and spend are bounded; when the budget is used up, sends wait in the queue (SC23).
"""
# Stable IDs
import hashlib
# Times the provider call
import time
# Real dates and time zones
from datetime import datetime, timedelta, timezone

# text() marks a string as SQL
from sqlalchemy import text

# Limits and settings
from app.core.config import settings
# The refusal type and the business clock
from app.modules.campaign_flow import FlowError, experiment_start
# Quiet-hours helpers
from app.modules.eligibility import business_time, next_allowed_time
# Offer and stock check
from app.modules import offers
# The registry and the provider errors
from app.modules.delivery import recipients
from app.modules.delivery.providers import RejectedError, RetryableError, UnknownOutcomeError

# Policy P02: at most 2 promotions per person per rolling 7 days
CAP, CAP_DAYS = 2, 7
# Policy quiet hours in the recipient's business time (Asia/Kolkata)
QUIET_START, QUIET_END = 22, 8
# Campaign states whose frozen copy may be sent
SENDABLE = ("APPROVED", "SCHEDULED", "RUNNING")
# Written at the top and bottom of every live message
PREFIX = "[Classroom demonstration]"
NOTICE = "This is a student project. The offer is fictional and cannot be redeemed. No purchase or payment is involved."


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def lock_person(conn, recipient_id: str) -> None:
    # Two workers cannot count and queue for the same person at once
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtext(:r))"), {"r": recipient_id})


def recent_sends(conn, recipient_id: str, at: datetime, states: tuple, skip: str = "") -> int:
    # Messages to this person in the last 7 days, in the given states
    return conn.execute(text("SELECT count(*) FROM delivery.sends WHERE recipient_id = :r AND send_id <> :skip "
                             "AND state = ANY(:states) AND queued_at > :since"),
                        {"r": recipient_id, "skip": skip, "states": list(states), "since": at - timedelta(days=CAP_DAYS)}).scalar_one()


def campaign_problems(conn, campaign_id: str, label: str) -> tuple:
    """The approved snapshot for this message, and why it may not be sent."""
    campaign = conn.execute(text("SELECT * FROM campaign.campaigns WHERE campaign_id = :c"), {"c": campaign_id}).first()
    if campaign is None:
        return None, None, ["UNKNOWN_CAMPAIGN"]
    snapshot = conn.execute(text("SELECT * FROM campaign.message_snapshots WHERE variant_id = :v ORDER BY version DESC LIMIT 1"),
                            {"v": f"{campaign_id}-{label}"}).first()
    problems = [] if campaign.status in SENDABLE else ["CAMPAIGN_NOT_APPROVED"]
    if snapshot is None:
        return campaign, None, problems + ["NO_APPROVED_MESSAGE"]
    if snapshot.channel != "EMAIL":
        problems.append("WRONG_CHANNEL")
    # The fictional offer lives on the lab's business clock, not on today's date
    start = experiment_start(conn)
    problems += offers.check_offer(snapshot.offer_id, start, until=start, conn=conn).reasons
    return campaign, snapshot, problems


def routing_for(conn, campaign_id: str, label: str) -> str:
    # Only a SCALE verdict for this exact message may be called a supported winner; everything else is a fixture route
    won = conn.execute(text(
        "SELECT count(*) FROM experiment.decisions d JOIN experiment.plans p ON p.experiment_id = d.experiment_id "
        "AND p.version = d.experiment_version WHERE p.campaign_id = :c AND d.status = 'SCALE' AND d.supported_winner = :l"),
        {"c": campaign_id, "l": label}).scalar_one()
    return "SUPPORTED_WINNER" if won else "FIXTURE"


def enqueue(conn, campaign_id: str, label: str, recipient_id: str, trace_id: str, at: datetime | None = None) -> dict:
    """Put one message in the queue. Asking again returns the same send."""
    at = at or now_utc()
    lock_person(conn, recipient_id)
    # One logical send per campaign, person, message and calendar week
    year, week, _ = at.isocalendar()
    key = f"{campaign_id}|{recipient_id}|{label}|{year}-W{week:02d}"
    existing = conn.execute(text("SELECT send_id, state FROM delivery.sends WHERE idempotency_key = :k"), {"k": key}).first()
    if existing:
        return {"send_id": existing.send_id, "state": existing.state, "duplicate": True}
    campaign, snapshot, problems = campaign_problems(conn, campaign_id, label)
    problems += recipients.send_problems(conn, recipient_id)
    # The person must stand in for this campaign's customer group
    if campaign is not None and not conn.execute(text("SELECT count(*) FROM delivery.personas WHERE recipient_id = :r AND cluster_id = :g"),
                                                 {"r": recipient_id, "g": campaign.cluster_id}).scalar_one():
        problems.append("WRONG_PERSONA")
    if recent_sends(conn, recipient_id, at, ("QUEUED", "ATTEMPTED", "ACCEPTED", "DELIVERED")) >= CAP:
        problems.append("FREQUENCY_CAP_REACHED")
    if problems:
        raise FlowError(409, "This message may not be queued", problems)
    send_id = "SND-" + hashlib.sha256(key.encode()).hexdigest()[:12]
    conn.execute(text("INSERT INTO delivery.sends (send_id, idempotency_key, campaign_id, recipient_id, snapshot_id, variant_label, "
                      "routing, queued_at, next_attempt_at, trace_id) VALUES (:s, :k, :c, :r, :snap, :l, :route, :at, :at, :t)"),
                 {"s": send_id, "k": key, "c": campaign_id, "r": recipient_id, "snap": snapshot.snapshot_id, "l": label,
                  "route": routing_for(conn, campaign_id, label), "at": at, "t": trace_id})
    return {"send_id": send_id, "state": "QUEUED", "duplicate": False}


def render(snapshot, footer: str = "") -> tuple[str, str]:
    """The exact approved wording, marked as a classroom demonstration."""
    subject = f"{PREFIX} {snapshot.subject or 'MarketLane'}"
    body = f"{PREFIX}\n\n{snapshot.body}\n\n{NOTICE}" + (f"\n\n{footer}" if footer else "")
    return subject, body


def mark(conn, send_id: str, state: str, hold_reason: str | None = None, next_attempt_at=None) -> None:
    conn.execute(text("UPDATE delivery.sends SET state = :s, hold_reason = :h, next_attempt_at = COALESCE(:n, next_attempt_at) "
                      "WHERE send_id = :id"), {"s": state, "h": hold_reason, "n": next_attempt_at, "id": send_id})


def money_committed(conn, provider) -> float:
    """Money already spent, plus money reserved by sends whose provider call has not been recorded yet."""
    # One worker at a time checks the budget, until its claim is saved (SC19)
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtext('delivery-budget'))"))
    spent = float(conn.execute(text("SELECT COALESCE(sum(cost_inr), 0) FROM delivery.attempts")).scalar_one())
    # In flight (or left by a crash): marked ATTEMPTED with no record of that attempt yet
    pending = conn.execute(text("SELECT count(*) FROM delivery.sends s WHERE s.state = 'ATTEMPTED' AND NOT EXISTS "
                                "(SELECT 1 FROM delivery.attempts a WHERE a.send_id = s.send_id AND a.attempt_number = s.attempts)")).scalar_one()
    return spent + pending * provider.cost_per_send_inr


def claim_next(conn, provider, at: datetime, skip: set) -> dict | None:
    """Take one due send, check it again, and mark it ATTEMPTED. Returns None when nothing is due."""
    # SKIP LOCKED: two workers never take the same row
    send = conn.execute(text("SELECT * FROM delivery.sends WHERE state = 'QUEUED' AND next_attempt_at <= :at "
                             "AND NOT (send_id = ANY(:skip)) ORDER BY queued_at, send_id LIMIT 1 FOR UPDATE SKIP LOCKED"),
                        {"at": at, "skip": list(skip)}).first()
    if send is None:
        return None
    lock_person(conn, send.recipient_id)
    # Everything is checked again now: consent may have changed since it was queued (SC05)
    _, snapshot, problems = campaign_problems(conn, send.campaign_id, send.variant_label)
    problems += recipients.send_problems(conn, send.recipient_id)
    if recent_sends(conn, send.recipient_id, at, ("ATTEMPTED", "ACCEPTED", "DELIVERED"), send.send_id) >= CAP:
        problems.append("FREQUENCY_CAP_REACHED")
    if snapshot is not None and snapshot.snapshot_id != send.snapshot_id:
        problems.append("MESSAGE_CHANGED")
    if problems:
        mark(conn, send.send_id, "BLOCKED", ",".join(problems))
        return {"send_id": send.send_id, "state": "BLOCKED", "reasons": problems}
    # Quiet hours: wait, with a visible reason
    local = business_time(at)
    allowed = next_allowed_time(local, QUIET_START, QUIET_END)
    if allowed != local:
        mark(conn, send.send_id, "QUEUED", "QUIET_HOURS", at + (allowed - local))
        return {"send_id": send.send_id, "state": "QUEUED", "reasons": ["QUIET_HOURS"]}
    # Budget: stay queued rather than overspend
    if money_committed(conn, provider) + provider.cost_per_send_inr > settings.max_demo_spend_inr + 1e-9:
        mark(conn, send.send_id, "QUEUED", "BUDGET_EXHAUSTED")
        return {"send_id": send.send_id, "state": "QUEUED", "reasons": ["BUDGET_EXHAUSTED"]}
    conn.execute(text("UPDATE delivery.sends SET state = 'ATTEMPTED', attempts = attempts + 1, hold_reason = NULL WHERE send_id = :s"),
                 {"s": send.send_id})
    to = recipients.get(conn, send.recipient_id).destination
    return {"send_id": send.send_id, "state": "ATTEMPTED", "to": to, "snapshot": snapshot, "key": send.idempotency_key,
            "recipient_id": send.recipient_id,
            "attempt": send.attempts + 1, "trace_id": send.trace_id}


def record_attempt(conn, job: dict, provider, outcome: str, message_id, error, latency_ms: int, at: datetime) -> str:
    """Log the provider call and move the send to its new state."""
    conn.execute(text("INSERT INTO delivery.attempts (send_id, attempt_number, provider, outcome, provider_message_id, error, latency_ms, "
                      "cost_inr, attempted_at, trace_id) VALUES (:s, :n, :p, :o, :m, :e, :l, :c, :at, :t)"),
                 {"s": job["send_id"], "n": job["attempt"], "p": provider.name, "o": outcome, "m": message_id, "e": error,
                  "l": latency_ms, "c": provider.cost_per_send_inr, "at": at, "t": job["trace_id"]})
    if outcome == "ACCEPTED":
        conn.execute(text("UPDATE delivery.sends SET state = 'ACCEPTED', provider_message_id = :m, accepted_at = :at WHERE send_id = :s"),
                     {"m": message_id, "at": at, "s": job["send_id"]})
        return "ACCEPTED"
    if outcome == "UNKNOWN":
        # Left as ATTEMPTED for a person to check: resending could deliver it twice
        mark(conn, job["send_id"], "ATTEMPTED", "OUTCOME_UNKNOWN_DO_NOT_RESEND")
        return "ATTEMPTED"
    if outcome == "RETRY" and job["attempt"] < settings.max_send_attempts:
        # Wait longer after each failure: 1, 2, 4 minutes
        mark(conn, job["send_id"], "QUEUED", "RETRY_LATER", at + timedelta(minutes=2 ** (job["attempt"] - 1)))
        return "QUEUED"
    mark(conn, job["send_id"], "FAILED", "REJECTED" if outcome == "REJECTED" else "RETRIES_EXHAUSTED")
    return "FAILED"


def process_due(transaction, provider, at: datetime | None = None, footer=lambda job: "") -> list:
    """Send everything that is due. `transaction()` opens a transaction that saves when it ends."""
    at, results, seen = at or now_utc(), [], set()
    while True:
        # First transaction: claim and mark ATTEMPTED, so it is saved before anything is sent
        with transaction() as conn:
            job = claim_next(conn, provider, at, seen)
        if job is None:
            return results
        seen.add(job["send_id"])
        if job["state"] != "ATTEMPTED":
            results.append(job)
            continue
        subject, body = render(job["snapshot"], footer(job))
        started, message_id, error = time.monotonic(), None, None
        try:
            message_id, outcome = provider.send(job["to"], subject, body, job["key"]), "ACCEPTED"
        except RetryableError as problem:
            outcome, error = "RETRY", str(problem)[:200]
        except RejectedError as problem:
            outcome, error = "REJECTED", str(problem)[:200]
        except (UnknownOutcomeError, TimeoutError) as problem:
            outcome, error = "UNKNOWN", str(problem)[:200]
        # Second transaction: what the provider said
        with transaction() as conn:
            state = record_attempt(conn, job, provider, outcome, message_id, error, int((time.monotonic() - started) * 1000), at)
        results.append({"send_id": job["send_id"], "state": state, "reasons": [] if state == "ACCEPTED" else [outcome]})
