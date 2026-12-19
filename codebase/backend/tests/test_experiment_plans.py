"""The pre-registered plan: defaults, versions, freezing, and the rules the database enforces."""
# The test framework
import pytest
# text() marks a string as SQL
from sqlalchemy import text
# The error raised when the database refuses something
from sqlalchemy.exc import DBAPIError

# Reuse the approved-campaign helper and the rolled-back connection from the approval tests
from tests.test_approval_flow import approved_campaign, conn, remove_logged_refusals  # noqa: F401
# The code being tested
from app.modules.campaign_flow import FlowError
from app.modules.experiment import plans

# The person writing the plan
USER = {"user_id": "manager"}


def campaign_row(conn, campaign_id):
    # The campaign as a row with named columns
    return conn.execute(text("SELECT * FROM campaign.campaigns WHERE campaign_id = :c"), {"c": campaign_id}).one()


def draft(conn, **settings):
    # An approved campaign with a new draft plan; returns the campaign row and the plan's id and version
    campaign = campaign_row(conn, approved_campaign())
    made = plans.create_plan(conn, campaign, USER, "trc_test", settings)
    return campaign, made["experiment_id"], made["version"]


def refused(conn, sql, **values):
    # True if the database rejects the statement (inside a savepoint so the test can continue)
    try:
        with conn.begin_nested():
            conn.execute(text(sql), values)
    except DBAPIError:
        return True
    return False


def test_default_plan_has_every_registered_field(conn):
    campaign, experiment_id, version = draft(conn)
    plan = plans.get_plan(conn, experiment_id, version)
    # The thresholds, windows and method are all written down
    assert plan["status"] == "DRAFT" and version == 1
    assert plan["primary_metric"] == "retained_contribution_per_customer"
    assert plan["companion_metric"] == "retained_purchase_per_customer"
    assert float(plan["practical_effect_inr"]) == 25 and float(plan["confidence_level"]) == 0.95
    assert plan["min_n_per_arm"] == 100 and plan["multiple_testing"] == "HOLM"
    assert plan["purchase_window_days"] == 7 and plan["maturity_days"] == 14
    assert plan["seed"] == 20260105 and plan["split"] == {"A": 0.2, "B": 0.2, "CONTROL": 0.2, "POOL": 0.4}
    # The analysis date is the start plus the maturity window
    assert (plan["analysis_at"] - plan["starts_at"]).days == 14


def test_plan_carries_population_and_approved_messages(conn):
    campaign, experiment_id, version = draft(conn)
    plan = plans.get_plan(conn, experiment_id, version)
    # The population snapshot matches the frozen audience
    eligible = plans.eligible_customers(conn, campaign.campaign_id)
    assert plan["population"]["eligible"] == len(eligible) > 1000
    assert plan["population"]["fingerprint"] == plans.fingerprint(eligible)
    # The approved variants A and B are inside the bundle
    assert [v["label"] for v in plan["bundle"]["variants"]] == ["A", "B"]
    assert plan["cluster_model_version"]


def test_plan_needs_an_approved_campaign(conn):
    # A draft campaign has no frozen audience or messages, so it cannot be planned
    campaign = campaign_row(conn, approved_campaign())
    conn.execute(text("ALTER TABLE campaign.campaigns DISABLE TRIGGER USER"))
    conn.execute(text("UPDATE campaign.campaigns SET status = 'DRAFT' WHERE campaign_id = :c"), {"c": campaign.campaign_id})
    with pytest.raises(FlowError) as error:
        plans.create_plan(conn, campaign_row(conn, campaign.campaign_id), USER, "trc_test")
    assert error.value.reasons == ["CAMPAIGN_NOT_APPROVED"]


def test_unknown_setting_and_bad_split_are_refused(conn):
    campaign = campaign_row(conn, approved_campaign())
    with pytest.raises(FlowError) as error:
        plans.create_plan(conn, campaign, USER, "trc_test", {"colour": "red"})
    assert error.value.reasons == ["UNKNOWN_SETTING"]
    # Shares must add up to 1
    with pytest.raises(FlowError) as error:
        plans.create_plan(conn, campaign, USER, "trc_test", {"split": {"A": 0.3, "B": 0.3, "CONTROL": 0.2, "POOL": 0.4}})
    assert error.value.reasons == ["BAD_SPLIT"]
    # The control share must match the campaign's own 20%
    with pytest.raises(FlowError) as error:
        plans.create_plan(conn, campaign, USER, "trc_test", {"split": {"A": 0.25, "B": 0.25, "CONTROL": 0.1, "POOL": 0.4}})
    assert error.value.reasons == ["CONTROL_MISMATCH"]


def test_draft_can_change_then_freeze_locks_it(conn):
    campaign, experiment_id, version = draft(conn)
    plans.update_draft(conn, experiment_id, version, {"practical_effect_inr": 40, "maturity_days": 21})
    plan = plans.get_plan(conn, experiment_id, version)
    # The edit worked and the analysis date moved with the maturity window
    assert float(plan["practical_effect_inr"]) == 40 and (plan["analysis_at"] - plan["starts_at"]).days == 21
    frozen = plans.freeze_plan(conn, experiment_id, version, USER)
    assert frozen["status"] == "FROZEN" and len(frozen["plan_hash"]) == 64
    # The API-level check and the database both refuse an edit now
    with pytest.raises(FlowError) as error:
        plans.update_draft(conn, experiment_id, version, {"practical_effect_inr": 1})
    assert error.value.reasons == ["PLAN_FROZEN"]
    assert refused(conn, "UPDATE experiment.plans SET practical_effect_inr = 1 WHERE experiment_id = :e", e=experiment_id)
    assert refused(conn, "DELETE FROM experiment.plans WHERE experiment_id = :e", e=experiment_id)


def test_a_change_after_freezing_is_a_new_version(conn):
    campaign, experiment_id, version = draft(conn)
    plans.freeze_plan(conn, experiment_id, version, USER)
    second = plans.create_plan(conn, campaign_row(conn, campaign.campaign_id), USER, "trc_test", {"practical_effect_inr": 50})
    assert second["version"] == 2
    # Version 1 is untouched
    assert float(plans.get_plan(conn, experiment_id, 1)["practical_effect_inr"]) == 25


def test_only_one_open_draft_at_a_time(conn):
    campaign, experiment_id, version = draft(conn)
    with pytest.raises(FlowError) as error:
        plans.create_plan(conn, campaign_row(conn, campaign.campaign_id), USER, "trc_test")
    assert error.value.reasons == ["DRAFT_EXISTS"]


def test_freezing_twice_is_refused(conn):
    campaign, experiment_id, version = draft(conn)
    plans.freeze_plan(conn, experiment_id, version, USER)
    with pytest.raises(FlowError) as error:
        plans.freeze_plan(conn, experiment_id, version, USER)
    assert error.value.reasons == ["PLAN_FROZEN"]


def test_plan_hash_is_stable_for_the_same_fields(conn):
    # The same inputs always give the same fingerprint, and any change gives a different one
    row = {"a": 1, "b": [1, 2]}
    assert plans.plan_hash(row) == plans.plan_hash({"b": [1, 2], "a": 1})
    assert plans.plan_hash(row) != plans.plan_hash({"a": 2, "b": [1, 2]})


def test_database_refuses_assignment_before_the_plan_is_frozen(conn):
    campaign, experiment_id, version = draft(conn)
    insert = ("INSERT INTO experiment.assignments (assignment_id, experiment_id, experiment_version, customer_id, cluster_id, "
              "arm, seed, assigned_at, trace_id) VALUES ('AS1', :e, :v, 'CU000001', '1', 'A', 1, now(), 't')")
    # Draft plan: refused
    assert refused(conn, insert, e=experiment_id, v=version)
    # Frozen plan: allowed
    plans.freeze_plan(conn, experiment_id, version, USER)
    conn.execute(text(insert), {"e": experiment_id, "v": version})
    # And once saved, an assignment can never be edited or removed
    assert refused(conn, "UPDATE experiment.assignments SET arm = 'B' WHERE assignment_id = 'AS1'")
    assert refused(conn, "DELETE FROM experiment.assignments WHERE assignment_id = 'AS1'")
