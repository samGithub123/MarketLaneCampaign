"""Write the Phase 5 evidence files from the saved experiments and simulation runs.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.simulation.simulation_evidence

It needs the experiments from setup_experiments and the runs from runner. It only reads them: anything it
changes to demonstrate a behaviour happens inside a transaction that is rolled back.

It never compares variant A with variant B or with control on the saved runs. That comparison is the
pre-registered analysis, made at maturity in Phase 6.
"""
# Turns dictionaries into readable text
import json
# Counts events by type
from collections import Counter
# Changes one field of a record
from dataclasses import replace
# Dates and durations
from datetime import timedelta
# Path handles file locations
from pathlib import Path

# text() marks a string as SQL
from sqlalchemy import text

# The shared database connection
from app.db.session import engine
# The Markdown table helper
from app.modules.analytics.choose_k import markdown
# The plan reader
from app.modules.experiment.plans import get_plan
# The database side of the simulator
from app.modules.simulation import runner
# The pure simulator
from marketlane_sim import model
from marketlane_sim.policy import load_policy

import pandas as pd

# The project's evidence folder
EVIDENCE = Path(__file__).resolve().parents[5] / "evidence"


def show(value) -> str:
    # A JSON block for the Markdown file
    return "```json\n" + json.dumps(value, indent=2, default=str) + "\n```"


def table(rows: list) -> str:
    return markdown(pd.DataFrame(rows))


def event_rows(events) -> list:
    # Events as readable table rows (without the simulator's private "source" note)
    return [{"time": str(e.event_time), "event": e.event_type, "amount (INR)": "" if e.amount_inr is None else e.amount_inr} for e in events]


def by_customer(events) -> dict:
    grouped = {}
    for e in events:
        grouped.setdefault(e.customer_id, []).append(e)
    return grouped


def runs_file(conn, experiments: list) -> str:
    """The saved runs, and proof that running them again changes nothing."""
    saved = conn.execute(text(
        "SELECT r.run_id, c.name AS experiment, r.seed, r.policy_version, r.events, r.suppressed, r.events_fingerprint "
        "FROM sim.runs r JOIN experiment.plans p ON p.experiment_id = r.experiment_id AND p.version = r.experiment_version "
        "JOIN campaign.campaigns c USING (campaign_id) ORDER BY c.name, r.run_id")).mappings().all()
    replays = []
    for experiment_id, version in experiments:
        again = runner.simulate_experiment(conn, experiment_id, version, "trc_evidence")
        replays.append({"run": again["run_id"], "events rebuilt": again["events"], "new events saved": again["new_events"],
                        "fingerprint matches saved run": "yes" if again["replay"] else "NO SAVED RUN"})
    stored = conn.execute(text("SELECT event_type, count(*) AS events FROM sim.events GROUP BY event_type ORDER BY event_type")).mappings().all()
    return "\n".join([
        "# Simulation runs and replay proof", "",
        "Every event below is `SIMULATED` on the business clock. A run is identified by experiment, plan version, seed and a hash of the "
        "policy. Event IDs are stable, so running again cannot add a second event.", "",
        "## Saved runs", "", table([{**dict(r), "events_fingerprint": r["events_fingerprint"][:16] + "..."} for r in saved]), "",
        "## Running every experiment again", "", table(replays), "",
        "## Stored events by type (all experiments and arms together)", "", table([dict(r) for r in stored]), ""])


def behaviour_file(conn, experiment_id: str, version: int) -> str:
    """One demonstration for each required behaviour, on the Engaged regulars experiment."""
    policy = load_policy()
    plan = get_plan(conn, experiment_id, version)
    seed, send_at = plan["seed"], plan["starts_at"]
    economics, treatments = runner.load_economics(conn), runner.load_treatments(conn, plan)
    ids = list(conn.execute(text("SELECT customer_id FROM experiment.assignments WHERE experiment_id = :e AND experiment_version = :v ORDER BY customer_id"),
                            {"e": experiment_id, "v": version}).scalars())
    profiles = runner.load_profiles(conn, ids, send_at, plan["campaign_id"])
    _, events, _ = runner.build_events(conn, experiment_id, version, seed, policy)
    people = by_customer(events)
    control = set(conn.execute(text("SELECT customer_id FROM experiment.assignments WHERE experiment_id = :e AND experiment_version = :v AND arm = 'CONTROL'"),
                               {"e": experiment_id, "v": version}).scalars())
    out = ["# Simulator behaviour", "", f"Experiment `{experiment_id}` (Engaged regulars), seed {seed}, policy `{policy['version']}`. All outcomes are simulated.", ""]

    # SC11: organic purchases in control
    buyers = sorted(c for c in control if any(e.event_type == "PURCHASED" for e in people.get(c, [])))
    out += ["## SC11 control customers buy without any message", "",
            f"{len(buyers)} of {len(control)} control customers bought inside the window. None of them was sent anything "
            f"({sum(1 for c in control for e in people.get(c, []) if e.event_type == 'SENT')} send events in control).", "",
            f"Example, customer {buyers[0]}:", "", table(event_rows(people[buyers[0]])), ""]

    # SC12: a refund arrives later and changes the result
    refunded = next(c for c in sorted(people) if any(e.event_type == "REFUNDED" for e in people[c]))
    mine = people[refunded]
    bought = next(e for e in mine if e.event_type == "PURCHASED")
    refund = next(e for e in mine if e.event_type == "REFUNDED")
    early = model.visible_events(mine, bought.event_time)
    mature = model.visible_events(mine, plan["analysis_at"])
    out += ["## SC12 delayed refund changes retained value", "", f"Customer {refunded}:", "", table(event_rows(mine)), "",
            table([{"looked at": str(bought.event_time) + " (just after the order)", "retained purchase": model.retained_purchase(early), "contribution (INR)": model.contribution(early)},
                   {"looked at": str(plan["analysis_at"]) + " (maturity)", "retained purchase": model.retained_purchase(mature), "contribution (INR)": model.contribution(mature)}]), "",
            f"The refund arrives {(refund.event_time - bought.event_time).days} days after the order, so judging at the order would overstate the result.", ""]

    # SC15: distinct delivery states
    bounced = next(c for c in sorted(people) if any(e.event_type == "DELIVERY_FAILED" for e in people[c]))
    silent = next(c for c in sorted(people) if {e.event_type for e in people[c]} == {"SENT", "DELIVERED"})
    out += ["## SC15 bounce, no response and unsubscribe are different states", "",
            f"A bounced message ({bounced}); it is never opened or clicked:", "", table(event_rows(people[bounced])), "",
            f"Delivered but no response ({silent}); delivery is not read as an open:", "", table(event_rows(people[silent])), "",
            "Unsubscribes are their own event. Stopping later sends after a live opt-out is Phase 7.", ""]

    # SC07: fatigue lowers response, and the cap holds messages back
    discount = treatments["A"]

    def tally(extra_contacts: int) -> dict:
        kinds = Counter()
        for c in ids:
            person = replace(profiles[c], recent_contacts=extra_contacts)
            kinds.update(e.event_type for e in model.simulate(experiment_id, seed, "demo", person, discount, send_at, economics, policy))
        return {"recent contacts": extra_contacts, "sent": kinds["SENT"], "opened": kinds["OPENED"], "clicked": kinds["CLICKED"],
                "unsubscribed": kinds["UNSUBSCRIBED"], "purchased": kinds["PURCHASED"]}

    with conn.begin_nested() as savepoint:
        # Only A and B customers are ever messaged (the pool is not), so pick from those
        victims = list(conn.execute(text("SELECT customer_id FROM experiment.assignments WHERE experiment_id = :e AND experiment_version = :v "
                                         "AND arm IN ('A', 'B') ORDER BY customer_id LIMIT 5"), {"e": experiment_id, "v": version}).scalars())
        for number, c in enumerate(victims):
            for n in (1, 2):
                conn.execute(text("INSERT INTO campaign.contact_reservations (reservation_id, customer_id, channel, campaign_id, mode, scheduled_for, trace_id) "
                                  "VALUES (:r, :c, 'EMAIL', 'DEMO', 'SIMULATED', :at, 'evidence')"),
                             {"r": f"DEMO-{number}-{n}", "c": c, "at": send_at - timedelta(days=n)})
        _, _, held = runner.build_events(conn, experiment_id, version, seed, policy)
        savepoint.rollback()
    out += ["## SC07 overlapping campaigns: fatigue and the frequency cap", "",
            f"All {len(ids)} customers of the experiment and the same discount message, with only the number of recent contacts changed (a what-if, not saved):", "",
            table([tally(0), tally(1), tally(2)]), "",
            f"The cap is separate from fatigue: {len(victims)} A/B customers were given 2 reserved contacts in the past week (rolled back afterwards) "
            f"and the runner held back {held} of them at send time (the limit is 2 per 7 days).", ""]

    # SC09: identical treatments
    info = treatments["B"]
    halves = [ids[::2], ids[1::2]]
    rows = []
    for label, group in zip(("first half, labelled A", "second half, labelled B"), halves):
        kinds = Counter()
        for c in group:
            kinds.update(e.event_type for e in model.simulate(experiment_id, seed, "demo", profiles[c], info, send_at, economics, policy))
        rows.append({"group": label, "customers": len(group), "opened": kinds["OPENED"], "purchased": kinds["PURCHASED"],
                     "purchase rate": round(kinds["PURCHASED"] / len(group), 4)})
    out += ["## SC09 identical messages: differences are chance only", "",
            "Both halves get exactly the same message. The arm label is never part of a random draw, so for any one customer the same message "
            "gives the same events. Between two different sets of customers the counts differ only by chance, and Phase 4's gate refuses a winner "
            "for identical messages.", "", table(rows), ""]

    # Different customers, different bundles
    shoppers = {"value shopper": model.Profile("X", declared_category=discount.category, budget_band="VALUE"),
                "premium shopper": model.Profile("Y", declared_category=discount.category, budget_band="PREMIUM")}
    out += ["## Different customers respond differently to offer bundles", "",
            "How well each message fits (1.0 is neutral), from the policy's content and context rules:", "",
            table([{"customer": name, "discount message": round(model.message_factor(p, discount, send_at, policy), 2),
                    "information message": round(model.message_factor(p, info, send_at, policy), 2)} for name, p in shoppers.items()]), ""]
    return "\n".join(out)


def sensitivity_file(conn, experiments: list) -> str:
    """How much the totals move when a seed or an assumption changes. No arm is compared."""
    rows = []
    settings = [("standard", None, None), ("seed changed", 7, None), ("uplift halved", None, "uplift_half"),
                ("uplift doubled", None, "uplift_double"), ("strong fatigue", None, "strong_fatigue")]
    for label, seed, variant in settings:
        totals, buyers = Counter(), set()
        for experiment_id, version in experiments:
            plan = get_plan(conn, experiment_id, version)
            _, events, _ = runner.build_events(conn, experiment_id, version, plan["seed"] if seed is None else seed, load_policy(variant))
            totals.update(e.event_type for e in events)
            buyers |= {(experiment_id, e.customer_id) for e in events if e.event_type == "PURCHASED"}
        if label == "standard":
            baseline = buyers
        rows.append({"setting": label, "opened": totals["OPENED"], "clicked": totals["CLICKED"], "purchased": totals["PURCHASED"],
                     "refunded": totals["REFUNDED"], "buyers different from standard": len(buyers ^ baseline)})
    return "\n".join([
        "# Sensitivity check", "",
        "All four experiments, A, B and control added together (no arm is compared here). Each row changes one thing. "
        "A changed seed reshuffles who buys; a changed assumption moves only the customers it affects, because the random draws stay the same.", "",
        table(rows), "",
        "Strong fatigue changes nothing here because no customer in these experiments had a message in the 7 days before the send; "
        "its effect is shown in the what-if table in simulation_behaviour.md.", "",
        "The message effects are assumptions, so Phase 6 must report whether its decision survives these settings.", ""])


def main() -> None:
    with engine.connect() as conn:
        transaction = conn.begin()
        try:
            experiments = [tuple(r) for r in runner.assigned_experiments(conn)]
            engaged = conn.execute(text(
                "SELECT p.experiment_id, p.version FROM experiment.plans p JOIN campaign.campaigns c USING (campaign_id) "
                "WHERE c.name = 'Sim test: Engaged regulars' ORDER BY p.version DESC LIMIT 1")).first()
            if not experiments or engaged is None:
                raise SystemExit("run setup_experiments and runner first")
            (EVIDENCE / "simulation_runs.md").write_text(runs_file(conn, experiments), encoding="utf-8")
            (EVIDENCE / "simulation_behaviour.md").write_text(behaviour_file(conn, *engaged), encoding="utf-8")
            (EVIDENCE / "simulation_sensitivity.md").write_text(sensitivity_file(conn, experiments), encoding="utf-8")
        finally:
            # Nothing this script did is kept
            transaction.rollback()
    print("written evidence/simulation_runs.md, simulation_behaviour.md, simulation_sensitivity.md")


if __name__ == "__main__":
    main()
