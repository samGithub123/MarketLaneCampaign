"""Random assignment inside a group: who gets message A, message B, no message (control) or stays in the rollout pool.

The draw uses a hash of (seed, experiment, customer), not Python's random numbers and not row order. So the
same plan always gives the same arms, whatever order the customers arrive in, and anyone can re-run it to check.
"""
# Makes the fingerprints used for the draw and for the manifest
import hashlib
# Counts customers per arm
from collections import Counter
# Cuts a list of rows into chunks for saving
from itertools import islice

# text() marks a string as SQL
from sqlalchemy import text

# The refusal type, shared with the campaign flow
from app.modules.campaign_flow import FlowError
# The plan helpers and the arm order
from app.modules.experiment.plans import ARMS, eligible_customers, fingerprint, get_plan


def draw_key(seed: int, experiment_id: str, customer_id: str) -> int:
    """A repeatable pseudo-random number for one customer (the first 8 bytes of a SHA-256)."""
    digest = hashlib.sha256(f"{seed}:{experiment_id}:{customer_id}".encode()).digest()
    # Read the first 8 bytes as a whole number
    return int.from_bytes(digest[:8], "big")


def arm_sizes(total: int, split: dict) -> dict:
    """How many customers each arm gets. Whole numbers only; leftovers go to the largest fractions.

    Rounding rule (documented): every arm first gets the whole part of share x total. The few customers still
    unplaced go one each to the arms with the largest fractional parts, ties broken in the order A, B, CONTROL, POOL.
    """
    # The exact (fractional) size of each arm
    exact = {arm: split[arm] * total for arm in ARMS}
    # Start from the whole parts
    sizes = {arm: int(exact[arm]) for arm in ARMS}
    # How many customers are still unplaced
    left = total - sum(sizes.values())
    # Arms with the biggest fractions first; the arm order breaks ties
    order = sorted(ARMS, key=lambda arm: (-(exact[arm] - sizes[arm]), ARMS.index(arm)))
    # Give one extra customer to each of the first `left` arms
    for arm in order[:left]:
        sizes[arm] += 1
    return sizes


def assign_arms(customer_ids, split: dict, seed: int, experiment_id: str) -> dict:
    """Map every customer to exactly one arm. Same inputs and seed always give the same answer."""
    # Sort by the hash draw (customer id breaks the near-impossible tie), so input order is irrelevant
    ranked = sorted(set(customer_ids), key=lambda c: (draw_key(seed, experiment_id, c), c))
    sizes = arm_sizes(len(ranked), split)
    result, start = {}, 0
    # Cut the ranked list into consecutive blocks, one per arm
    for arm in ARMS:
        for customer in ranked[start:start + sizes[arm]]:
            result[customer] = arm
        start += sizes[arm]
    return result


def assignment_fingerprint(assignments: dict) -> str:
    # One SHA-256 over every "customer:arm" line in order: two runs match only if every customer got the same arm
    lines = "\n".join(f"{c}:{assignments[c]}" for c in sorted(assignments))
    return hashlib.sha256(lines.encode()).hexdigest()


def chunks(rows, size=1000):
    # Yield the rows in lists of `size`, so the insert is not one huge statement
    iterator = iter(rows)
    while batch := list(islice(iterator, size)):
        yield batch


def run_assignment(conn, experiment_id: str, version: int, trace_id: str) -> dict:
    """Assign the frozen audience to arms and save the result. Allowed once per plan version."""
    plan = get_plan(conn, experiment_id, version)
    if plan is None:
        raise FlowError(404, "No such plan", ["UNKNOWN_PLAN"])
    # The plan must be frozen first (the database enforces this too)
    if plan["status"] != "FROZEN":
        raise FlowError(409, "Freeze the plan before assigning customers", ["PLAN_NOT_FROZEN"])
    # An experiment is assigned once: a second draw would be a different experiment
    existing = conn.execute(text("SELECT count(*) FROM experiment.assignments WHERE experiment_id = :e AND experiment_version = :v"),
                            {"e": experiment_id, "v": version}).scalar_one()
    if existing:
        raise FlowError(409, "This plan version has already been assigned", ["ALREADY_ASSIGNED"])
    # The customers: the frozen eligible audience. Later opt-outs stay in (they keep their arm)
    customers = eligible_customers(conn, plan["campaign_id"])
    # The list must still be exactly the one written into the plan
    if fingerprint(customers) != plan["population"]["fingerprint"]:
        raise FlowError(409, "The audience no longer matches the frozen plan", ["POPULATION_CHANGED"])
    arms = assign_arms(customers, plan["split"], plan["seed"], experiment_id)
    # One row per customer; the same business-clock time for all, the plan's start
    rows = [{"id": f"{experiment_id}-v{version}-{c}", "e": experiment_id, "v": version, "c": c,
             "g": str(plan["cluster_id"]), "arm": arm, "seed": plan["seed"], "at": plan["starts_at"], "t": trace_id}
            for c, arm in arms.items()]
    for batch in chunks(rows):
        conn.execute(text(
            "INSERT INTO experiment.assignments (assignment_id, experiment_id, experiment_version, customer_id, cluster_id, "
            "arm, seed, assigned_at, trace_id) VALUES (:id, :e, :v, :c, :g, :arm, :seed, :at, :t)"), batch)
    return manifest(conn, experiment_id, version)


def stored_assignments(conn, experiment_id: str, version: int) -> dict:
    # What is saved: customer -> arm
    rows = conn.execute(text("SELECT customer_id, arm FROM experiment.assignments "
                             "WHERE experiment_id = :e AND experiment_version = :v"), {"e": experiment_id, "v": version})
    return {customer: arm for customer, arm in rows}


def manifest(conn, experiment_id: str, version: int) -> dict:
    """What was assigned: counts per cluster and arm, the seed, and a fingerprint of every assignment."""
    plan = get_plan(conn, experiment_id, version)
    saved = stored_assignments(conn, experiment_id, version)
    counts = Counter(saved.values())
    return {"experiment_id": experiment_id, "version": version, "plan_hash": plan["plan_hash"], "seed": plan["seed"],
            "split": plan["split"], "cluster_id": plan["cluster_id"], "total": len(saved),
            "arm_counts": {arm: counts.get(arm, 0) for arm in ARMS},
            "assignment_fingerprint": assignment_fingerprint(saved) if saved else None}


def verify_reproducible(conn, experiment_id: str, version: int) -> dict:
    """Redraw from the plan alone and compare with what is saved. Any difference is reported."""
    plan = get_plan(conn, experiment_id, version)
    saved = stored_assignments(conn, experiment_id, version)
    # The redraw uses the customers in a DIFFERENT order, to show the order does not matter
    customers = sorted(saved, reverse=True)
    again = assign_arms(customers, plan["split"], plan["seed"], experiment_id)
    different = sorted(c for c in saved if saved[c] != again.get(c))
    return {"identical": not different and len(again) == len(saved), "customers": len(saved), "differences": len(different),
            "saved_fingerprint": assignment_fingerprint(saved), "redraw_fingerprint": assignment_fingerprint(again)}
