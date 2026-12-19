"""Saving a simulation run: safety checks first, events stored once, replay adds nothing. SC05, SC07, SC11, SC12."""
# A shared connection for the setup script's lookups
from contextlib import contextmanager

# The test framework
import pytest
# A fake browser that calls the app without starting a server
from fastapi.testclient import TestClient
# text() marks a string as SQL
from sqlalchemy import text
# The error raised when the database refuses something
from sqlalchemy.exc import DBAPIError

# The rolled-back connection and the audit clean-up
from tests.test_approval_flow import conn, remove_logged_refusals  # noqa: F401
from tests.test_experiments_api import frozen_and_assigned, remove_experiment_audit_rows  # noqa: F401
# The code being tested
from app.main import app
from app.modules.campaign_flow import FlowError
from app.modules.simulation import runner, setup_experiments


def one(conn, sql, **values):
    return conn.execute(text(sql), values).scalar_one()


def simulated(conn, **options):
    # A frozen, assigned experiment and its first simulation run
    experiment_id, assigned = frozen_and_assigned()
    return experiment_id, assigned, runner.simulate_experiment(conn, experiment_id, 1, "trc_test", **options)


def test_events_are_saved_with_the_run(conn):
    experiment_id, assigned, result = simulated(conn)
    assert result["new_events"] == result["events"] == one(conn, "SELECT count(*) FROM sim.events WHERE run_id = :r", r=result["run_id"]) > 600
    row = conn.execute(text("SELECT seed, policy_version, events_fingerprint FROM sim.runs WHERE run_id = :r"), {"r": result["run_id"]}).one()
    assert tuple(row) == (20260105, "sim-policy-1.0", result["fingerprint"])
    assert one(conn, "SELECT count(*) FROM sim.events WHERE mode <> 'SIMULATED'") == 0


def test_pool_is_untouched_and_control_is_never_messaged(conn):
    experiment_id, assigned, result = simulated(conn)
    by_arm = dict(conn.execute(text(
        "SELECT a.arm, count(DISTINCT e.event_type) FROM sim.events e JOIN experiment.assignments a USING (assignment_id) GROUP BY a.arm")).all())
    assert "POOL" not in by_arm and set(by_arm) == {"A", "B", "CONTROL"}
    control_kinds = set(conn.execute(text(
        "SELECT DISTINCT e.event_type FROM sim.events e JOIN experiment.assignments a USING (assignment_id) WHERE a.arm = 'CONTROL'")).scalars())
    # Control buys on its own and nothing else happens to it
    assert "PURCHASED" in control_kinds and control_kinds <= {"PURCHASED", "REFUNDED"}


def test_replay_adds_no_events(conn):
    experiment_id, assigned, first = simulated(conn)
    again = runner.simulate_experiment(conn, experiment_id, 1, "trc_again")
    assert again["replay"] is True and again["new_events"] == 0 and again["fingerprint"] == first["fingerprint"]
    assert one(conn, "SELECT count(*) FROM sim.events WHERE run_id = :r", r=first["run_id"]) == first["events"]
    assert one(conn, "SELECT count(*) FROM sim.runs") == 1


def test_another_seed_or_policy_is_a_separate_run(conn):
    experiment_id, assigned, first = simulated(conn)
    other_seed = runner.simulate_experiment(conn, experiment_id, 1, "trc_b", seed=7)
    other_policy = runner.simulate_experiment(conn, experiment_id, 1, "trc_c", variant="uplift_double")
    assert len({first["run_id"], other_seed["run_id"], other_policy["run_id"]}) == 3
    assert other_seed["fingerprint"] != first["fingerprint"]


def test_opt_out_before_the_send_holds_the_message_back(conn):
    experiment_id, assigned = frozen_and_assigned()
    victim = one(conn, "SELECT customer_id FROM experiment.assignments WHERE experiment_id = :e AND arm = 'A' ORDER BY customer_id LIMIT 1", e=experiment_id)
    conn.execute(text("INSERT INTO campaign.consent_updates (customer_id, channel, status, effective_at, trace_id) "
                      "VALUES (:c, 'EMAIL', 'OPTED_OUT', '2026-01-04 18:00', 't')"), {"c": victim})
    result = runner.simulate_experiment(conn, experiment_id, 1, "trc_test")
    assert result["suppressed"] == 1
    sent = one(conn, "SELECT count(*) FROM sim.events e JOIN experiment.assignments a USING (assignment_id) "
                     "WHERE a.customer_id = :c AND e.event_type = 'SENT'", c=victim)
    # No message, but still assigned to A
    assert sent == 0 and one(conn, "SELECT arm FROM experiment.assignments WHERE experiment_id = :e AND customer_id = :c",
                             e=experiment_id, c=victim) == "A"


def test_events_cannot_be_edited(conn):
    simulated(conn)
    with pytest.raises(DBAPIError):
        with conn.begin_nested():
            conn.execute(text("UPDATE sim.events SET amount_inr = 0"))


def test_simulating_before_assignment_is_refused(conn):
    with pytest.raises(FlowError) as error:
        runner.simulate_experiment(conn, "EXP-NOPE", 1, "trc_test")
    assert error.value.reasons == ["PLAN_NOT_FROZEN"]


def test_setup_creates_one_experiment_per_testable_group(conn):
    @contextmanager
    def reader():
        yield conn

    client = TestClient(app)
    made = [setup_experiments.ensure_experiment(client, group, reader) for group in setup_experiments.TESTABLE_GROUPS]
    assert len(set(made)) == 4
    # Running it again changes nothing
    assert [setup_experiments.ensure_experiment(client, group, reader) for group in setup_experiments.TESTABLE_GROUPS] == made
    assert one(conn, "SELECT count(DISTINCT experiment_id) FROM experiment.assignments") == 4
    # Remember these for the audit clean-up
    from tests.test_approval_flow import CREATED
    CREATED.extend(e.removeprefix("EXP-") for e in made)
    for experiment_id in made:
        assert runner.simulate_experiment(conn, experiment_id, 1, "trc_test")["events"] > 100
