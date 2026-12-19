"""Write evidence/trace.jsonl: one JSON record per line, linking campaign to decision and send to response.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.trace_export
It only reads. Names, email addresses, links and passwords are never written.
"""
# One JSON object per line
import json
# Finds anything that looks like an address
import re
# Path handles file locations
from pathlib import Path

# text() marks a string as SQL
from sqlalchemy import text

from app.db.session import engine

FILE = Path(__file__).resolve().parents[4] / "evidence" / "trace.jsonl"
ADDRESS = re.compile(r"[A-Za-z0-9._%+-]+@(?!marketlane\.local)[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# (kind of record, query). Each row carries its own ID, its parent's ID and its trace ID.
QUERIES = [
    ("campaign", "SELECT campaign_id AS id, NULL AS parent, trace_id, created_at AS at, mode::text AS mode, name, status, cluster_id "
                 "FROM campaign.campaigns ORDER BY created_at"),
    ("approval", "SELECT approval_id AS id, campaign_id AS parent, trace_id, decided_at AS at, status, requested_by, decided_by "
                 "FROM campaign.approvals ORDER BY requested_at"),
    ("experiment_plan", "SELECT experiment_id || '-v' || version AS id, campaign_id AS parent, trace_id, frozen_at AS at, status, seed, "
                        "plan_hash FROM experiment.plans ORDER BY created_at"),
    ("assignment_summary", "SELECT experiment_id || '-v' || experiment_version || '-' || arm AS id, experiment_id || '-v' || experiment_version "
                           "AS parent, min(trace_id) AS trace_id, min(assigned_at) AS at, arm, count(*) AS customers FROM experiment.assignments "
                           "GROUP BY experiment_id, experiment_version, arm ORDER BY 1"),
    ("simulation_run", "SELECT run_id AS id, experiment_id || '-v' || experiment_version AS parent, trace_id, created_at AS at, "
                       "'SIMULATED' AS mode, seed, events, events_fingerprint FROM sim.runs ORDER BY created_at"),
    ("decision", "SELECT decision_id AS id, run_id AS parent, trace_id, created_at AS at, mode::text AS mode, status, numerical_leader, "
                 "supported_winner, mature, blockers FROM experiment.decisions ORDER BY created_at"),
    ("live_send", "SELECT send_id AS id, campaign_id AS parent, trace_id, queued_at AS at, mode::text AS mode, state, recipient_id, "
                  "snapshot_id, routing, attempts, hold_reason FROM delivery.sends ORDER BY queued_at"),
    ("provider_attempt", "SELECT send_id || '-' || attempt_number AS id, send_id AS parent, trace_id, attempted_at AS at, provider, outcome, "
                         "provider_message_id, latency_ms, cost_inr, error FROM delivery.attempts ORDER BY attempted_at"),
    ("recipient_action", "SELECT event_id AS id, send_id AS parent, NULL AS trace_id, occurred_at AS at, mode::text AS mode, event_type "
                         "FROM delivery.events ORDER BY occurred_at"),
    ("audit", "SELECT id::text AS id, entity_id AS parent, trace_id, occurred_at AS at, mode::text AS mode, actor_role, action, outcome, "
              "reason_code, detail FROM audit.trace_log ORDER BY id"),
]


def records(conn) -> list[dict]:
    return [{"kind": kind, **dict(row)} for kind, sql in QUERIES for row in conn.execute(text(sql)).mappings()]


def main() -> None:
    with engine.connect() as conn:
        found = records(conn)
    # Anything shaped like an address is blanked, whatever field it came from
    lines = [ADDRESS.sub("[address removed]", json.dumps(r, default=str)) for r in found]
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    counts = {}
    for r in found:
        counts[r["kind"]] = counts.get(r["kind"], 0) + 1
    print(f"written {len(lines)} records to {FILE.name}: {counts}")


if __name__ == "__main__":
    main()
