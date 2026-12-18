"""Write the Phase 3 evidence files from the real data and the real API.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.campaign_evidence

It writes three files in evidence/. The approval walkthrough runs inside a transaction that is
rolled back at the end, so no campaign is created and no budget is used up.
"""
# Finds trace IDs inside error text
import re
# Turns the API answers into readable text
import json
# Path handles file locations
from pathlib import Path

# A fake browser that calls the app without starting a server
from fastapi.testclient import TestClient
# text() marks a string as SQL
from sqlalchemy import text

# Role names and tokens, to sign in as each role
from app.core.security import Role, create_token
# The two connection dependencies the routes use
from app.db.deps import get_conn, get_tx
# The shared database connection
from app.db.session import engine
# The real application
from app.main import app
# The group names from Phase 2
from app.modules.analytics.profiling import NAMED_RUN, PROFILES
# Eligibility rules and the table helper from Phase 2
from app.modules.analytics.choose_k import markdown
from app.modules.eligibility import CHANNELS, eligibility_many

import pandas as pd

# The project's evidence folder
EVIDENCE = Path(__file__).resolve().parents[4] / "evidence"


def show(value) -> str:
    # A JSON block for the Markdown file
    return "```json\n" + json.dumps(value, indent=2, default=str) + "\n```"


def eligibility_report(conn) -> str:
    """Per group and channel: who can be contacted and why the others cannot."""
    start = conn.execute(text("SELECT audit.experiment_start()")).scalar_one()
    rows, sample = [], []
    for cluster_id, profile in PROFILES.items():
        members = list(conn.execute(text("SELECT customer_id FROM segments.assignments WHERE cluster_run_id = :r "
                                         "AND cluster_id = :g ORDER BY customer_id"), {"r": NAMED_RUN, "g": cluster_id}).scalars())
        for channel in CHANNELS:
            answers = eligibility_many(members, channel, start, conn=conn)
            reasons = {}
            for answer in answers.values():
                for code in answer.reasons:
                    reasons[code] = reasons.get(code, 0) + 1
            eligible = sum(a.allowed for a in answers.values())
            rows.append({"group": profile["name"], "channel": channel, "customers": len(members), "eligible": eligible,
                         "excluded": len(members) - eligible,
                         "reasons (customers per reason)": "; ".join(f"{k}: {v}" for k, v in sorted(reasons.items())) or "none"})
            if cluster_id == 1 and channel == "EMAIL":
                sample = [{"customer_id": cid, "reasons": ", ".join(a.reasons)} for cid, a in answers.items() if not a.allowed][:12]
    return "\n".join([
        "# Eligibility report with exclusion reasons", "",
        f"Checked as at the experiment start ({start}), using `eligibility_many()`, the same rules the approval and the send-time recheck use. "
        "A customer with two problems is counted under both reasons. Customer IDs are synthetic.", "",
        markdown(pd.DataFrame(rows)), "",
        "## Sample of excluded customers (Engaged regulars, email)", "", markdown(pd.DataFrame(sample)), ""])


def sign_in(role: Role) -> dict:
    # A signed-in user of the given role
    return {"Authorization": f"Bearer {create_token(role.value, role)}"}


def authorization_log(client) -> str:
    """Try forbidden actions as a viewer and with no login, then show what the audit log recorded."""
    attempts = [("Viewer creates a campaign", "post", "/campaigns", Role.VIEWER, {"name": "Not allowed", "cluster_id": 1, "channel": "EMAIL"}),
                ("Viewer approves a campaign", "post", "/campaigns/CMP-DEMO/approve", Role.VIEWER, {}),
                ("Analyst approves a campaign", "post", "/campaigns/CMP-DEMO/approve", Role.ANALYST, {}),
                ("Manager approves a campaign", "post", "/campaigns/CMP-DEMO/approve", Role.MANAGER, {}),
                ("No login at all", "post", "/campaigns", None, {"name": "Anonymous", "cluster_id": 1, "channel": "EMAIL"})]
    lines, traces = [], []
    for title, method, path, role, body in attempts:
        response = getattr(client, method)(path, headers=sign_in(role) if role else {}, json=body)
        trace = re.search(r"trc_[0-9a-f]+", response.text).group()
        traces.append(trace)
        lines.append({"attempt": title, "request": f"{method.upper()} {path}", "answer": response.status_code, "trace_id": trace})
    with engine.begin() as conn:
        log = pd.read_sql(text("SELECT occurred_at, actor_id, actor_role, action, outcome, reason_code, trace_id "
                               "FROM audit.trace_log WHERE trace_id = ANY(:ids) ORDER BY id"), conn, params={"ids": traces})
        # These rows only exist to produce this evidence, so they are removed once captured
        conn.execute(text("DELETE FROM audit.trace_log WHERE trace_id = ANY(:ids)"), {"ids": traces})
    return "\n".join([
        "# Authorization deny log", "",
        "Forbidden actions were tried through the real API. The server refuses each one and writes a row to `audit.trace_log`; "
        "the trace ID is also in the error message. The rows below are copied from that table.", "",
        "## What was tried", "", markdown(pd.DataFrame(lines)), "",
        "## What `audit.trace_log` recorded", "", markdown(log), ""])


def approval_walkthrough(client, conn) -> str:
    """Create, approve and recheck a campaign, and show the approval record. Rolled back afterwards."""
    steps = []

    def step(title, method, path, role, body=None):
        response = getattr(client, method)(path, headers=sign_in(role), **({"json": body} if body is not None else {}))
        steps.append((title, f"{method.upper()} {path} as {role.value}", response.status_code, response.json()))
        return response.json()

    campaign_id = step("1. Manager creates a draft for the Engaged regulars group", "post", "/campaigns", Role.MANAGER,
                       {"name": "Evidence walkthrough", "cluster_id": 1, "channel": "EMAIL"})["campaign_id"]
    step("2. Manager adds variant A (10% off)", "post", f"/campaigns/{campaign_id}/variants", Role.MANAGER,
         {"label": "A", "offer_id": "OF05-D10", "language": "English", "subject": "A little something", "body": "Get 10% off Home Essentials."})
    step("3. Manager tries copy that promises 90% off: refused", "post", f"/campaigns/{campaign_id}/variants", Role.MANAGER,
         {"label": "B", "offer_id": "OF05-D10", "language": "English", "subject": "Big sale", "body": "Get 90% off everything!"})
    step("4. Manager adds variant B (information only)", "post", f"/campaigns/{campaign_id}/variants", Role.MANAGER,
         {"label": "B", "offer_id": "OF05-I", "language": "English", "subject": "New arrivals", "body": "New Home Essentials have arrived."})
    audience = step("5. Audience before approval: counts and exclusion reasons", "get", f"/campaigns/{campaign_id}/audience", Role.VIEWER)
    step("6. Manager requests approval", "post", f"/campaigns/{campaign_id}/request-approval", Role.MANAGER)
    step("7. Manager tries to approve: refused", "post", f"/campaigns/{campaign_id}/approve", Role.MANAGER, {})
    step("8. Approver approves: copy, offers and audience are frozen", "post", f"/campaigns/{campaign_id}/approve", Role.APPROVER, {"note": "Evidence walkthrough"})
    step("9. Manager tries to add a variant after approval: refused", "post", f"/campaigns/{campaign_id}/variants", Role.MANAGER,
         {"label": "C", "offer_id": "OF05-I", "language": "English", "body": "Too late"})
    victim = conn.execute(text("SELECT customer_id FROM campaign.audience WHERE campaign_id = :c AND eligible ORDER BY customer_id LIMIT 1"),
                          {"c": campaign_id}).scalar_one()
    conn.execute(text("INSERT INTO campaign.consent_updates (customer_id, channel, status, effective_at, trace_id) "
                      "VALUES (:c, 'EMAIL', 'OPTED_OUT', '2026-01-04 18:00', 'evidence')"), {"c": victim})
    recheck = step(f"10. Customer {victim} opts out after the freeze; the manager rechecks before sending", "post",
                   f"/campaigns/{campaign_id}/recheck", Role.MANAGER, {})
    step("11. Manager schedules the campaign", "post", f"/campaigns/{campaign_id}/schedule", Role.MANAGER)

    approval = client.get(f"/campaigns/{campaign_id}/approval", headers=sign_in(Role.VIEWER)).json()[0]
    snapshots = pd.read_sql(text("SELECT snapshot_id, variant_id, version, offer_id, channel, language, content_hash "
                                 "FROM campaign.message_snapshots WHERE variant_id LIKE :p ORDER BY snapshot_id"), conn, params={"p": f"{campaign_id}-%"})
    commitments = pd.read_sql(text("SELECT offer_id, amount_inr, mode, status FROM campaign.budget_commitments WHERE campaign_id = :c"),
                              conn, params={"c": campaign_id})
    skipped = pd.read_sql(text("SELECT customer_id, reasons, checked_for, trace_id FROM campaign.audience_rechecks WHERE campaign_id = :c ORDER BY recheck_id"),
                          conn, params={"c": campaign_id})
    trail = pd.read_sql(text("SELECT occurred_at, actor_id, actor_role, action, outcome FROM audit.trace_log WHERE entity_id = :c ORDER BY id"),
                        conn, params={"c": campaign_id})

    out = ["# Approval record and frozen snapshot", "",
           "A campaign was created, approved, rechecked and scheduled through the real API. It ran inside a transaction that was "
           "rolled back afterwards, so it created no campaign and used no budget. Variant, audience and budget results are real.", "",
           "## Walkthrough", ""]
    for title, request, status, body in steps:
        out += [f"### {title}", "", f"`{request}` answered **{status}**", "", show(body), ""]
    out += ["## The approval record (what was frozen)", "", show(approval), "",
            "## Immutable message snapshots", "", markdown(snapshots), "",
            "## Budget set aside", "", markdown(commitments), "",
            "## Customers skipped by the recheck (the frozen audience is unchanged)", "",
            "Step 10 and step 11 each ran a recheck, so the customer appears once for each (compare the trace IDs).", "", markdown(skipped), "",
            "## Audit trail for this campaign", "", markdown(trail), ""]
    return "\n".join(out)


if __name__ == "__main__":
    client = TestClient(app)
    # Part 1: needs no changes to the database
    with engine.connect() as reading:
        (EVIDENCE / "eligibility_report.md").write_text(eligibility_report(reading), encoding="utf-8")
    # Part 2: forbidden actions through the API; the rows are copied, then removed
    (EVIDENCE / "authorization_deny_log.md").write_text(authorization_log(client), encoding="utf-8")
    # Part 3: the full workflow inside a transaction that is rolled back
    with engine.connect() as conn:
        transaction = conn.begin()
        app.dependency_overrides[get_tx] = lambda: conn
        app.dependency_overrides[get_conn] = lambda: conn
        try:
            (EVIDENCE / "approval_record.md").write_text(approval_walkthrough(client, conn), encoding="utf-8")
        finally:
            app.dependency_overrides.clear()
            transaction.rollback()
    print("written evidence/eligibility_report.md, authorization_deny_log.md, approval_record.md")
