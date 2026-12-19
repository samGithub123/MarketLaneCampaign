"""Run the simulator for an assigned experiment and save the events.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.simulation.runner

It simulates every assigned experiment. Running it again adds nothing: event IDs are stable.
Only A, B and CONTROL are simulated; the rollout POOL stays untouched. Customers in A or B who fail the
consent, suppression, ticket or frequency check at send time get no message but stay in their arm.
The output shows counts only, not results per arm: those are read at maturity (Phase 6).
"""
# Turns dictionaries into text for the database
import json
# Replaces fields of a record
from dataclasses import replace
# Dates and durations
from datetime import timedelta

# text() marks a string as SQL
from sqlalchemy import text

# The shared database connection
from app.db.session import engine
# One ID per action
from app.core.trace import new_trace_id
# The refusal type
from app.modules.campaign_flow import FlowError
# The send-time safety checks
from app.modules.eligibility import eligibility_many
# The plan reader
from app.modules.experiment.plans import get_plan
# The pure simulator (the package path is set up by app.modules.simulation)
from marketlane_sim import model
from marketlane_sim.policy import config_hash, load_policy

# The arms that are simulated; the rollout pool is left alone
SIMULATED_ARMS = ("A", "B", "CONTROL")


def load_economics(conn) -> model.Economics:
    """Average cost rules from the product data and the historical contact cost."""
    row = conn.execute(text(
        "SELECT avg(e.unit_cogs_inr::numeric / NULLIF(p.list_price_inr::numeric, 0)) AS ratio, avg(e.fulfilment_cost_inr::numeric) AS fulfil, "
        "avg(e.return_handling_inr::numeric) AS handling, avg(e.cogs_recovery_fraction::numeric) AS recovery "
        "FROM source.product_economics e JOIN source.products p USING (sku)")).one()
    contact = conn.execute(text("SELECT avg(contact_cost_inr::numeric) FROM source.campaign_deliveries")).scalar_one()
    return model.Economics(round(float(row.ratio), 4), round(float(row.fulfil), 2), round(float(row.handling), 2),
                           round(float(row.recovery), 4), round(float(contact), 2))


def load_profiles(conn, customer_ids, send_at, campaign_id: str) -> dict:
    """What the simulator may know about each customer: pre-cutoff features, preferences and recent contact load."""
    rows = conn.execute(text(
        "SELECT f.customer_id, f.orders_90d, f.orders_24m, f.cart_adds_90d, f.ordered_value_inr, f.declared_category, f.top_category, "
        "f.tickets_open, p.preferred_language, p.preferred_channel, p.preferred_send_hour, p.declared_budget_band "
        "FROM features.customer_features_v1 f JOIN source.customer_preferences p USING (customer_id) "
        "WHERE f.customer_id = ANY(:ids)"), {"ids": list(customer_ids)}).all()
    # Messages in the 7 days before the send, from history and from other campaigns' reservations
    recent = dict(conn.execute(text(
        "SELECT customer_id, count(*) FROM ("
        "  SELECT customer_id FROM source.campaign_deliveries WHERE CAST(sent_at AS timestamp) >= :from AND CAST(sent_at AS timestamp) < :to"
        "  UNION ALL SELECT customer_id FROM campaign.contact_reservations WHERE scheduled_for >= :from AND scheduled_for < :to"
        "  AND status <> 'RELEASED' AND campaign_id <> :c) x GROUP BY customer_id"),
        {"from": send_at - timedelta(days=7), "to": send_at, "c": campaign_id}).all())
    return {r.customer_id: model.Profile(
        r.customer_id, int(r.orders_90d), int(r.orders_24m), int(r.cart_adds_90d),
        float(r.ordered_value_inr) / int(r.orders_24m) if r.orders_24m else None,
        r.declared_category, r.top_category, r.preferred_language, r.preferred_channel, int(r.preferred_send_hour),
        r.declared_budget_band, int(r.tickets_open), int(recent.get(r.customer_id, 0))) for r in rows}


def load_treatments(conn, plan: dict) -> dict:
    """One Treatment per variant, from the frozen message snapshot and its approved offer."""
    treatments = {}
    for variant in plan["bundle"]["variants"]:
        row = conn.execute(text(
            "SELECT o.offer_id, o.category, o.offer_type, o.discount_pct, o.discount_cap_inr, o.min_basket_inr, o.shipping_subsidy_inr, "
            "s.channel, s.language FROM campaign.message_snapshots s JOIN source.offer_catalog o USING (offer_id) "
            "WHERE s.snapshot_id = :s"), {"s": variant["snapshot_id"]}).one()
        treatments[variant["label"]] = model.Treatment(
            row.offer_id, row.category, row.offer_type, float(row.discount_pct), float(row.discount_cap_inr),
            float(row.min_basket_inr), float(row.shipping_subsidy_inr), row.channel, row.language)
    return treatments


def build_events(conn, experiment_id: str, version: int, seed: int, policy: dict) -> tuple[dict, list, int]:
    """Simulate without saving. Returns the plan, the events and how many A/B customers were held back at send time."""
    plan = get_plan(conn, experiment_id, version)
    if plan is None or plan["status"] != "FROZEN":
        raise FlowError(409, "Freeze the plan before simulating", ["PLAN_NOT_FROZEN"])
    rows = conn.execute(text("SELECT assignment_id, customer_id, arm FROM experiment.assignments "
                             "WHERE experiment_id = :e AND experiment_version = :v AND arm = ANY(:arms) ORDER BY assignment_id"),
                        {"e": experiment_id, "v": version, "arms": list(SIMULATED_ARMS)}).all()
    if not rows:
        raise FlowError(409, "Assign customers before simulating", ["NOT_ASSIGNED"])
    send_at = plan["starts_at"]
    profiles = load_profiles(conn, [r.customer_id for r in rows], send_at, plan["campaign_id"])
    treatments, economics = load_treatments(conn, plan), load_economics(conn)
    # Safety checks come first, however attractive the simulated response might be
    to_message = [r.customer_id for r in rows if r.arm != "CONTROL"]
    allowed = eligibility_many(to_message, plan["bundle"]["channel"], send_at, plan["bundle"]["mode"], conn)
    events, suppressed = [], 0
    for r in rows:
        treatment = treatments.get(r.arm)
        if treatment is not None and not allowed[r.customer_id].allowed:
            # No message, but the customer keeps the arm and can still buy on their own
            treatment, suppressed = None, suppressed + 1
        # The experiment ID keys the draws, so changing a policy setting does not reshuffle everyone's luck
        events.extend(model.simulate(experiment_id, seed, r.assignment_id, profiles[r.customer_id], treatment, send_at, economics, policy))
    return plan, events, suppressed


def simulate_experiment(conn, experiment_id: str, version: int, trace_id: str, seed: int | None = None, variant: str | None = None) -> dict:
    """Simulate one experiment version and save the run. A replay saves nothing new."""
    policy = load_policy(variant)
    plan = get_plan(conn, experiment_id, version)
    seed = plan["seed"] if seed is None and plan else seed
    plan, events, suppressed = build_events(conn, experiment_id, version, seed, policy)
    digest = config_hash(policy)
    run_id = f"SIM-{experiment_id}-v{version}-s{seed}-{digest[:8]}"
    # Event IDs belong to the run, so two settings can be stored side by side
    events = [replace(e, event_id=f"{run_id}:{e.customer_id}:{e.event_type}") for e in events]
    fingerprint = model.events_fingerprint(events)
    earlier = conn.execute(text("SELECT events_fingerprint FROM sim.runs WHERE run_id = :r"), {"r": run_id}).scalar_one_or_none()
    if earlier is not None:
        # Same seed and rules must give the same events; a difference means the inputs changed
        if earlier != fingerprint:
            raise FlowError(409, "The inputs changed since this run was saved", ["RUN_CHANGED"])
        return {"run_id": run_id, "events": len(events), "new_events": 0, "suppressed": suppressed, "fingerprint": fingerprint, "replay": True}
    conn.execute(text(
        "INSERT INTO sim.runs (run_id, experiment_id, experiment_version, seed, policy_version, policy_hash, policy, send_at, "
        "suppressed, events, events_fingerprint, trace_id) VALUES (:r, :e, :v, :seed, :pv, :ph, CAST(:p AS jsonb), :at, :s, :n, :f, :t)"),
        {"r": run_id, "e": experiment_id, "v": version, "seed": seed, "pv": policy["version"], "ph": digest, "p": json.dumps(policy),
         "at": plan["starts_at"], "s": suppressed, "n": len(events), "f": fingerprint, "t": trace_id})
    conn.execute(text(
        "INSERT INTO sim.events (event_id, assignment_id, event_type, event_time, amount_inr, policy_version, trace_id, run_id, details) "
        "VALUES (:id, :a, :k, :at, :amt, :pv, :t, :r, CAST(:d AS jsonb)) ON CONFLICT (event_id) DO NOTHING"),
        [{"id": e.event_id, "a": e.assignment_id, "k": e.event_type, "at": e.event_time, "amt": e.amount_inr, "pv": policy["version"],
          "t": trace_id, "r": run_id, "d": json.dumps(e.details)} for e in events])
    return {"run_id": run_id, "events": len(events), "new_events": len(events), "suppressed": suppressed, "fingerprint": fingerprint,
            "replay": False}


def assigned_experiments(conn) -> list:
    # Every plan version that has customers assigned
    return conn.execute(text("SELECT DISTINCT experiment_id, experiment_version FROM experiment.assignments ORDER BY 1, 2")).all()


def main() -> None:
    with engine.connect() as conn:
        found = assigned_experiments(conn)
    if not found:
        raise SystemExit("no assigned experiment yet: run app.modules.simulation.setup_experiments first")
    for experiment_id, version in found:
        # One transaction per experiment: all its events are saved, or none
        with engine.begin() as conn:
            result = simulate_experiment(conn, experiment_id, version, new_trace_id())
        print(f"{result['run_id']}: {result['events']} events, {result['new_events']} new, "
              f"{result['suppressed']} held back at send time, fingerprint {result['fingerprint'][:12]}")


if __name__ == "__main__":
    main()
