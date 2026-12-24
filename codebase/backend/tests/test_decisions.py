"""Saved verdicts, the results API and the rollout rules."""
# The test framework
import pytest
# text() marks a string as SQL
from sqlalchemy import text
# The error raised when the database refuses something
from sqlalchemy.exc import DBAPIError

# The rolled-back connection and the experiment helpers
from tests.test_approval_flow import call, conn, remove_logged_refusals  # noqa: F401
from tests.test_experiments_api import frozen_and_assigned, remove_experiment_audit_rows  # noqa: F401
# The code being tested
from app.core.security import Role
from app.db.session import engine
from app.modules.simulation import runner


@pytest.fixture(autouse=True)
def remove_evaluation_audit_rows():
    """A refused evaluation is logged on its own connection under 'ALL', so delete the ones made by this test."""
    with engine.connect() as own:
        last = own.execute(text("SELECT COALESCE(max(id), 0) FROM audit.trace_log")).scalar_one()
    yield
    with engine.begin() as own:
        own.execute(text("DELETE FROM audit.trace_log WHERE id > :last AND entity_id = 'ALL'"), {"last": last})


def evaluated(conn, **body):
    experiment_id, assigned = frozen_and_assigned()
    # The health checks must be on record before an experiment can be evaluated
    assert call("post", f"/experiments/{experiment_id}/versions/1/diagnostics", Role.ANALYST).status_code == 200
    runner.simulate_experiment(conn, experiment_id, 1, "trc_test")
    response = call("post", "/experiments/evaluate", Role.ANALYST, json=body)
    assert response.status_code == 200, response.text
    return experiment_id, assigned, response.json()["decisions"]


def count(conn, table):
    return conn.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()


def test_a_verdict_is_saved_with_its_numbers(conn):
    experiment_id, assigned, [decision] = evaluated(conn)
    assert decision["experiment_id"] == experiment_id and decision["mature"] and decision["mode"] == "SIMULATED"
    assert decision["status"] in ("SCALE", "INCONCLUSIVE", "PAUSE/HARM") and decision["rationale"]
    # Both variants are compared with control, and every arm has its economics
    assert [c["arm"] for c in decision["comparisons"]] == ["A", "B"]
    assert decision["arms"]["CONTROL"]["customers"] == assigned["arm_counts"]["CONTROL"]
    assert {"contribution_per_customer_inr", "refund_inr", "contact_cost_inr"} <= set(decision["arms"]["A"])
    assert count(conn, "experiment.results") == 2


def test_evaluating_again_saves_nothing_new(conn):
    evaluated(conn)
    assert call("post", "/experiments/evaluate", Role.MANAGER, json={}).status_code == 200
    assert count(conn, "experiment.decisions") == 1


def test_an_early_look_is_saved_as_interim_and_logged(conn):
    experiment_id, _, [decision] = evaluated(conn, at="2026-01-08T10:00:00")
    assert decision["status"] == "CONTINUE TESTING" and not decision["mature"] and decision["supported_winner"] is None
    peek = conn.execute(text("SELECT status FROM experiment.diagnostics WHERE experiment_id = :e AND kind = 'PEEK'"), {"e": experiment_id}).scalar_one()
    assert peek == "INTERIM"


def test_viewers_can_read_but_not_evaluate(conn):
    evaluated(conn)
    assert call("get", "/experiments/decisions", Role.VIEWER).status_code == 200
    assert call("post", "/experiments/evaluate", Role.VIEWER, json={}).status_code == 403


def test_nothing_to_evaluate_is_refused(conn):
    refused = call("post", "/experiments/evaluate", Role.ANALYST, json={})
    assert refused.status_code == 409 and refused.json()["detail"]["reasons"] == ["NO_EXPERIMENTS"]


def test_saved_verdicts_cannot_be_edited(conn):
    evaluated(conn)
    with pytest.raises(DBAPIError):
        with conn.begin_nested():
            conn.execute(text("UPDATE experiment.decisions SET rationale = 'x'"))


def force_scale(conn):
    # Pretend the verdict was SCALE for A, inside the rolled-back transaction only, to exercise the rollout rules
    conn.execute(text("ALTER TABLE experiment.decisions DISABLE TRIGGER trg_immutable"))
    conn.execute(text("UPDATE experiment.decisions SET status = 'SCALE', supported_winner = 'A'"))


def test_no_rollout_without_a_supported_winner(conn):
    experiment_id, _, [decision] = evaluated(conn, at="2026-01-08T10:00:00")
    refused = call("get", f"/experiments/{experiment_id}/rollout", Role.MANAGER)
    assert refused.status_code == 409 and refused.json()["detail"]["reasons"] == ["NOT_SUPPORTED"]


def test_rollout_reaches_only_eligible_pool_customers(conn):
    experiment_id, assigned, _ = evaluated(conn)
    force_scale(conn)
    found = call("get", f"/experiments/{experiment_id}/rollout", Role.MANAGER).json()
    assert found["variant"] == "A" and found["pool"] == assigned["arm_counts"]["POOL"] and 0 < found["eligible"] <= found["pool"]
    arms = set(conn.execute(text("SELECT arm FROM experiment.assignments WHERE experiment_id = :e AND customer_id = ANY(:ids)"),
                            {"e": experiment_id, "ids": found["customers"]}).scalars())
    assert arms == {"POOL"}


def test_an_opt_out_is_rechecked_at_rollout(conn):
    experiment_id, _, _ = evaluated(conn)
    force_scale(conn)
    before = call("get", f"/experiments/{experiment_id}/rollout", Role.MANAGER).json()
    victim = before["customers"][0]
    conn.execute(text("INSERT INTO campaign.consent_updates (customer_id, channel, status, effective_at, trace_id) "
                      "VALUES (:c, 'EMAIL', 'OPTED_OUT', '2026-01-10 10:00', 't')"), {"c": victim})
    after = call("get", f"/experiments/{experiment_id}/rollout", Role.MANAGER).json()
    assert after["eligible"] == before["eligible"] - 1 and victim not in after["customers"]
