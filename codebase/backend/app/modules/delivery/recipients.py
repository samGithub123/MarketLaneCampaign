"""The registry of real test recipients: who may be emailed, and who may not.

An address must be a real one, listed in LIVE_RECIPIENT_ALLOWLIST in codebase/.env, and confirmed by its owner
before anything is sent. One physical address is one person, however many personas they stand in for.
"""
# Fingerprint of an address
import hashlib
# Simple address shape check
import re
# Makes recipient IDs
import uuid

# text() marks a string as SQL
from sqlalchemy import text

# Settings (the allowlist)
from app.core.config import settings
# The refusal type
from app.modules.campaign_flow import FlowError

# A plain shape check: something@something.something, no spaces
SHAPE = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[a-z]{2,}$")
# Endings reserved for made-up addresses
SYNTHETIC_ENDINGS = (".test", ".example", ".invalid", ".localhost")


def normalise(address: str) -> str:
    """One spelling per mailbox: lower case; Gmail ignores dots and anything after a plus sign."""
    address = address.strip().lower()
    name, _, domain = address.partition("@")
    if domain in ("gmail.com", "googlemail.com"):
        name, domain = name.split("+")[0].replace(".", ""), "gmail.com"
    return f"{name}@{domain}"


def address_hash(address: str) -> str:
    # The same mailbox always gives the same fingerprint
    return hashlib.sha256(normalise(address).encode()).hexdigest()


def mask(address: str) -> str:
    # Enough to recognise, not enough to copy: s***@gmail.com
    name, _, domain = address.partition("@")
    return f"{name[:1]}***@{domain}"


def allowlist() -> set:
    # Addresses in .env, separated by commas
    return {normalise(a) for a in settings.live_recipient_allowlist.split(",") if a.strip()}


def destination_problems(address: str) -> list[str]:
    """Why this address may not be used; empty if it may."""
    lowered = address.strip().lower()
    # Seed customers use .test addresses and TEST_PUSH_ tokens: refuse them before anything else (SC16)
    if lowered.startswith("test_push_") or lowered.endswith(SYNTHETIC_ENDINGS):
        return ["SYNTHETIC_ADDRESS"]
    if not SHAPE.match(lowered):
        return ["INVALID_ADDRESS"]
    return [] if normalise(address) in allowlist() else ["NOT_ALLOWLISTED"]


def log_consent(conn, recipient_id: str, status: str, how: str, trace_id: str) -> None:
    conn.execute(text("INSERT INTO delivery.consent_log (recipient_id, status, how, trace_id) VALUES (:r, :s, :how, :t)"),
                 {"r": recipient_id, "s": status, "how": how, "t": trace_id})


def register(conn, alias: str, address: str, cluster_id: int, user_id: str, trace_id: str) -> dict:
    """Add a person (or a persona to a person already registered). Consent stays PENDING until they confirm."""
    problems = destination_problems(address)
    if problems:
        # The message never repeats the address
        raise FlowError(422, "That address may not be registered", problems)
    digest = address_hash(address)
    found = conn.execute(text("SELECT recipient_id FROM delivery.recipients WHERE destination_hash = :h"), {"h": digest}).scalar_one_or_none()
    recipient_id = found or f"RCP-{uuid.uuid4().hex[:8]}"
    if found is None:
        conn.execute(text("INSERT INTO delivery.recipients (recipient_id, alias, destination, destination_hash, registered_by, trace_id) "
                          "VALUES (:r, :a, :d, :h, :by, :t)"),
                     {"r": recipient_id, "a": alias, "d": address.strip(), "h": digest, "by": user_id, "t": trace_id})
        log_consent(conn, recipient_id, "PENDING", "registered", trace_id)
    # A second persona for the same person is allowed; it never creates a second recipient
    conn.execute(text("INSERT INTO delivery.personas (recipient_id, cluster_id) VALUES (:r, :c) ON CONFLICT DO NOTHING"),
                 {"r": recipient_id, "c": cluster_id})
    return {"recipient_id": recipient_id, "new_person": found is None, "destination": mask(address)}


def get(conn, recipient_id: str):
    row = conn.execute(text("SELECT * FROM delivery.recipients WHERE recipient_id = :r"), {"r": recipient_id}).first()
    if row is None:
        raise FlowError(404, "No such recipient", ["UNKNOWN_RECIPIENT"])
    return row


def set_consent(conn, recipient_id: str, status: str, how: str, trace_id: str) -> None:
    """Record the owner's confirmation or opt-out. Opting out is final."""
    current = get(conn, recipient_id).consent_status
    if current == status:
        return
    if current == "OPTED_OUT":
        raise FlowError(409, "This person opted out; that cannot be undone", ["OPTED_OUT"])
    conn.execute(text("UPDATE delivery.recipients SET consent_status = :s WHERE recipient_id = :r"), {"s": status, "r": recipient_id})
    log_consent(conn, recipient_id, status, how, trace_id)


def send_problems(conn, recipient_id: str) -> list[str]:
    """Checked again immediately before every send. Empty means this person may be sent to."""
    person = get(conn, recipient_id)
    problems = destination_problems(person.destination)
    if person.consent_status == "PENDING":
        problems.append("NOT_CONFIRMED")
    if person.consent_status == "OPTED_OUT":
        problems.append("OPTED_OUT")
    return problems


def list_recipients(conn) -> list:
    """Everyone registered, with masked addresses only."""
    rows = conn.execute(text(
        "SELECT r.recipient_id, r.alias, r.destination, r.consent_status, "
        "COALESCE(array_agg(p.cluster_id ORDER BY p.cluster_id) FILTER (WHERE p.cluster_id IS NOT NULL), '{}') AS personas "
        "FROM delivery.recipients r LEFT JOIN delivery.personas p USING (recipient_id) GROUP BY r.recipient_id ORDER BY r.alias")).mappings().all()
    return [{**dict(r), "destination": mask(r["destination"])} for r in rows]
