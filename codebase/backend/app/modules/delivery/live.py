"""Terminal commands for real sending. Every real email is shown and confirmed before it goes.

Run from codebase/backend:
    .venv\\Scripts\\python -m app.modules.delivery.live list
    .venv\\Scripts\\python -m app.modules.delivery.live confirm <recipient_id>
    .venv\\Scripts\\python -m app.modules.delivery.live send <campaign_id> <recipient_id> [A]
    .venv\\Scripts\\python -m app.modules.delivery.live run
"""
# Reads the command typed
import sys

# text() marks a string as SQL
from sqlalchemy import text

# Writes to the audit log
from app.core.audit import record
# Gmail and link settings
from app.core.config import settings
# One ID per action
from app.core.trace import new_trace_id
# The shared database connection
from app.db.session import engine
# The refusal type
from app.modules.campaign_flow import FlowError
# Queue, links, providers and registry
from app.modules.delivery import dispatch, links, recipients
from app.modules.delivery.providers import GmailProvider, RejectedError, RetryableError, UnknownOutcomeError


def missing_settings() -> list[str]:
    """Names of the .env entries still needed before a real email can be sent."""
    needed = {"GMAIL_ADDRESS": settings.gmail_address, "GMAIL_APP_PASSWORD": settings.gmail_app_password,
              "PUBLIC_BASE_URL": settings.public_base_url}
    return [name for name, value in needed.items() if not value]


def footer(job: dict) -> str:
    # The two links every campaign email carries
    return (f"See the offer: {links.url('click', job['recipient_id'], job['send_id'])}\n"
            f"Stop these emails: {links.url('optout', job['recipient_id'], job['send_id'])}")


def send_confirmation(conn, provider, recipient_id: str, trace_id: str) -> str:
    """Ask a registered person to confirm. The only email allowed before consent."""
    person = recipients.get(conn, recipient_id)
    problems = recipients.destination_problems(person.destination)
    if person.consent_status != "PENDING":
        problems.append("ALREADY_CONFIRMED" if person.consent_status == "OPTED_IN" else "OPTED_OUT")
    if problems:
        raise FlowError(409, "No confirmation email may be sent", problems)
    body = (f"{dispatch.PREFIX}\n\nYou agreed to take part in a student project. To receive its demonstration emails, confirm here:\n"
            f"{links.url('confirm', recipient_id)}\n\nIf you do not want them, ignore this message or stop them here:\n"
            f"{links.url('optout', recipient_id)}\n\n{dispatch.NOTICE}")
    return provider.send(person.destination, f"{dispatch.PREFIX} Please confirm your email", body, f"confirm|{recipient_id}")


def overview(conn) -> list[str]:
    """What is registered, what can be sent, and what has happened. Addresses are masked."""
    lines = ["Recipients:"]
    for r in recipients.list_recipients(conn):
        lines.append(f"  {r['recipient_id']}  {r['alias']}  {r['destination']}  {r['consent_status']}  groups {list(r['personas'])}")
    lines.append("Campaigns that can be sent:")
    for c in conn.execute(text("SELECT campaign_id, name, cluster_id, status FROM campaign.campaigns WHERE channel = 'EMAIL' "
                               "AND status = ANY(:s) ORDER BY cluster_id, name"), {"s": list(dispatch.SENDABLE)}):
        lines.append(f"  {c.campaign_id}  group {c.cluster_id}  {c.status}  {c.name}")
    lines.append("Sends:")
    for s in conn.execute(text("SELECT s.send_id, s.recipient_id, s.state, s.hold_reason, COALESCE(string_agg(e.event_type, ', ' "
                               "ORDER BY e.occurred_at), '') AS events FROM delivery.sends s LEFT JOIN delivery.events e USING (send_id) "
                               "GROUP BY s.send_id ORDER BY s.queued_at")):
        lines.append(f"  {s.send_id}  {s.recipient_id}  {s.state}  {s.hold_reason or ''}  {s.events}")
    return lines


def agreed(question: str) -> bool:
    # Only the full word "yes" sends
    return input(f"{question} Type yes to continue: ").strip().lower() == "yes"


def gmail() -> GmailProvider:
    """The real provider, after checking the settings and that Gmail accepts the password."""
    missing = missing_settings()
    if missing:
        raise SystemExit(f"add these to codebase/.env first: {', '.join(missing)}")
    provider = GmailProvider(settings.gmail_address, settings.gmail_app_password)
    # Fail here, before anything is queued or marked as attempted
    try:
        provider.check()
    except RetryableError as problem:
        raise SystemExit(f"Gmail sign-in failed: {problem}")
    return provider


def report(results: list) -> None:
    for r in results:
        record("DISPATCH", {"ACCEPTED": "ALLOWED", "BLOCKED": "BLOCKED", "QUEUED": "RETRIED"}.get(r["state"], "FAILED"),
               new_trace_id(), "manager", "manager", reason_code=",".join(r["reasons"]) or None,
               entity_type="send", entity_id=r["send_id"], mode="LIVE_TEST")
        print(f"{r['send_id']}: {r['state']} {', '.join(r['reasons'])}")
    if not results:
        print("nothing was due")


def main(args: list[str]) -> None:
    command, rest = (args[0], args[1:]) if args else ("", [])
    trace_id = new_trace_id()
    try:
        if command == "list":
            with engine.connect() as conn:
                print("\n".join(overview(conn)))
        elif command == "confirm" and len(rest) == 1:
            provider = gmail()
            with engine.connect() as conn:
                to = recipients.mask(recipients.get(conn, rest[0]).destination)
                if not agreed(f"Send a REAL confirmation email to {to}?"):
                    return print("nothing sent")
                send_confirmation(conn, provider, rest[0], trace_id)
            record("SEND_CONFIRMATION", "ALLOWED", trace_id, "manager", "manager", entity_type="recipient", entity_id=rest[0], mode="LIVE_TEST")
            print("Gmail accepted it. That does not prove it was delivered: check the inbox and the spam folder.")
        elif command == "send" and len(rest) in (2, 3):
            campaign_id, recipient_id, label = rest[0], rest[1], (rest[2] if len(rest) == 3 else "A")
            provider = gmail()
            with engine.connect() as conn:
                to = recipients.mask(recipients.get(conn, recipient_id).destination)
            if not agreed(f"Send REAL email: campaign {campaign_id}, message {label}, to {to} (plus anything else due)?"):
                return print("nothing sent")
            with engine.begin() as conn:
                queued = dispatch.enqueue(conn, campaign_id, label, recipient_id, trace_id)
            print(f"{queued['send_id']} {'already existed: ' + queued['state'] if queued['duplicate'] else 'queued'}")
            report(dispatch.process_due(engine.begin, provider, footer=footer))
        elif command == "run" and not rest:
            provider = gmail()
            if not agreed("Send every REAL email that is due?"):
                return print("nothing sent")
            report(dispatch.process_due(engine.begin, provider, footer=footer))
        else:
            print(__doc__)
    except FlowError as error:
        record("LIVE_COMMAND", "BLOCKED", trace_id, "manager", "manager", reason_code=error.reasons[0], mode="LIVE_TEST")
        raise SystemExit(f"refused: {', '.join(error.reasons)}")
    except (RetryableError, RejectedError, UnknownOutcomeError) as problem:
        record("LIVE_COMMAND", "FAILED", trace_id, "manager", "manager", reason_code=type(problem).__name__, mode="LIVE_TEST")
        raise SystemExit(f"not sent or unknown: {problem}")


if __name__ == "__main__":
    main(sys.argv[1:])
