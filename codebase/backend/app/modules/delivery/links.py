"""Signed, expiring links for recipients, and the events they record.

A link carries only internal IDs, never an email address. It is signed, so it cannot be edited, and it stops
working after a while. Opening a link changes nothing (mail scanners open links); only pressing the button does.
"""
# Derives a separate signing key
import hashlib
import hmac
# Expiry times
from datetime import datetime, timedelta, timezone

# Signs and checks the link token
import jwt
# text() marks a string as SQL
from sqlalchemy import text

# Secret and link settings
from app.core.config import settings
# The refusal type
from app.modules.campaign_flow import FlowError
# The registry
from app.modules.delivery import recipients

# What a link can do
ACTIONS = ("confirm", "optout", "click", "checkout")
# Opting out must keep working long after the other links have expired
OPTOUT_HOURS = 24 * 90


def key() -> str:
    # Not the login secret itself, so a link can never be used as a login token, or the other way round
    return hmac.new(settings.jwt_secret.encode(), b"recipient-links", hashlib.sha256).hexdigest()


def make_token(action: str, recipient_id: str, send_id: str | None = None, hours: float | None = None) -> str:
    # How long this link lives
    if hours is None:
        hours = OPTOUT_HOURS if action == "optout" else settings.link_expire_hours
    claims = {"act": action, "rcp": recipient_id, "snd": send_id, "exp": datetime.now(timezone.utc) + timedelta(hours=hours)}
    return jwt.encode(claims, key(), algorithm="HS256")


def read_token(token: str) -> dict:
    """The contents of a genuine, unexpired link; otherwise a refusal."""
    try:
        claims = jwt.decode(token, key(), algorithms=["HS256"], options={"require": ["exp", "act", "rcp"]})
    except jwt.ExpiredSignatureError:
        raise FlowError(410, "This link has expired", ["LINK_EXPIRED"])
    except jwt.InvalidTokenError:
        raise FlowError(400, "This link is not valid", ["LINK_INVALID"])
    if claims["act"] not in ACTIONS:
        raise FlowError(400, "This link is not valid", ["LINK_INVALID"])
    return claims


def url(action: str, recipient_id: str, send_id: str | None = None) -> str:
    # The full address written into an email
    return f"{settings.public_base_url.rstrip('/')}/l/{make_token(action, recipient_id, send_id)}"


def record_event(conn, send_id: str, event_type: str) -> bool:
    """Store one real interaction. A repeat of the same one is ignored (SC06). Returns True if it was new."""
    # One ID per send and kind of event, so pressing twice cannot count twice
    event_id = "EVT-" + hashlib.sha256(f"{send_id}|{event_type}".encode()).hexdigest()[:16]
    result = conn.execute(text("INSERT INTO delivery.events (event_id, send_id, event_type, occurred_at) "
                               "VALUES (:e, :s, :t, now()) ON CONFLICT (event_id) DO NOTHING"),
                          {"e": event_id, "s": send_id, "t": event_type})
    return result.rowcount == 1


def check_send(conn, send_id: str | None, recipient_id: str) -> None:
    # The send named in the link must exist and belong to the same person
    found = conn.execute(text("SELECT count(*) FROM delivery.sends WHERE send_id = :s AND recipient_id = :r"),
                         {"s": send_id, "r": recipient_id}).scalar_one()
    if not found:
        raise FlowError(400, "This link is not valid", ["LINK_INVALID"])


def act(conn, claims: dict, trace_id: str) -> bool:
    """Carry out the button press. Returns True if it recorded something new."""
    action, recipient_id, send_id = claims["act"], claims["rcp"], claims.get("snd")
    person = recipients.get(conn, recipient_id)
    if action == "confirm":
        recipients.set_consent(conn, recipient_id, "OPTED_IN", "confirmation link", trace_id)
        return person.consent_status != "OPTED_IN"
    if action == "optout":
        recipients.set_consent(conn, recipient_id, "OPTED_OUT", "opt-out link", trace_id)
        # The confirmation email has no campaign send to attach an event to
        if send_id:
            check_send(conn, send_id, recipient_id)
            record_event(conn, send_id, "OPTED_OUT")
        return person.consent_status != "OPTED_OUT"
    # click and checkout always belong to a send
    check_send(conn, send_id, recipient_id)
    return record_event(conn, send_id, "CLICKED" if action == "click" else "MOCK_CHECKOUT")
