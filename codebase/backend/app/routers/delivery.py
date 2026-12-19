"""Delivery status for the web page: what is waiting, blocked, failed or accepted. Read only; no addresses."""
# The web framework's router and dependency
from fastapi import APIRouter, Depends
# text() marks a string as SQL
from sqlalchemy import text

# Who is asking
from app.core.security import current_user
# A connection for reading
from app.db.deps import get_conn

router = APIRouter(prefix="/delivery", tags=["delivery"])


@router.get("/status")
def status(user: dict = Depends(current_user), conn=Depends(get_conn)):
    # Each send with what the recipient did; people appear only as internal IDs
    sends = conn.execute(text(
        "SELECT s.send_id, c.name AS campaign, s.recipient_id, s.variant_label, s.routing, s.mode::text AS mode, s.state, s.hold_reason, "
        "s.attempts, s.queued_at, s.accepted_at, s.trace_id, "
        "COALESCE(array_agg(e.event_type ORDER BY e.occurred_at) FILTER (WHERE e.event_type IS NOT NULL), '{}') AS actions "
        "FROM delivery.sends s LEFT JOIN campaign.campaigns c USING (campaign_id) LEFT JOIN delivery.events e USING (send_id) "
        "GROUP BY s.send_id, c.name ORDER BY s.queued_at DESC")).mappings().all()
    states = dict(conn.execute(text("SELECT state, count(*) FROM delivery.sends GROUP BY state")).all())
    consent = dict(conn.execute(text("SELECT consent_status, count(*) FROM delivery.recipients GROUP BY consent_status")).all())
    return {"states": states, "recipients": consent, "sends": [dict(s) for s in sends]}
