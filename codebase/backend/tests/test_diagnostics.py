"""Health checks: split ratio (SC22), small groups (SC08), early looks (SC22) and identical messages (SC09)."""
# Dates for the peeking tests
from datetime import timedelta

# The test framework
import pytest
# text() marks a string as SQL
from sqlalchemy import text
# The error raised when the database refuses something
from sqlalchemy.exc import DBAPIError

# The connection and the plan helpers from earlier tests
from tests.test_approval_flow import conn, remove_logged_refusals  # noqa: F401
from tests.test_assignment import frozen_plan  # noqa: F401
from tests.test_experiment_plans import USER  # noqa: F401
# The code being tested
from app.modules.campaign_flow import FlowError
from app.modules.experiment import assign, diagnostics, plans

# The planned 20/20/20/40 split and the project's cutoff
SPLIT = plans.DEFAULT_SPLIT


def assigned(conn, **settings):
    # A frozen, assigned experiment; returns its id and version
    campaign, experiment_id, version = frozen_plan(conn, **settings)
    assign.run_assignment(conn, experiment_id, version, "trc_test")
    return experiment_id, version


def test_srm_passes_for_the_planned_split():
    found = diagnostics.srm_check({"A": 200, "B": 200, "CONTROL": 200, "POOL": 400}, SPLIT, 0.001)
    assert found["status"] == "OK" and found["p_value"] == 1.0


def test_srm_flags_a_lopsided_split():
    # 300 in A against 200 planned is far outside chance
    found = diagnostics.srm_check({"A": 300, "B": 200, "CONTROL": 200, "POOL": 300}, SPLIT, 0.001)
    assert found["status"] == "FLAGGED" and found["p_value"] < 0.001


def test_srm_tolerates_small_random_differences():
    found = diagnostics.srm_check({"A": 205, "B": 195, "CONTROL": 198, "POOL": 402}, SPLIT, 0.001)
    assert found["status"] == "OK"


def test_srm_with_no_customers_is_flagged():
    assert diagnostics.srm_check({}, SPLIT, 0.001)["status"] == "FLAGGED"


def test_small_group_is_insufficient_evidence_not_a_winner():
    # The 'Browsers yet to buy' group: about 21 per arm against a minimum of 100
    found = diagnostics.power_check({"A": 21, "B": 21, "CONTROL": 21, "POOL": 44}, 100)
    assert found["status"] == "FLAGGED" and found["result"] == "INSUFFICIENT_EVIDENCE"


def test_big_enough_group_is_testable():
    found = diagnostics.power_check({"A": 223, "B": 223, "CONTROL": 222, "POOL": 445}, 100)
    assert found["status"] == "OK" and found["result"] == "TESTABLE" and found["detectable_points"] > 0


def test_diagnostics_need_assignments(conn):
    campaign, experiment_id, version = frozen_plan(conn)
    with pytest.raises(FlowError) as error:
        diagnostics.run_diagnostics(conn, experiment_id, version, "trc_test")
    assert error.value.reasons == ["NOT_ASSIGNED"]


def test_diagnostics_are_recorded_and_pass_for_a_fresh_draw(conn):
    experiment_id, version = assigned(conn)
    found = diagnostics.run_diagnostics(conn, experiment_id, version, "trc_test", USER)
    # Exact-size assignment has a perfect split, 222+ per arm clears the minimum, and A and B differ
    assert {k: v["status"] for k, v in found.items()} == {"SRM": "OK", "POWER": "OK", "IDENTICAL_VARIANTS": "OK"}
    rows = conn.execute(text("SELECT kind FROM experiment.diagnostics ORDER BY kind")).scalars().all()
    assert rows == ["IDENTICAL_VARIANTS", "POWER", "SRM"]


def test_a_raised_minimum_flags_the_real_group(conn):
    # Same group, but the plan asks for 300 per arm: 222 is not enough
    experiment_id, version = assigned(conn, min_n_per_arm=300)
    found = diagnostics.run_diagnostics(conn, experiment_id, version, "trc_test")
    assert found["POWER"]["result"] == "INSUFFICIENT_EVIDENCE"


def test_observed_counts_can_be_checked_instead(conn):
    # Later phases pass the counts that reached analysis; a lopsided set is flagged
    experiment_id, version = assigned(conn)
    found = diagnostics.run_diagnostics(conn, experiment_id, version, "trc_test",
                                        observed={"A": 300, "B": 150, "CONTROL": 222, "POOL": 441})
    assert found["SRM"]["status"] == "FLAGGED"


def test_early_look_is_interim_and_cannot_call_a_winner(conn):
    experiment_id, version = assigned(conn)
    plan = plans.get_plan(conn, experiment_id, version)
    early = diagnostics.peek(conn, experiment_id, version, plan["starts_at"] + timedelta(days=3), USER, "trc_test")
    assert early["winner_allowed"] is False and "Interim" in early["note"]
    assert diagnostics.peek_count(conn, experiment_id, version) == 1
    # The fixed look at maturity is final
    final = diagnostics.peek(conn, experiment_id, version, plan["analysis_at"], USER, "trc_test")
    assert final["winner_allowed"] is True
    # The early look stays on the record
    assert diagnostics.peek_count(conn, experiment_id, version) == 1


def test_gate_blocks_until_maturity_and_clears_for_a_healthy_experiment(conn):
    experiment_id, version = assigned(conn)
    plan = plans.get_plan(conn, experiment_id, version)
    early = diagnostics.decision_gate(conn, experiment_id, version, plan["starts_at"] + timedelta(days=5))
    assert early == {"winner_allowed": False, "blockers": ["NOT_MATURE"]}
    assert diagnostics.decision_gate(conn, experiment_id, version, plan["analysis_at"]) == {"winner_allowed": True, "blockers": []}


def test_gate_lists_every_blocker(conn):
    experiment_id, version = assigned(conn, min_n_per_arm=300)
    plan = plans.get_plan(conn, experiment_id, version)
    gate = diagnostics.decision_gate(conn, experiment_id, version, plan["analysis_at"],
                                     observed={"A": 250, "B": 100, "CONTROL": 222, "POOL": 500})
    assert gate["winner_allowed"] is False
    assert set(gate["blockers"]) == {"SAMPLE_RATIO_MISMATCH", "INSUFFICIENT_EVIDENCE"}


def test_identical_messages_are_flagged_and_block_a_winner(conn):
    experiment_id, version = assigned(conn)
    plan = plans.get_plan(conn, experiment_id, version)
    # Make message B's wording equal to A's inside this rolled-back transaction (snapshots are normally permanent)
    conn.execute(text("ALTER TABLE campaign.message_snapshots DISABLE TRIGGER USER"))
    shots = {v["label"]: v["snapshot_id"] for v in plan["bundle"]["variants"]}
    conn.execute(text("UPDATE campaign.message_snapshots b SET offer_id = a.offer_id, language = a.language, subject = a.subject, "
                      "body = a.body FROM campaign.message_snapshots a WHERE a.snapshot_id = :a AND b.snapshot_id = :b"),
                 {"a": shots["A"], "b": shots["B"]})
    assert diagnostics.identical_check(conn, plan)["identical"] is True
    gate = diagnostics.decision_gate(conn, experiment_id, version, plan["analysis_at"])
    assert gate["blockers"] == ["IDENTICAL_VARIANTS"]


def test_the_log_cannot_be_edited(conn):
    experiment_id, version = assigned(conn)
    diagnostics.run_diagnostics(conn, experiment_id, version, "trc_test")
    with pytest.raises(DBAPIError):
        with conn.begin_nested():
            conn.execute(text("UPDATE experiment.diagnostics SET status = 'OK'"))
