"""Outcome metrics for an experiment: one row per randomized customer, then totals per arm.

The primary metric is retained contribution per customer. Every randomized A, B and CONTROL customer counts,
including those whose message bounced, who did nothing, or who lost money. Opens and clicks are reported as
engagement only; they never make a winner.
"""
# Dates and durations
from datetime import timedelta

# Tables of customers
import pandas as pd
# text() marks a string as SQL
from sqlalchemy import text

# The refusal type
from app.modules.campaign_flow import FlowError
# The plan reader
from app.modules.experiment.plans import get_plan

# The arms that are compared (the rollout pool is excluded from test analysis)
TESTED_ARMS = ("A", "B", "CONTROL")
# Money and count columns, all starting at zero for every customer
MONEY = ["gross_inr", "discount_inr", "refund_inr", "cogs_inr", "cogs_recovered_inr", "fulfilment_inr",
         "shipping_subsidy_inr", "return_handling_inr", "contact_cost_inr"]
FLAGS = ["sent", "delivery_failed", "delivered", "opened", "clicked", "unsubscribed", "purchased", "refunded"]
# Which flag each event type switches on
FLAG_FOR = {"SENT": "sent", "DELIVERY_FAILED": "delivery_failed", "DELIVERED": "delivered", "OPENED": "opened",
            "CLICKED": "clicked", "UNSUBSCRIBED": "unsubscribed"}


def customer_outcomes(assignments, events, start, as_of, purchase_days: int = 7, maturity_days: int = 14) -> pd.DataFrame:
    """One row per assignment: flags, money and contribution as known at `as_of`.

    `assignments` are (assignment_id, customer_id, arm); `events` are mappings with assignment_id, event_type,
    event_time, amount_inr and details. A purchase counts if it happens in [start, start + purchase_days); its
    refund counts if it happens before start + maturity_days. Nothing later than `as_of` is visible.
    """
    rows = {a: {"assignment_id": a, "customer_id": c, "arm": arm, **{f: 0 for f in FLAGS}, **{m: 0.0 for m in MONEY}}
            for a, c, arm in assignments if arm in TESTED_ARMS}
    purchase_end, refund_end = start + timedelta(days=purchase_days), start + timedelta(days=maturity_days)
    seen = set()
    # Purchases first (in time order), so a refund can be matched to a purchase that was counted
    for e in sorted(events, key=lambda e: (e["event_time"], e["event_type"] != "PURCHASED")):
        row = rows.get(e["assignment_id"])
        kind, when, details = e["event_type"], e["event_time"], e["details"]
        # Not one of ours, not visible yet, or a repeat of an event already counted
        if row is None or when > as_of or (e["assignment_id"], kind, when) in seen:
            continue
        seen.add((e["assignment_id"], kind, when))
        if kind in FLAG_FOR:
            row[FLAG_FOR[kind]] = 1
            if kind == "SENT":
                row["contact_cost_inr"] += float(details.get("contact_cost_inr", 0))
        elif kind == "PURCHASED" and start <= when < purchase_end:
            row["purchased"] = 1
            row["gross_inr"] += float(details["list_value_inr"])
            row["discount_inr"] += float(details["discount_inr"])
            row["cogs_inr"] += float(details["cogs_inr"])
            row["fulfilment_inr"] += float(details["fulfilment_inr"])
            row["shipping_subsidy_inr"] += float(details["shipping_subsidy_inr"])
        elif kind == "REFUNDED" and row["purchased"] and when < refund_end:
            row["refunded"] = 1
            row["refund_inr"] += float(e["amount_inr"])
            row["cogs_recovered_inr"] += float(details["cogs_recovered_inr"])
            row["return_handling_inr"] += float(details["return_handling_inr"])
    table = pd.DataFrame(list(rows.values()), columns=["assignment_id", "customer_id", "arm", *FLAGS, *MONEY])
    # gross - discount - refund - COGS + recovered - fulfilment - subsidy - return handling - contact
    table["contribution_inr"] = (table.gross_inr - table.discount_inr - table.refund_inr - table.cogs_inr + table.cogs_recovered_inr
                                 - table.fulfilment_inr - table.shipping_subsidy_inr - table.return_handling_inr
                                 - table.contact_cost_inr).round(2)
    table["retained_purchase"] = ((table.purchased == 1) & (table.refunded == 0)).astype(int)
    return table


def arm_summary(table: pd.DataFrame) -> dict:
    """Totals and per-customer figures for each tested arm. The denominator is everyone assigned to the arm."""
    summary = {}
    for arm in TESTED_ARMS:
        part = table[table.arm == arm]
        n = len(part)
        summary[arm] = {
            "customers": n,
            "contribution_per_customer_inr": round(float(part.contribution_inr.sum()) / n, 2) if n else 0.0,
            "retained_purchase_rate": round(float(part.retained_purchase.sum()) / n, 4) if n else 0.0,
            "contribution_total_inr": round(float(part.contribution_inr.sum()), 2),
            "retained_purchasers": int(part.retained_purchase.sum()),
            **{flag: int(part[flag].sum()) for flag in FLAGS},
            **{name: round(float(part[name].sum()), 2) for name in MONEY},
        }
    return summary


def standard_run(conn, experiment_id: str, version: int, seed: int) -> str:
    """The saved simulation run that counts: the plan's seed and the standard policy, not a sensitivity variant."""
    run_id = conn.execute(text("SELECT run_id FROM sim.runs WHERE experiment_id = :e AND experiment_version = :v AND seed = :s "
                               "AND position('+' IN policy_version) = 0 ORDER BY created_at DESC, run_id LIMIT 1"),
                          {"e": experiment_id, "v": version, "s": seed}).scalar_one_or_none()
    if run_id is None:
        raise FlowError(409, "There are no simulated outcomes for this experiment yet", ["NO_OUTCOMES"])
    return run_id


def load_outcomes(conn, experiment_id: str, version: int, as_of, run_id: str | None = None) -> tuple[pd.DataFrame, str]:
    """Customer outcomes from the saved events, as known at business time `as_of`. Returns the table and the run used."""
    plan = get_plan(conn, experiment_id, version)
    if plan is None:
        raise FlowError(404, "No such plan", ["UNKNOWN_PLAN"])
    run_id = run_id or standard_run(conn, experiment_id, version, plan["seed"])
    assignments = conn.execute(text("SELECT assignment_id, customer_id, arm FROM experiment.assignments "
                                    "WHERE experiment_id = :e AND experiment_version = :v ORDER BY assignment_id"),
                               {"e": experiment_id, "v": version}).all()
    events = conn.execute(text("SELECT assignment_id, event_type, event_time, amount_inr, details FROM sim.events WHERE run_id = :r"),
                          {"r": run_id}).mappings().all()
    table = customer_outcomes(assignments, events, plan["starts_at"], as_of, plan["purchase_window_days"], plan["maturity_days"])
    return table, run_id
