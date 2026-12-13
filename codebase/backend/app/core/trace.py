"""Trace IDs: one per action, written on every record the action creates."""
import uuid


def new_trace_id() -> str:
    return f"trc_{uuid.uuid4().hex}"
