"""Write one row to audit.trace_log: who did what, and whether it was allowed.

The row is saved at once on its own connection, so it survives even when the request that caused it
fails or is refused. A failure to write the log never changes the answer the user gets.
"""
# Turns the detail dictionary into text for the database
import json
# Python's own logger, used if the audit write itself fails
import logging

# text() marks a string as SQL
from sqlalchemy import text

# Makes a trace ID when the caller gives none
from app.core.trace import new_trace_id
# The shared database connection
from app.db.session import engine

# Where problems with the audit log itself are reported
logger = logging.getLogger("audit")

INSERT = text("""
    INSERT INTO audit.trace_log
        (trace_id, actor_id, actor_role, action, mode, entity_type, entity_id, outcome, reason_code, detail)
    VALUES
        (:trace_id, :actor_id, :actor_role, :action, CAST(:mode AS audit.mode), :entity_type, :entity_id,
         :outcome, :reason_code, CAST(:detail AS jsonb))
""")


def record(action: str, outcome: str, trace_id: str | None = None, actor_id: str | None = None,
           actor_role: str | None = None, reason_code: str | None = None, entity_type: str | None = None,
           entity_id: str | None = None, mode: str | None = None, detail: dict | None = None, conn=None) -> str:
    """Log one action and return its trace ID. outcome is ALLOWED, BLOCKED, FAILED or RETRIED."""
    # Use the caller's ID so related records share it, or make a new one
    trace_id = trace_id or new_trace_id()
    row = {"trace_id": trace_id, "actor_id": actor_id, "actor_role": actor_role, "action": action,
           "mode": mode, "entity_type": entity_type, "entity_id": entity_id, "outcome": outcome,
           "reason_code": reason_code, "detail": json.dumps(detail or {})}
    try:
        if conn is not None:
            # Part of the caller's own transaction
            conn.execute(INSERT, row)
        else:
            # Saved immediately, on its own
            with engine.begin() as own:
                own.execute(INSERT, row)
    except Exception:
        # Report it, but do not break the request
        logger.exception("could not write audit record %s", trace_id)
    return trace_id
