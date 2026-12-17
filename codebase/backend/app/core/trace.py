"""Trace IDs: one per action, written on every record the action creates."""
# uuid makes random IDs that will not repeat
import uuid


# Make a new ID to tag every record created by one action
def new_trace_id() -> str:
    # "trc_" followed by 32 random characters
    return f"trc_{uuid.uuid4().hex}"
