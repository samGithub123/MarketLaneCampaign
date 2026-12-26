"""The fixed, read-only questions the marketing assistant can answer.

Each tool runs prepared SQL and returns "evidence": a short answer written by code, the numbers, the rows,
where they came from, which mode they belong to (SIMULATED or LIVE_TEST) and what they do not show.
Nothing here writes to the database, and no names or email addresses are ever returned.
"""
# A block that opens a read-only transaction
from contextlib import contextmanager
# Calendar dates
from datetime import date

# text() marks a string as SQL
from sqlalchemy import text

# Roles
from app.core.security import Role
# The shared database connection
from app.db.session import engine
# Group names
from app.modules.analytics.profiling import PROFILES
# The one eligibility check used everywhere
from app.modules.eligibility import CHANNELS, eligibility
# The saved verdicts
from app.modules.experiment.decisions import latest_decisions

# Most rows or IDs listed in one answer; counts are always complete
LIMIT = 20
# Questions "who ..." can ask about, as a condition on the customer's simulated events
WHO = {"clicked": "clicked", "purchased": "purchased", "refunded": "refunded", "unsubscribed": "unsubscribed",
       "never_responded": "never_responded"}


@contextmanager
def read_only():
    """A connection on which the database itself refuses any change."""
    with engine.connect() as conn:
        conn.execute(text("SET TRANSACTION READ ONLY"))
        yield conn


def evidence(tool: str, mode: str, summary: str, facts=None, rows=None, sources=(), caveats=(), status: str = "OK") -> dict:
    # Every answer has the same shape; status is OK, UNKNOWN, AMBIGUOUS or FORBIDDEN
    rows = list(rows or [])
    return {"tool": tool, "status": status, "mode": mode, "summary": summary, "facts": facts or {}, "rows": rows[:LIMIT],
            "total_rows": len(rows), "sources": list(sources), "caveats": list(caveats)}


def unknown(tool: str, summary: str, sources=(), mode: str = "NONE") -> dict:
    # Say so instead of guessing
    return evidence(tool, mode, summary, sources=sources, status="UNKNOWN")


def group_id(group) -> int | None:
    """A group number or name ('lapsed buyers') turned into its number."""
    # The model may copy the number from its list, as in "Engaged regulars (1)"
    wanted = str(group).split("(")[0].strip().lower()
    for number, profile in PROFILES.items():
        if wanted in (str(number), profile["name"].lower()):
            return number
    return None


# Other words people and models use for the same list
ALIASES = {"bought": "purchased", "buyers": "purchased", "refunds": "refunded", "click": "clicked", "no_response": "never_responded",
           "never responded": "never_responded", "opted_out": "unsubscribed"}


def may_see_customers(role: Role) -> bool:
    # Viewers get counts only, never customer IDs
    return role != Role.VIEWER


def sends_on_date(conn, role: Role, on: str) -> dict:
    """What was sent on one date: simulated sends (business clock) and live emails (real time), never added together."""
    try:
        day = date.fromisoformat(str(on))
    except ValueError:
        return unknown("sends_on_date", "I need a date written as YYYY-MM-DD.")
    # Each customer once per campaign, from the run used for that experiment
    simulated = conn.execute(text(
        "SELECT p.campaign_id, c.name, e.run_id, count(DISTINCT e.assignment_id) AS sent FROM sim.events e "
        "JOIN experiment.assignments a USING (assignment_id) "
        "JOIN experiment.plans p ON p.experiment_id = a.experiment_id AND p.version = a.experiment_version "
        "JOIN campaign.campaigns c ON c.campaign_id = p.campaign_id "
        "WHERE e.event_type = 'SENT' AND e.event_time::date = :d AND e.run_id = ANY(:runs) "
        "GROUP BY p.campaign_id, c.name, e.run_id ORDER BY c.name"), {"d": day, "runs": list(chosen_runs(conn).values())}).mappings().all()
    live = conn.execute(text(
        "SELECT send_id, campaign_id, recipient_id, state, routing FROM delivery.sends "
        "WHERE (COALESCE(accepted_at, queued_at) AT TIME ZONE 'Asia/Kolkata')::date = :d ORDER BY queued_at"), {"d": day}).mappings().all()
    accepted = sum(r["state"] in ("ACCEPTED", "DELIVERED") for r in live)
    simulated_total = sum(r["sent"] for r in simulated)
    sources = ["sim.events (SENT)", "delivery.sends"]
    if not simulated and not live:
        return unknown("sends_on_date", f"No sends are recorded for {day}.", sources)
    rows = [{"mode": "SIMULATED", **dict(r)} for r in simulated] + [{"mode": "LIVE_TEST", **dict(r)} for r in live]
    return evidence("sends_on_date", "SIMULATED and LIVE_TEST, listed separately",
                    f"On {day}: SIMULATED messages sent: {simulated_total}. LIVE_TEST emails accepted by the provider: {accepted} "
                    f"of {len(live)} live send(s).",
                    {"simulated_sent": simulated_total, "live_accepted": accepted, "live_sends": len(live)}, rows, sources,
                    ["Simulated dates use the 2026-01 lab clock; live dates are real.",
                     "Accepted by the provider does not mean delivered or read."])


def campaign_sends(conn, role: Role, campaign_name: str) -> dict:
    """Every date one campaign sent on, simulated and live listed separately. Takes a campaign name or ID."""
    wanted = " ".join(str(campaign_name).split()).lower()
    campaigns = conn.execute(text("SELECT campaign_id, name FROM campaign.campaigns ORDER BY name, campaign_id")).all()
    # An exact name or ID wins; otherwise any name containing the words
    matches = ([c for c in campaigns if wanted in (c.name.lower(), c.campaign_id.lower())]
               or [c for c in campaigns if wanted and wanted in c.name.lower()])
    if not matches:
        return unknown("campaign_sends", f"There is no campaign called '{str(campaign_name)[:60]}'.", ["campaign.campaigns"])
    if len(matches) > 1:
        return evidence("campaign_sends", "NONE", "Which campaign? " + ", ".join(f"{c.name} ({c.campaign_id})" for c in matches) + ".",
                        sources=["campaign.campaigns"], status="AMBIGUOUS")
    campaign = matches[0]
    simulated = conn.execute(text(
        "SELECT e.event_time::date AS day, count(DISTINCT e.assignment_id) AS sent FROM sim.events e "
        "JOIN experiment.assignments a USING (assignment_id) "
        "JOIN experiment.plans p ON p.experiment_id = a.experiment_id AND p.version = a.experiment_version "
        "WHERE e.event_type = 'SENT' AND p.campaign_id = :c AND e.run_id = ANY(:runs) "
        "GROUP BY day ORDER BY day"), {"c": campaign.campaign_id, "runs": list(chosen_runs(conn).values())}).mappings().all()
    live = conn.execute(text(
        "SELECT (COALESCE(accepted_at, queued_at) AT TIME ZONE 'Asia/Kolkata')::date AS day, state, count(*) AS sent "
        "FROM delivery.sends WHERE campaign_id = :c GROUP BY day, state ORDER BY day, state"),
        {"c": campaign.campaign_id}).mappings().all()
    accepted = sum(r["sent"] for r in live if r["state"] in ("ACCEPTED", "DELIVERED"))
    live_total = sum(r["sent"] for r in live)
    simulated_total = sum(r["sent"] for r in simulated)
    sources = ["campaign.campaigns", "sim.events (SENT)", "delivery.sends"]
    if not simulated and not live:
        return unknown("campaign_sends", f"No sends are recorded for {campaign.name}.", sources)
    rows = ([{"mode": "SIMULATED", "date": str(r["day"]), "state": "SENT", "messages": r["sent"]} for r in simulated]
            + [{"mode": "LIVE_TEST", "date": str(r["day"]), "state": r["state"], "messages": r["sent"]} for r in live])
    dates = ", ".join(sorted({r["date"] for r in rows}))
    return evidence("campaign_sends", "SIMULATED and LIVE_TEST, listed separately",
                    f"{campaign.name}: SIMULATED messages sent: {simulated_total}. LIVE_TEST emails accepted by the provider: "
                    f"{accepted} of {live_total} live send(s). Dates: {dates}.",
                    {"campaign": campaign.name, "campaign_id": campaign.campaign_id, "simulated_sent": simulated_total,
                     "live_accepted": accepted, "live_sends": live_total}, rows, sources,
                    ["Simulated dates use the 2026-01 lab clock; live dates are real.",
                     "Accepted by the provider does not mean delivered or read."])


def chosen_runs(conn) -> dict:
    """For each experiment, the one simulation run to read: the one its verdict used, else the newest."""
    runs = {r.experiment_id: r.run_id for r in conn.execute(text(
        "SELECT DISTINCT ON (experiment_id) experiment_id, run_id FROM sim.runs ORDER BY experiment_id, created_at DESC, run_id"))}
    runs.update({d["experiment_id"]: d["run_id"] for d in latest_decisions(conn)})
    return runs


def experiments_for(conn, number: int) -> list:
    # Simulated experiments on this customer group, newest first
    return conn.execute(text(
        "SELECT p.experiment_id, p.version, c.name, max(r.created_at) AS ran FROM experiment.plans p "
        "JOIN campaign.campaigns c USING (campaign_id) "
        "JOIN sim.runs r ON r.experiment_id = p.experiment_id AND r.experiment_version = p.version "
        "WHERE p.cluster_id = :g GROUP BY p.experiment_id, p.version, c.name ORDER BY ran DESC, p.experiment_id"),
        {"g": number}).all()


def response_funnel(conn, role: Role, group=None, who: str | None = None) -> dict:
    """Per arm: how many were assigned, sent, delivered, opened, clicked, bought, refunded or never responded."""
    number = group_id(group)
    if number is None:
        names = ", ".join(p["name"] for p in PROFILES.values())
        return evidence("response_funnel", "NONE", f"Which customer group? One of: {names}.", status="AMBIGUOUS")
    name = PROFILES[number]["name"]
    found = experiments_for(conn, number)
    sources = ["experiment.assignments", "sim.events"]
    if not found:
        return unknown("response_funnel", f"No simulated results exist for {name}.", sources)
    experiment = found[0]
    run_id = chosen_runs(conn)[experiment.experiment_id]
    # One line per assigned customer first, so nobody is counted twice however many events they have
    people = conn.execute(text(
        "SELECT a.arm, a.customer_id, "
        "bool_or(e.event_type = 'SENT') IS TRUE AS sent, bool_or(e.event_type = 'DELIVERY_FAILED') IS TRUE AS delivery_failed, "
        "bool_or(e.event_type = 'DELIVERED') IS TRUE AS delivered, bool_or(e.event_type = 'OPENED') IS TRUE AS opened, "
        "bool_or(e.event_type = 'CLICKED') IS TRUE AS clicked, bool_or(e.event_type = 'REPLIED') IS TRUE AS replied, "
        "bool_or(e.event_type = 'UNSUBSCRIBED') IS TRUE AS unsubscribed, bool_or(e.event_type = 'PURCHASED') IS TRUE AS purchased, "
        "bool_or(e.event_type = 'REFUNDED') IS TRUE AS refunded "
        "FROM experiment.assignments a LEFT JOIN sim.events e ON e.assignment_id = a.assignment_id AND e.run_id = :r "
        "WHERE a.experiment_id = :e AND a.experiment_version = :v AND a.arm <> 'POOL' "
        "GROUP BY a.arm, a.customer_id ORDER BY a.arm, a.customer_id"),
        {"r": run_id, "e": experiment.experiment_id, "v": experiment.version}).mappings().all()
    people = [dict(p) for p in people]
    for p in people:
        # Sent a message and then nothing at all: no open, click, reply, unsubscribe or purchase
        p["never_responded"] = p["sent"] and not any(p[k] for k in ("opened", "clicked", "replied", "unsubscribed", "purchased"))
    steps = ["sent", "delivery_failed", "delivered", "opened", "clicked", "replied", "unsubscribed", "purchased", "refunded", "never_responded"]
    rows = [{"arm": arm, "assigned": sum(p["arm"] == arm for p in people),
             **{s: sum(p[s] for p in people if p["arm"] == arm) for s in steps}} for arm in sorted({p["arm"] for p in people})]
    facts = {"group": name, "experiment_id": experiment.experiment_id, "run_id": run_id, "campaign": experiment.name}
    caveats = ["Arms are A, B and CONTROL (no message); the untouched rollout pool is excluded.",
               "Purchases include ones that were later refunded; CONTROL purchases happen without any message.",
               "These are simulated customers, not real responses."]
    if len(found) > 1:
        caveats.append(f"{len(found) - 1} older experiment(s) on this group are not included.")
    summary = f"{name} ({experiment.experiment_id}), SIMULATED. " + "; ".join(
        f"{r['arm']}: assigned {r['assigned']}, sent {r['sent']}, clicked {r['clicked']}, purchased {r['purchased']}, "
        f"refunded {r['refunded']}, never responded {r['never_responded']}" for r in rows) + "."
    if who:
        who = ALIASES.get(str(who).strip().lower(), str(who).strip().lower())
        if who not in WHO:
            return evidence("response_funnel", "SIMULATED", f"I can list: {', '.join(WHO)}.", facts, rows, sources, caveats, "AMBIGUOUS")
        matching = [p for p in people if p[WHO[who]]]
        facts["who"], facts["matching"] = who, len(matching)
        # CONTROL got no message, so its customers are never added to those who did
        by_arm = {r["arm"]: sum(p["arm"] == r["arm"] for p in matching) for r in rows}
        messaged = {arm: count for arm, count in by_arm.items() if arm != "CONTROL"}
        summary = (f"{name} ({experiment.experiment_id}), SIMULATED: of the customers sent a message, {sum(messaged.values())} "
                   f"{who.replace('_', ' ')} (" + ", ".join(f"message {arm}: {count}" for arm, count in messaged.items()) + "). "
                   f"CONTROL, who got no message, counted separately: {by_arm.get('CONTROL', 0)}.")
        facts["matching_by_arm"] = by_arm
        if may_see_customers(role):
            rows = [{"customer_id": p["customer_id"], "arm": p["arm"]} for p in matching]
        else:
            caveats.append("Your role sees counts only, not customer IDs.")
    return evidence("response_funnel", "SIMULATED", summary, facts, rows, sources, caveats)


def which_to_scale(conn, role: Role, group=None) -> dict:
    """The saved verdict per experiment: a numerical leader is not the same as a supported winner."""
    number = None if group in (None, "") else group_id(group)
    if group not in (None, "") and number is None:
        return unknown("which_to_scale", f"I do not know a customer group called '{group}'.")
    decisions = [d for d in latest_decisions(conn) if number is None or d["cluster_id"] == number]
    sources = ["experiment.decisions", "experiment.results"]
    if not decisions:
        return unknown("which_to_scale", "No verdict has been saved yet. Evaluate the experiment on the Experiments page.", sources)
    rows = [{"group": PROFILES[d["cluster_id"]]["name"], "experiment_id": d["experiment_id"], "verdict": d["status"],
             "numerical_leader": d["numerical_leader"], "supported_winner": d["supported_winner"], "mature": d["mature"],
             "mode": str(d["mode"]), "rationale": d["rationale"]} for d in decisions]
    summary = " ".join(
        f"{r['group']}: {r['verdict']}" + (f", send message {r['supported_winner']}." if r["supported_winner"]
                                           else f", no supported winner (numerical leader: {r['numerical_leader']}).") for r in rows)
    return evidence("which_to_scale", "SIMULATED", summary, {"experiments": len(rows)}, rows, sources,
                    ["Verdicts rest on simulated outcomes.", "Without a SCALE verdict no message is proven better."])


def why_excluded(conn, role: Role, customer_id: str) -> dict:
    """Whether one customer may be contacted, with every reason code."""
    if not may_see_customers(role):
        return evidence("why_excluded", "NONE", "Your role may not look up individual customers.", status="FORBIDDEN")
    customer_id = str(customer_id).strip().upper()
    sources = ["source.channel_consents", "campaign.consent_updates", "source.suppression_list", "source.support_tickets",
               "campaign.audience", "campaign.audience_rechecks"]
    if not conn.execute(text("SELECT count(*) FROM source.customers WHERE customer_id = :c"), {"c": customer_id}).scalar_one():
        return unknown("why_excluded", f"There is no customer {customer_id[:20]} in the records, so there is no exclusion to explain.", ["source.customers"])
    # Checked at the lab's experiment start, the time the campaigns use
    start = conn.execute(text("SELECT audit.experiment_start()")).scalar_one()
    now = {channel: eligibility(customer_id, channel, start, conn=conn) for channel in CHANNELS}
    frozen = conn.execute(text(
        "SELECT c.name, a.campaign_id, a.eligible, array_to_string(a.reasons, ', ') AS reasons FROM campaign.audience a "
        "JOIN campaign.campaigns c USING (campaign_id) WHERE a.customer_id = :c ORDER BY c.name"), {"c": customer_id}).mappings().all()
    rechecks = conn.execute(text(
        "SELECT campaign_id, array_to_string(reasons, ', ') AS reasons FROM campaign.audience_rechecks WHERE customer_id = :c "
        "ORDER BY created_at"), {"c": customer_id}).mappings().all()
    rows = [{"check": f"{channel} now", "eligible": a.allowed, "reasons": ", ".join(a.reasons)} for channel, a in now.items()]
    rows += [{"check": f"audience of {r['name']}", "eligible": r["eligible"], "reasons": r["reasons"]} for r in frozen]
    rows += [{"check": f"dropped at recheck for {r['campaign_id']}", "eligible": False, "reasons": r["reasons"]} for r in rechecks]
    summary = f"{customer_id}: " + "; ".join(
        f"{channel} {'eligible' if a.allowed else 'excluded (' + ', '.join(a.reasons) + ')'}" for channel, a in now.items()) + "."
    unsure = any("UNKNOWN" in code or code == "NO_CONSENT_RECORD" for a in now.values() for code in a.reasons)
    return evidence("why_excluded", "SIMULATED", summary, {"customer_id": customer_id, "checked_as_at": str(start)}, rows, sources,
                    ["Consent is unknown or missing for at least one channel, so it is treated as no consent."] if unsure else [])


def pending_or_failed_sends(conn, role: Role) -> dict:
    """Live emails that have not gone through: waiting, unknown outcome, failed or blocked."""
    rows = conn.execute(text(
        "SELECT send_id, campaign_id, recipient_id, state, hold_reason, attempts FROM delivery.sends "
        "WHERE state IN ('QUEUED', 'ATTEMPTED', 'FAILED', 'BOUNCED', 'BLOCKED') ORDER BY queued_at")).mappings().all()
    total = conn.execute(text("SELECT count(*) FROM delivery.sends")).scalar_one()
    counts = {state: sum(r["state"] == state for r in rows) for state in ("QUEUED", "ATTEMPTED", "FAILED", "BOUNCED", "BLOCKED")}
    summary = (f"LIVE_TEST: {len(rows)} of {total} send(s) are pending or did not go through "
               f"(queued {counts['QUEUED']}, outcome unknown {counts['ATTEMPTED']}, failed {counts['FAILED'] + counts['BOUNCED']}, "
               f"blocked {counts['BLOCKED']}).")
    return evidence("pending_or_failed_sends", "LIVE_TEST", summary, {"total_sends": total, **counts}, [dict(r) for r in rows],
                    ["delivery.sends"], ["Simulated messages are never pending; they are in the response funnel."])


def live_activity(conn, role: Role) -> dict:
    """Live emails by state, and what real recipients did."""
    states = dict(conn.execute(text("SELECT state, count(*) FROM delivery.sends GROUP BY state")).all())
    did = dict(conn.execute(text("SELECT event_type, count(DISTINCT send_id) FROM delivery.events GROUP BY event_type")).all())
    sources = ["delivery.sends", "delivery.events"]
    if not states:
        return unknown("live_activity", "No live email has been sent.", sources, "LIVE_TEST")
    accepted = states.get("ACCEPTED", 0) + states.get("DELIVERED", 0)
    responded = conn.execute(text("SELECT count(DISTINCT send_id) FROM delivery.events")).scalar_one()
    rows = [{"kind": "send state", "value": k, "sends": v} for k, v in sorted(states.items())]
    rows += [{"kind": "recipient action", "value": k, "sends": v} for k, v in sorted(did.items())]
    summary = (f"LIVE_TEST: {accepted} email(s) accepted by the provider; clicked {did.get('CLICKED', 0)}, "
               f"mock checkout {did.get('MOCK_CHECKOUT', 0)}, opted out {did.get('OPTED_OUT', 0)}, no response recorded {max(accepted - responded, 0)}.")
    return evidence("live_activity", "LIVE_TEST", summary,
                    {"accepted": accepted, "responded": responded, "states": states, "actions": did}, rows, sources,
                    ["Delivery and opening are not reported by Gmail, so they are unknown, not zero.",
                     "A mock checkout is not a purchase, and test recipients say nothing about commercial uplift."])


def campaign_status(conn, role: Role, group=None) -> dict:
    """Campaigns and where each one is: draft, waiting, approved and so on."""
    number = None if group in (None, "") else group_id(group)
    if group not in (None, "") and number is None:
        return unknown("campaign_status", f"I do not know a customer group called '{group}'.")
    rows = [dict(r) for r in conn.execute(text(
        "SELECT campaign_id, name, cluster_id, channel, status FROM campaign.campaigns "
        "WHERE CAST(:g AS integer) IS NULL OR cluster_id = :g ORDER BY cluster_id, name"), {"g": number}).mappings()]
    if not rows:
        return unknown("campaign_status", "There are no campaigns for that.", ["campaign.campaigns"])
    counts = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    summary = f"{len(rows)} campaign(s): " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) + "."
    return evidence("campaign_status", "NONE", summary, {"by_status": counts}, rows, ["campaign.campaigns"],
                    ["Approved means allowed to send, not sent."])


# The only things the assistant can do, with the parameters each accepts
TOOLS = {
    "sends_on_date": (sends_on_date, ("on",)),
    "campaign_sends": (campaign_sends, ("campaign_name",)),
    "response_funnel": (response_funnel, ("group", "who")),
    "which_to_scale": (which_to_scale, ("group",)),
    "why_excluded": (why_excluded, ("customer_id",)),
    "pending_or_failed_sends": (pending_or_failed_sends, ()),
    "live_activity": (live_activity, ()),
    "campaign_status": (campaign_status, ("group",)),
}


def run(conn, name: str, params: dict, role: Role) -> dict:
    """Run one listed tool. Anything else, including unexpected parameters, is refused or ignored."""
    if name not in TOOLS:
        return unknown(str(name)[:40], "That is not something I can look up.")
    tool, accepted = TOOLS[name]
    given = {k: v for k, v in (params or {}).items() if k in accepted and v not in (None, "")}
    try:
        return tool(conn, role, **given)
    except TypeError:
        return evidence(name, "NONE", f"I need more detail: {', '.join(accepted)}.", status="AMBIGUOUS")
