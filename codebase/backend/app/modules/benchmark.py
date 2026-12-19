"""The 30-day classroom load: 10 campaigns x 5,000 synthetic customers = 50,000 simulated outcomes. Writes nothing to the database.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.benchmark
It writes evidence/load_benchmark.md.
"""
# Which computer ran it
import platform
# Measures time
import time
# Copies a profile under a new ID
from dataclasses import replace
# Path handles file locations
from pathlib import Path

# text() marks a string as SQL
from sqlalchemy import text

from app.db.session import engine
from app.modules.eligibility import eligibility_many
from app.modules.experiment.plans import get_plan
from app.modules.simulation import runner
# The response model (runner has already put the simulator folder on the path)
from marketlane_sim import model
from marketlane_sim.policy import load_policy

FILE = Path(__file__).resolve().parents[4] / "evidence" / "load_benchmark.md"
CAMPAIGNS, CUSTOMERS = 10, 5000


def main() -> None:
    policy = load_policy(None)
    with engine.connect() as conn:
        found = conn.execute(text("SELECT experiment_id, version FROM experiment.plans WHERE status = 'FROZEN' ORDER BY experiment_id")).first()
        if found is None:
            raise SystemExit("freeze and assign an experiment first")
        plan = get_plan(conn, found.experiment_id, found.version)
        ids = list(conn.execute(text("SELECT customer_id FROM source.customers ORDER BY customer_id LIMIT :n"), {"n": CUSTOMERS}).scalars())
        started = time.perf_counter()
        profiles = runner.load_profiles(conn, ids, plan["starts_at"], plan["campaign_id"])
        loaded = time.perf_counter() - started
        started = time.perf_counter()
        eligibility_many(ids, "EMAIL", plan["starts_at"], "SIMULATED", conn)
        checked = time.perf_counter() - started
        treatments, economics = runner.load_treatments(conn, plan), runner.load_economics(conn)
        size = conn.execute(text("SELECT pg_size_pretty(pg_database_size(current_database()))")).scalar_one()
    people = list(profiles.values())
    outcomes, events, started = 0, 0, time.perf_counter()
    for campaign in range(CAMPAIGNS):
        for number, person in enumerate(people):
            # One third each: message A, message B, no message
            arm = ("A", "B", "CONTROL")[number % 3]
            made = model.simulate(f"BENCH-{campaign}", plan["seed"], f"bench-{campaign}-{number}", replace(person), treatments.get(arm),
                                  plan["starts_at"], economics, policy)
            outcomes, events = outcomes + 1, events + len(made)
    simulated = time.perf_counter() - started
    lines = ["# Load benchmark: the 30-day classroom shape", "",
             f"Run on one computer ({platform.system()} {platform.release()}, {platform.processor() or 'processor not reported'}), "
             "single process, local PostgreSQL. Nothing was saved, so database write time and storage for these events are not included.", "",
             "| Measure | Result |", "|---|---|",
             f"| Campaigns x customers | {CAMPAIGNS} x {len(people)} |",
             f"| Simulated customer outcomes | {outcomes} |",
             f"| Events produced | {events} |",
             f"| Time to simulate them | {simulated:.1f} s ({outcomes / simulated:.0f} outcomes per second) |",
             f"| Loading {len(people)} customer profiles | {loaded:.2f} s |",
             f"| Eligibility check for {len(ids)} customers | {checked:.2f} s |",
             f"| Current database size | {size} |", "",
             "External cost of this load: none (no provider or model calls).", ""]
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[4:-3]))


if __name__ == "__main__":
    main()
