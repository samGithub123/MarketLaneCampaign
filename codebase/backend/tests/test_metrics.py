"""Outcome metrics: everyone counted, refunds deducted, late and repeated events ignored, control purchases kept. SC11, SC12."""
# Business times
from datetime import datetime, timedelta

# The test framework
import pytest

# The rolled-back connection and the experiment helpers
from tests.test_approval_flow import conn, remove_logged_refusals  # noqa: F401
from tests.test_experiments_api import frozen_and_assigned, remove_experiment_audit_rows  # noqa: F401
# The code being tested
from app.modules.campaign_flow import FlowError
from app.modules.experiment import metrics, plans
from app.modules.simulation import runner
from marketlane_sim import model

START = datetime(2026, 1, 5, 10, 0)
MATURE = START + timedelta(days=14)
# Four customers: a buyer, a buyer who returns, someone whose message bounced, and a pool customer
ASSIGNED = [("a1", "C1", "A"), ("a2", "C2", "CONTROL"), ("a3", "C3", "A"), ("a4", "C4", "POOL")]


def event(assignment, kind, days, amount=None, **details):
    return {"assignment_id": assignment, "event_type": kind, "event_time": START + timedelta(days=days), "amount_inr": amount, "details": details}


def bought(assignment, days, value=1000.0, discount=100.0):
    return event(assignment, "PURCHASED", days, value - discount, list_value_inr=value, discount_inr=discount, cogs_inr=500,
                 fulfilment_inr=45, shipping_subsidy_inr=0)


def returned(assignment, days, amount=900.0):
    return event(assignment, "REFUNDED", days, amount, cogs_recovered_inr=425, return_handling_inr=35)


def outcomes(events, as_of=MATURE):
    return metrics.customer_outcomes(ASSIGNED, events, START, as_of).set_index("customer_id")


def test_contribution_formula_and_contact_cost():
    table = outcomes([event("a1", "SENT", 0, contact_cost_inr=0.08), bought("a1", 1)])
    # 1000 - 100 - 500 - 45 - 0.08
    assert table.loc["C1", "contribution_inr"] == 354.92 and table.loc["C1", "retained_purchase"] == 1


def test_every_tested_customer_is_counted_and_the_pool_is_not():
    table = outcomes([event("a3", "SENT", 0, contact_cost_inr=0.08), event("a3", "DELIVERY_FAILED", 0)])
    assert sorted(table.index) == ["C1", "C2", "C3"]
    summary = metrics.arm_summary(table.reset_index())
    # The bounced customer stays in the denominator of A with a small loss
    assert summary["A"]["customers"] == 2 and summary["A"]["delivery_failed"] == 1 and summary["A"]["contribution_total_inr"] == -0.08


def test_control_purchases_are_kept():
    table = outcomes([bought("a2", 2, discount=0)])
    assert table.loc["C2", "purchased"] == 1 and table.loc["C2", "contribution_inr"] == 455


def test_refund_makes_the_result_negative_and_early_looks_cannot_see_it():
    events = [bought("a1", 1), returned("a1", 6)]
    # 1000-100-900-500+425-45-35
    assert outcomes(events).loc["C1", "contribution_inr"] == -155
    early = outcomes(events, as_of=START + timedelta(days=2))
    assert early.loc["C1", "contribution_inr"] == 355 and early.loc["C1", "retained_purchase"] == 1


def test_purchases_outside_the_window_are_ignored():
    table = outcomes([bought("a1", 7), bought("a2", 9)])
    assert table.purchased.sum() == 0 and table.contribution_inr.sum() == 0
    # A refund for a purchase that did not count is ignored too
    assert outcomes([bought("a1", 8), returned("a1", 9)]).refund_inr.sum() == 0


def test_a_repeated_event_is_counted_once():
    table = outcomes([bought("a1", 1), bought("a1", 1), event("a1", "OPENED", 1), event("a1", "OPENED", 1)])
    assert table.loc["C1", "gross_inr"] == 1000 and table.loc["C1", "opened"] == 1


def test_saved_outcomes_match_the_simulator(conn):
    experiment_id, assigned = frozen_and_assigned()
    runner.simulate_experiment(conn, experiment_id, 1, "trc_test")
    plan = plans.get_plan(conn, experiment_id, 1)
    table, run_id = metrics.load_outcomes(conn, experiment_id, 1, plan["analysis_at"])
    # One row for every A, B and CONTROL customer
    assert len(table) == sum(assigned["arm_counts"][arm] for arm in ("A", "B", "CONTROL"))
    # The money agrees with the simulator's own total
    _, events, _ = runner.build_events(conn, experiment_id, 1, plan["seed"], runner.load_policy())
    assert table.contribution_inr.sum() == pytest.approx(model.contribution(events), abs=0.5)


def test_no_outcomes_is_refused(conn):
    experiment_id, _ = frozen_and_assigned()
    with pytest.raises(FlowError) as error:
        metrics.load_outcomes(conn, experiment_id, 1, MATURE)
    assert error.value.reasons == ["NO_OUTCOMES"]
