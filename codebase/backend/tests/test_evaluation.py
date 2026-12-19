"""Statistics and verdicts: corrections, intervals, harm despite clicks (SC10), immaturity (SC22), small groups (SC08)."""
# Tables of customers
import pandas as pd
# The test framework
import pytest

# The rolled-back connection and the experiment helpers
from tests.test_approval_flow import conn, remove_logged_refusals  # noqa: F401
from tests.test_experiments_api import frozen_and_assigned, remove_experiment_audit_rows  # noqa: F401
# The code being tested
from app.modules.experiment import evaluation, plans
from app.modules.simulation import runner

# The frozen thresholds
PLAN = {"practical_effect_inr": 25, "guardrail_inr": 5, "confidence_level": 0.95}


def table(a, b, control, clicks_a=0, clicks_b=0):
    # Customer rows with the given contributions per arm
    rows = []
    for arm, values, clicks in (("A", a, clicks_a), ("B", b, clicks_b), ("CONTROL", control, 0)):
        for i, value in enumerate(values):
            rows.append({"arm": arm, "contribution_inr": value, "retained_purchase": int(value > 0), "opened": int(i < clicks),
                         "clicked": int(i < clicks), "unsubscribed": 0})
    return pd.DataFrame(rows)


def verdict(data, blockers=()):
    results = [evaluation.compare(data, arm, 0.95, 1, "T") for arm in ("A", "B")]
    for r, p in zip(results, evaluation.holm([r["p_value"] for r in results])):
        r["p_holm"] = p
    return evaluation.decide(PLAN, results, list(blockers))


def buyers(count, value, total=300):
    # `count` customers worth `value`, the rest worth nothing
    return [value] * count + [0.0] * (total - count)


def test_holm_matches_a_worked_example():
    assert evaluation.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert evaluation.holm([0.9, 0.8]) == [1.0, 1.0]


def test_identical_arms_show_no_winner():
    found = verdict(table(buyers(30, 400), buyers(30, 400), buyers(30, 400)))
    assert found["status"] == "INCONCLUSIVE" and found["supported_winner"] is None
    assert found["comparisons"][0]["interval_low_inr"] < 0 < found["comparisons"][0]["interval_high_inr"]


def test_a_large_clear_gain_scales():
    found = verdict(table(buyers(150, 500), buyers(32, 500), buyers(30, 500)))
    assert found["status"] == "SCALE" and found["supported_winner"] == "A"


def test_sc10_clicks_win_but_margin_loses():
    # A gets far more clicks than B but clearly loses money against control
    found = verdict(table(buyers(20, -300), buyers(60, 400), buyers(60, 400), clicks_a=200, clicks_b=20))
    a = found["comparisons"][0]
    assert a["clicked"] > found["comparisons"][1]["clicked"] and a["verdict"] == "PAUSE/HARM"
    assert found["status"] == "PAUSE/HARM" and found["supported_winner"] is None


def test_a_gain_that_may_be_chance_is_only_the_numerical_leader():
    found = verdict(table(buyers(36, 800), buyers(30, 800), buyers(30, 800)))
    assert found["status"] == "INCONCLUSIVE" and found["numerical_leader"] == "A" and found["supported_winner"] is None


@pytest.mark.parametrize("blocker, expected", [("NOT_MATURE", "CONTINUE TESTING"), ("SAMPLE_RATIO_MISMATCH", "BLOCKED"),
                                               ("IDENTICAL_VARIANTS", "BLOCKED"), ("INSUFFICIENT_EVIDENCE", "INCONCLUSIVE")])
def test_a_blocker_stops_even_a_clear_winner(blocker, expected):
    found = verdict(table(buyers(150, 500), buyers(32, 500), buyers(30, 500)), [blocker])
    assert found["status"] == expected and found["supported_winner"] is None
    assert all(r["verdict"] != "SCALE" for r in found["comparisons"])


def test_results_are_repeatable():
    data = table(buyers(36, 800), buyers(30, 800), buyers(30, 800))
    assert verdict(data) == verdict(data)


def test_evaluating_a_saved_experiment(conn):
    experiment_id, assigned = frozen_and_assigned()
    runner.simulate_experiment(conn, experiment_id, 1, "trc_test")
    [found] = evaluation.evaluate_all(conn)
    assert found["experiment_id"] == experiment_id and found["mature"] and found["mode"] == "SIMULATED"
    # Two comparisons against control, with everyone assigned in the denominator
    assert found["family_size"] == 2 and [r["arm"] for r in found["comparisons"]] == ["A", "B"]
    assert found["comparisons"][0]["customers"] == assigned["arm_counts"]["A"]
    assert all(r["p_holm"] >= r["p_value"] for r in found["comparisons"])


def test_an_early_look_cannot_scale(conn):
    experiment_id, _ = frozen_and_assigned()
    runner.simulate_experiment(conn, experiment_id, 1, "trc_test")
    plan = plans.get_plan(conn, experiment_id, 1)
    [found] = evaluation.evaluate_all(conn, at=plan["starts_at"].replace(day=8))
    assert found["status"] == "CONTINUE TESTING" and not found["mature"]
