"""Random assignment: exact sizes, repeatable, order-independent, one arm each, saved once. SC02."""
# Shuffles input order in the repeatability test
import random

# The test framework
import pytest
# text() marks a string as SQL
from sqlalchemy import text

# Reuse the approved-campaign helper, the rolled-back connection and the plan helpers
from tests.test_experiment_plans import USER, campaign_row, draft  # noqa: F401
from tests.test_approval_flow import conn, remove_logged_refusals  # noqa: F401
# The code being tested
from app.modules.campaign_flow import FlowError
from app.modules.experiment import assign, plans

# The default 20/20/20/40 split
SPLIT = plans.DEFAULT_SPLIT
# A made-up customer list
IDS = [f"CU{n:06d}" for n in range(1, 1114)]


def frozen_plan(conn, **settings):
    # An approved campaign with a frozen plan; returns the experiment id and version
    campaign, experiment_id, version = draft(conn, **settings)
    plans.freeze_plan(conn, experiment_id, version, USER)
    return campaign, experiment_id, version


def test_sizes_are_whole_numbers_that_add_up():
    sizes = assign.arm_sizes(1113, SPLIT)
    assert sum(sizes.values()) == 1113
    # Leftover customers go to the largest fractions: A and B (0.6 each), in that order
    assert sizes == {"A": 223, "B": 223, "CONTROL": 222, "POOL": 445}
    # Every arm is within one customer of its exact share
    for arm, size in sizes.items():
        assert abs(size - SPLIT[arm] * 1113) < 1


def test_sizes_handle_tiny_groups():
    assert sum(assign.arm_sizes(7, SPLIT).values()) == 7
    assert sum(assign.arm_sizes(0, SPLIT).values()) == 0


def test_every_customer_gets_exactly_one_arm():
    arms = assign.assign_arms(IDS, SPLIT, 20260105, "EXP-X")
    assert set(arms) == set(IDS) and set(arms.values()) <= set(plans.ARMS)


def test_same_inputs_and_seed_give_the_same_arms_whatever_the_order():
    first = assign.assign_arms(IDS, SPLIT, 20260105, "EXP-X")
    shuffled = IDS[:]
    random.Random(1).shuffle(shuffled)
    assert assign.assign_arms(shuffled, SPLIT, 20260105, "EXP-X") == first


def test_a_different_seed_or_experiment_gives_a_different_draw():
    base = assign.assign_arms(IDS, SPLIT, 20260105, "EXP-X")
    assert assign.assign_arms(IDS, SPLIT, 1, "EXP-X") != base
    assert assign.assign_arms(IDS, SPLIT, 20260105, "EXP-Y") != base


def test_arm_is_not_driven_by_customer_number():
    arms = assign.assign_arms(IDS, SPLIT, 20260105, "EXP-X")
    # If the draw followed the ID order, nearly all of arm A would sit in one half of the list
    in_first_half = sum(1 for c, arm in arms.items() if arm == "A" and c < IDS[556]) / 223
    assert 0.4 < in_first_half < 0.6


def test_assignment_is_saved_with_the_planned_counts(conn):
    campaign, experiment_id, version = frozen_plan(conn)
    result = assign.run_assignment(conn, experiment_id, version, "trc_test")
    plan = plans.get_plan(conn, experiment_id, version)
    # One row per eligible customer, sizes as planned, the plan's seed and hash recorded
    assert result["total"] == plan["population"]["eligible"]
    assert result["arm_counts"] == assign.arm_sizes(result["total"], SPLIT)
    assert result["seed"] == 20260105 and result["plan_hash"] == plan["plan_hash"]
    # Control exists and is no-message by design: it is its own arm, never A or B
    assert result["arm_counts"]["CONTROL"] > 0 and result["arm_counts"]["POOL"] > result["arm_counts"]["A"]
    # The cluster is the campaign's group
    assert conn.execute(text("SELECT DISTINCT cluster_id FROM experiment.assignments")).scalar_one() == "1"


def test_assignment_needs_a_frozen_plan(conn):
    campaign, experiment_id, version = draft(conn)
    with pytest.raises(FlowError) as error:
        assign.run_assignment(conn, experiment_id, version, "trc_test")
    assert error.value.reasons == ["PLAN_NOT_FROZEN"]


def test_a_plan_version_is_assigned_only_once(conn):
    campaign, experiment_id, version = frozen_plan(conn)
    assign.run_assignment(conn, experiment_id, version, "trc_test")
    with pytest.raises(FlowError) as error:
        assign.run_assignment(conn, experiment_id, version, "trc_test")
    assert error.value.reasons == ["ALREADY_ASSIGNED"]


def test_a_changed_audience_is_refused(conn):
    campaign, experiment_id, version = frozen_plan(conn)
    # Remove one customer from the audience (switching off its protection inside this rolled-back transaction)
    conn.execute(text("ALTER TABLE campaign.audience DISABLE TRIGGER USER"))
    conn.execute(text("DELETE FROM campaign.audience WHERE ctid = (SELECT ctid FROM campaign.audience "
                      "WHERE campaign_id = :c AND eligible LIMIT 1)"), {"c": campaign.campaign_id})
    with pytest.raises(FlowError) as error:
        assign.run_assignment(conn, experiment_id, version, "trc_test")
    assert error.value.reasons == ["POPULATION_CHANGED"]


def test_a_redraw_from_the_plan_matches_what_was_saved(conn):
    campaign, experiment_id, version = frozen_plan(conn)
    saved = assign.run_assignment(conn, experiment_id, version, "trc_test")
    proof = assign.verify_reproducible(conn, experiment_id, version)
    assert proof["identical"] and proof["differences"] == 0
    assert proof["saved_fingerprint"] == proof["redraw_fingerprint"] == saved["assignment_fingerprint"]


def test_a_tampered_assignment_is_detected(conn):
    campaign, experiment_id, version = frozen_plan(conn)
    assign.run_assignment(conn, experiment_id, version, "trc_test")
    # Change one saved arm (switching off the immutability rule inside this rolled-back transaction)
    conn.execute(text("ALTER TABLE experiment.assignments DISABLE TRIGGER trg_immutable"))
    conn.execute(text("UPDATE experiment.assignments SET arm = CASE WHEN arm = 'A' THEN 'B' ELSE 'A' END "
                      "WHERE ctid = (SELECT ctid FROM experiment.assignments LIMIT 1)"))
    proof = assign.verify_reproducible(conn, experiment_id, version)
    assert not proof["identical"] and proof["differences"] == 1
