"""Register a consenting classmate from the terminal (the address is typed in, so it is never in a file or command).

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.delivery.register_recipient
First add the address to LIVE_RECIPIENT_ALLOWLIST in codebase/.env.
"""
# The shared database connection
from app.db.session import engine
# Writes to the audit log
from app.core.audit import record
# One ID per action
from app.core.trace import new_trace_id
# The refusal type
from app.modules.campaign_flow import FlowError
# The registry
from app.modules.delivery import recipients


def main() -> None:
    print("Only register someone who has agreed to receive a classroom demonstration email.")
    alias = input("Alias (not their real name): ").strip()
    address = input("Their email address: ").strip()
    cluster_id = int(input("Persona group number (0, 1, 3 or 4): ").strip())
    trace_id = new_trace_id()
    try:
        with engine.begin() as conn:
            done = recipients.register(conn, alias, address, cluster_id, "manager", trace_id)
    except FlowError as error:
        # Logged without the address
        record("REGISTER_RECIPIENT", "BLOCKED", trace_id, "manager", "manager", reason_code=error.reasons[0], entity_type="recipient")
        raise SystemExit(f"refused: {', '.join(error.reasons)}")
    record("REGISTER_RECIPIENT", "ALLOWED", trace_id, "manager", "manager", entity_type="recipient", entity_id=done["recipient_id"])
    print(f"{done['recipient_id']} ({done['destination']}): {'new person' if done['new_person'] else 'persona added to the same person'}, "
          "consent PENDING until they click the confirmation link")


if __name__ == "__main__":
    main()
