"""The one place that decides whether a customer may be contacted.

Simulation, approval and live sending must all call eligibility(). It returns every reason a
customer is excluded, not just the first. Offer, stock and budget are checked once per campaign,
not per customer: see app/modules/offers.py. Checks on the destination (live recipients only)
come in Phase 7.
"""
# Used to build reservation IDs
import uuid
# dataclass writes the boilerplate for a small record type
from dataclasses import dataclass
# Date and time tools
from datetime import datetime, timedelta, timezone

# text() marks a string as SQL
from sqlalchemy import text

# The shared database connection
from app.db.session import engine

# The two channels messages can use
CHANNELS = ("EMAIL", "PUSH")
# India has no daylight saving, so a fixed offset of +5:30 is Asia/Kolkata
IST = timezone(timedelta(hours=5, minutes=30))
# Policy P02: at most this many promotions per customer and channel...
FREQUENCY_CAP = 2
# ...in any rolling window of this length
CAP_WINDOW = timedelta(days=7)
# Quiet hours used when a customer has no stored preference
DEFAULT_QUIET_START, DEFAULT_QUIET_END = 22, 8


# frozen=True: the answer cannot be changed after it is made
@dataclass(frozen=True)
class Eligibility:
    # Yes or no
    allowed: bool
    # Why the customer is excluded; empty when allowed
    reasons: tuple[str, ...]
    # When the message may go out (business clock); empty when excluded
    send_at: datetime | None = None
    # Set when the send was moved to a later time, for example "QUIET_HOURS"
    queued_reason: str | None = None


def business_time(at: datetime) -> datetime:
    """Business clock time (Asia/Kolkata) without a time zone label."""
    # Convert a time that carries a zone, then drop the label
    if at.tzinfo is not None:
        at = at.astimezone(IST)
    return at.replace(tzinfo=None)


def next_allowed_time(at: datetime, quiet_start: int, quiet_end: int) -> datetime:
    """`at` itself, or the moment quiet hours end if `at` falls inside them."""
    # Quiet hours that cross midnight (22 to 8) versus within one day (13 to 15)
    crosses_midnight = quiet_start > quiet_end
    in_quiet = (at.hour >= quiet_start or at.hour < quiet_end) if crosses_midnight \
        else quiet_start <= at.hour < quiet_end
    if not in_quiet:
        return at
    # The next time the clock reads the quiet end hour
    end = at.replace(hour=quiet_end, minute=0, second=0, microsecond=0)
    return end if end > at else end + timedelta(days=1)


def eligibility(customer_id: str, channel: str, at: datetime, mode: str = "SIMULATED", conn=None) -> Eligibility:
    """May this customer be sent a promotion on this channel at this time?"""
    # Use the caller's connection (tests use one that is rolled back), or open one
    if conn is not None:
        return _check(conn, customer_id, channel, at, mode)
    with engine.connect() as own:
        return _check(own, customer_id, channel, at, mode)


def _check(conn, customer_id: str, channel: str, at: datetime, mode: str) -> Eligibility:
    # Unknown channel: refuse (fail closed)
    if channel not in CHANNELS:
        return Eligibility(False, ("INVALID_CHANNEL",))

    # The customer and their quiet hours, in one query
    person = conn.execute(text(
        "SELECT p.quiet_start_hour, p.quiet_end_hour FROM source.customers c "
        "LEFT JOIN source.customer_preferences p USING (customer_id) WHERE c.customer_id = :c"),
        {"c": customer_id}).first()
    # Not a registered customer: refuse
    if person is None:
        return Eligibility(False, ("UNKNOWN_CUSTOMER",))

    # Quiet hours: move the send to when they end
    start = person.quiet_start_hour if person.quiet_start_hour is not None else DEFAULT_QUIET_START
    end = person.quiet_end_hour if person.quiet_end_hour is not None else DEFAULT_QUIET_END
    at = business_time(at)
    send_at = next_allowed_time(at, start, end)
    queued_reason = "QUIET_HOURS" if send_at != at else None

    # Every check below is made at the time the message would actually go out
    params = {"c": customer_id, "ch": channel, "t": send_at}
    reasons = []

    # Consent: the newest change already in effect, from the loaded data or from later updates
    consent = conn.execute(text(
        "SELECT status FROM ("
        "  SELECT status, effective_at::timestamp AS effective_at, 0 AS newer FROM source.channel_consents"
        "  WHERE customer_id = :c AND channel = :ch"
        "  UNION ALL"
        "  SELECT status, effective_at, 1 FROM campaign.consent_updates"
        "  WHERE customer_id = :c AND channel = :ch) x "
        "WHERE effective_at <= :t ORDER BY effective_at DESC, newer DESC LIMIT 1"), params).scalar()
    # Only OPTED_IN on this exact channel passes; a stated preference or UNKNOWN is not consent
    if consent is None:
        reasons.append("NO_CONSENT_RECORD")
    elif consent != "OPTED_IN":
        reasons.append(f"CONSENT_{consent}")

    # Suppression: a block on this channel, or on ALL channels
    for (reason,) in conn.execute(text(
            "SELECT reason FROM source.suppression_list WHERE customer_id = :c "
            "AND channel IN (:ch, 'ALL') AND effective_at::timestamp <= :t ORDER BY reason"), params):
        reasons.append(f"SUPPRESSED_{reason}")

    # Support case still open: no promotion, handle the service issue first
    open_case = conn.execute(text(
        "SELECT 1 FROM source.support_tickets WHERE customer_id = :c AND opened_at::timestamp <= :t "
        "AND (NULLIF(resolved_at, '') IS NULL OR NULLIF(resolved_at, '')::timestamp > :t) LIMIT 1"),
        params).first()
    if open_case:
        reasons.append("OPEN_SUPPORT_TICKET")

    # Frequency cap: reservations in the last 7 days (other campaigns included)
    window = {**params, "since": send_at - CAP_WINDOW, "mode": mode}
    used = conn.execute(text(
        "SELECT count(*) FROM campaign.contact_reservations WHERE customer_id = :c AND channel = :ch "
        "AND mode = CAST(:mode AS audit.mode) AND status <> 'RELEASED' "
        "AND scheduled_for > :since AND scheduled_for <= :t"), window).scalar_one()
    # Contacts already made before the experiment count too (simulated history only)
    if mode == "SIMULATED":
        used += conn.execute(text(
            "SELECT count(*) FROM source.campaign_deliveries d JOIN source.message_variants v USING (variant_id) "
            "WHERE d.customer_id = :c AND v.channel = :ch "
            "AND d.sent_at::timestamp > :since AND d.sent_at::timestamp <= :t"), window).scalar_one()
    if used >= FREQUENCY_CAP:
        reasons.append("FREQUENCY_CAP_REACHED")

    # Allowed only when nothing excluded the customer
    allowed = not reasons
    return Eligibility(allowed, tuple(reasons), send_at if allowed else None, queued_reason if allowed else None)


def eligibility_many(customer_ids, channel: str, at: datetime, mode: str = "SIMULATED", conn=None) -> dict[str, Eligibility]:
    """eligibility() for many customers at once, using a few queries instead of a few per customer.

    The answers are identical to calling eligibility() for each customer (a test checks this).
    """
    # Use the caller's connection, or open one
    if conn is not None:
        return _check_many(conn, customer_ids, channel, at, mode)
    with engine.connect() as own:
        return _check_many(own, customer_ids, channel, at, mode)


def _check_many(conn, customer_ids, channel: str, at: datetime, mode: str) -> dict[str, Eligibility]:
    # Each customer once, in the order given
    ids = list(dict.fromkeys(customer_ids))
    # Unknown channel: refuse everyone
    if channel not in CHANNELS:
        return {cid: Eligibility(False, ("INVALID_CHANNEL",)) for cid in ids}

    # Which customers exist, and their quiet hours
    at = business_time(at)
    people = {row.customer_id: row for row in conn.execute(text(
        "SELECT c.customer_id, p.quiet_start_hour, p.quiet_end_hour FROM source.customers c "
        "LEFT JOIN source.customer_preferences p USING (customer_id) WHERE c.customer_id = ANY(:ids)"), {"ids": ids})}
    # The moment each message would go out
    send_at, queued = {}, {}
    for cid, person in people.items():
        start = person.quiet_start_hour if person.quiet_start_hour is not None else DEFAULT_QUIET_START
        end = person.quiet_end_hour if person.quiet_end_hour is not None else DEFAULT_QUIET_END
        send_at[cid] = next_allowed_time(at, start, end)
        queued[cid] = "QUIET_HOURS" if send_at[cid] != at else None

    # One row per customer and time, used by every query below
    known = list(people)
    times = "WITH q AS (SELECT * FROM unnest(CAST(:ids AS text[]), CAST(:ts AS timestamp[])) AS q(customer_id, t)) "
    params = {"ids": known, "ts": [send_at[cid] for cid in known], "ch": channel, "mode": mode, "win": CAP_WINDOW}
    reasons = {cid: [] for cid in known}

    # Consent: the newest change already in effect, per customer
    consent = {row.customer_id: row.status for row in conn.execute(text(
        times + "SELECT DISTINCT ON (q.customer_id) q.customer_id, x.status FROM q JOIN ("
        "  SELECT customer_id, status, effective_at::timestamp AS effective_at, 0 AS newer"
        "  FROM source.channel_consents WHERE channel = :ch"
        "  UNION ALL SELECT customer_id, status, effective_at, 1 FROM campaign.consent_updates WHERE channel = :ch"
        ") x ON x.customer_id = q.customer_id AND x.effective_at <= q.t "
        "ORDER BY q.customer_id, x.effective_at DESC, x.newer DESC"), params)}
    for cid in known:
        if cid not in consent:
            reasons[cid].append("NO_CONSENT_RECORD")
        elif consent[cid] != "OPTED_IN":
            reasons[cid].append(f"CONSENT_{consent[cid]}")

    # Suppression on this channel or on ALL channels
    for row in conn.execute(text(
            times + "SELECT q.customer_id, s.reason FROM q JOIN source.suppression_list s "
            "ON s.customer_id = q.customer_id AND s.channel IN (:ch, 'ALL') AND s.effective_at::timestamp <= q.t "
            "ORDER BY q.customer_id, s.reason"), params):
        reasons[row.customer_id].append(f"SUPPRESSED_{row.reason}")

    # A support case still open
    for row in conn.execute(text(
            times + "SELECT DISTINCT q.customer_id FROM q JOIN source.support_tickets t "
            "ON t.customer_id = q.customer_id AND t.opened_at::timestamp <= q.t "
            "AND (NULLIF(t.resolved_at, '') IS NULL OR NULLIF(t.resolved_at, '')::timestamp > q.t)"), params):
        reasons[row.customer_id].append("OPEN_SUPPORT_TICKET")

    # Frequency cap: reservations, plus past contacts for simulated runs
    used = dict(conn.execute(text(
        times + "SELECT q.customer_id, count(*) FROM q JOIN campaign.contact_reservations r "
        "ON r.customer_id = q.customer_id AND r.channel = :ch AND r.mode = CAST(:mode AS audit.mode) "
        "AND r.status <> 'RELEASED' AND r.scheduled_for > q.t - CAST(:win AS interval) AND r.scheduled_for <= q.t "
        "GROUP BY q.customer_id"), params).all())
    if mode == "SIMULATED":
        for cid, count in conn.execute(text(
                times + "SELECT q.customer_id, count(*) FROM q JOIN source.campaign_deliveries d "
                "ON d.customer_id = q.customer_id AND d.sent_at::timestamp > q.t - CAST(:win AS interval) "
                "AND d.sent_at::timestamp <= q.t JOIN source.message_variants v "
                "ON v.variant_id = d.variant_id AND v.channel = :ch GROUP BY q.customer_id"), params):
            used[cid] = used.get(cid, 0) + count
    for cid in known:
        if used.get(cid, 0) >= FREQUENCY_CAP:
            reasons[cid].append("FREQUENCY_CAP_REACHED")

    # Assemble the answers in the order the customers were given
    answers = {}
    for cid in ids:
        if cid not in people:
            answers[cid] = Eligibility(False, ("UNKNOWN_CUSTOMER",))
        else:
            ok = not reasons[cid]
            answers[cid] = Eligibility(ok, tuple(reasons[cid]), send_at[cid] if ok else None, queued[cid] if ok else None)
    return answers


def reserve(customer_id: str, channel: str, campaign_id: str, at: datetime, trace_id: str,
            mode: str = "SIMULATED", conn=None) -> tuple[Eligibility, str | None]:
    """Check eligibility and, if allowed, reserve the contact in the same step."""
    if conn is None:
        # One transaction: the reservation is saved when the block ends
        with engine.begin() as own:
            return reserve(customer_id, channel, campaign_id, at, trace_id, mode, own)
    # Only one caller at a time per customer and channel, so two campaigns cannot both take the last slot
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
                 {"key": f"{customer_id}:{channel}:{mode}"})
    result = eligibility(customer_id, channel, at, mode, conn)
    # Excluded: nothing is reserved
    if not result.allowed:
        return result, None
    reservation_id = f"RSV-{uuid.uuid4().hex[:12]}"
    conn.execute(text(
        "INSERT INTO campaign.contact_reservations "
        "(reservation_id, customer_id, channel, campaign_id, mode, scheduled_for, trace_id) "
        "VALUES (:id, :c, :ch, :campaign, CAST(:mode AS audit.mode), :t, :trace)"),
        {"id": reservation_id, "c": customer_id, "ch": channel, "campaign": campaign_id,
         "mode": mode, "t": result.send_at, "trace": trace_id})
    return result, reservation_id
