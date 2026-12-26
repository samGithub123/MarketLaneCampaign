"""The assistant's queries: right grain, separate modes, unknowns, roles, and no writing."""
# The test framework
import pytest
# text() marks a string as SQL
from sqlalchemy import text
# The error raised when the database refuses something
from sqlalchemy.exc import DBAPIError

# The rolled-back connection, experiment helpers and dispatch helpers
from tests.test_approval_flow import approved_campaign, conn, remove_logged_refusals  # noqa: F401
from tests.test_dispatch import NOON, allow_peer, queued, tx_for  # noqa: F401
from tests.test_experiments_api import frozen_and_assigned, remove_experiment_audit_rows  # noqa: F401
from tests.test_decisions import evaluated, remove_evaluation_audit_rows  # noqa: F401
# The code being tested
from app.core.security import Role
from app.modules.assistant import tools
from app.modules.delivery import dispatch
from app.modules.delivery.providers import FixtureProvider


def ask(conn, name, role=Role.ANALYST, **params):
    return tools.run(conn, name, params, role)


def test_with_no_data_the_answer_is_unknown_not_zero(conn):
    for name, params in [("sends_on_date", {"on": "2026-01-05"}), ("response_funnel", {"group": "1"}),
                         ("which_to_scale", {}), ("live_activity", {}), ("campaign_status", {})]:
        assert ask(conn, name, **params)["status"] == "UNKNOWN", name


def test_funnel_counts_each_customer_once_and_matches_the_assignment(conn):
    _, assigned, _ = evaluated(conn)
    answer = ask(conn, "response_funnel", group="Engaged regulars")
    assert answer["mode"] == "SIMULATED"
    arms = {r["arm"]: r for r in answer["rows"]}
    assert set(arms) == {"A", "B", "CONTROL"}
    assert all(arms[a]["assigned"] == assigned["arm_counts"][a] for a in arms)
    assert arms["CONTROL"]["sent"] == 0 and 0 < arms["A"]["sent"] <= arms["A"]["assigned"]
    assert arms["A"]["clicked"] <= arms["A"]["sent"] and arms["A"]["refunded"] <= arms["A"]["purchased"]


def test_who_lists_ids_for_analysts_and_counts_only_for_viewers(conn):
    evaluated(conn)
    listed = ask(conn, "response_funnel", group=1, who="never_responded")
    assert listed["facts"]["matching"] == listed["total_rows"] > 0 and len(listed["rows"]) <= tools.LIMIT
    assert listed["rows"][0]["customer_id"].startswith("CU")
    hidden = ask(conn, "response_funnel", Role.VIEWER, group=1, who="never_responded")
    assert hidden["facts"]["matching"] == listed["facts"]["matching"] and "CU0" not in str(hidden)


def test_who_keeps_control_apart_from_the_messaged_customers(conn):
    evaluated(conn)
    answer = ask(conn, "response_funnel", group=1, who="purchased")
    by_arm = answer["facts"]["matching_by_arm"]
    assert sum(by_arm.values()) == answer["facts"]["matching"]
    assert f"of the customers sent a message, {by_arm['A'] + by_arm['B']} purchased" in answer["summary"]
    assert f"CONTROL, who got no message, counted separately: {by_arm['CONTROL']}." in answer["summary"]


def test_an_unknown_customer_is_not_described_as_excluded(conn):
    answer = ask(conn, "why_excluded", customer_id="CU999999")
    assert answer["status"] == "UNKNOWN" and "no exclusion to explain" in answer["summary"]


def test_scale_answers_separate_leader_from_winner(conn):
    _, _, [decision] = evaluated(conn)
    [row] = ask(conn, "which_to_scale", group=1)["rows"]
    assert row["verdict"] == decision["status"] and row["numerical_leader"] == decision["numerical_leader"]
    if decision["status"] != "SCALE":
        assert row["supported_winner"] is None and "no supported winner" in ask(conn, "which_to_scale")["summary"]


def test_sends_on_a_date_keep_simulated_and_live_apart(conn):
    evaluated(conn)
    _, _, send = queued(conn)
    dispatch.process_due(tx_for(conn), FixtureProvider(), NOON)
    simulated = ask(conn, "sends_on_date", on="2026-01-05")
    assert simulated["facts"]["simulated_sent"] > 0 and simulated["facts"]["live_sends"] == 0
    conn.execute(text("UPDATE delivery.sends SET accepted_at = :at"), {"at": NOON})
    live = ask(conn, "sends_on_date", on="2026-12-19")
    assert live["facts"] == {"simulated_sent": 0, "live_accepted": 1, "live_sends": 1}


def test_one_campaigns_sends_are_found_by_name_without_a_date(conn):
    evaluated(conn)
    # The same counts as asking by date, for the one campaign asked about
    first = ask(conn, "sends_on_date", on="2026-01-05")["rows"][0]
    found = ask(conn, "campaign_sends", campaign_name=first["campaign_id"].lower())
    assert found["status"] == "OK" and found["facts"]["live_sends"] == 0
    assert found["facts"]["simulated_sent"] == sum(r["messages"] for r in found["rows"]) >= first["sent"]
    assert "2026-01-05" in [r["date"] for r in found["rows"]]
    # A live email shows up under its own campaign, on its real date
    _, campaign_id, _ = queued(conn)
    dispatch.process_due(tx_for(conn), FixtureProvider(), NOON)
    conn.execute(text("UPDATE delivery.sends SET accepted_at = :at"), {"at": NOON})
    live = ask(conn, "campaign_sends", campaign_name=campaign_id)
    assert live["facts"]["live_accepted"] == 1
    assert [r["date"] for r in live["rows"] if r["mode"] == "LIVE_TEST"] == ["2026-12-19"]
    assert ask(conn, "campaign_sends", campaign_name="no such campaign")["status"] == "UNKNOWN"


def test_why_excluded_gives_reason_codes_and_is_not_for_viewers(conn):
    opted_out = conn.execute(text("SELECT customer_id FROM source.channel_consents WHERE channel = 'EMAIL' AND status = 'OPTED_OUT' "
                                  "ORDER BY customer_id LIMIT 1")).scalar_one()
    answer = ask(conn, "why_excluded", customer_id=opted_out.lower())
    assert "CONSENT_OPTED_OUT" in answer["summary"]
    unsure = conn.execute(text("SELECT customer_id FROM source.channel_consents WHERE channel = 'EMAIL' AND status = 'UNKNOWN' "
                               "ORDER BY customer_id LIMIT 1")).scalar_one()
    assert "unknown" in ask(conn, "why_excluded", customer_id=unsure)["caveats"][0].lower()
    assert ask(conn, "why_excluded", Role.VIEWER, customer_id=opted_out)["status"] == "FORBIDDEN"
    assert ask(conn, "why_excluded", customer_id="CU999999")["status"] == "UNKNOWN"


def test_pending_sends_and_live_activity(conn):
    queued(conn)
    assert ask(conn, "pending_or_failed_sends")["facts"]["QUEUED"] == 1
    dispatch.process_due(tx_for(conn), FixtureProvider(), NOON)
    assert ask(conn, "pending_or_failed_sends")["total_rows"] == 0
    activity = ask(conn, "live_activity")
    assert activity["facts"]["accepted"] == 1 and "not reported" in activity["caveats"][0]
    assert "@" not in str(activity)


def test_only_listed_tools_with_listed_parameters_run(conn):
    assert ask(conn, "approve_campaign", campaign_id="x")["status"] == "UNKNOWN"
    assert ask(conn, "campaign_status", sql="DROP TABLE x", group="1")["status"] == "UNKNOWN"
    assert ask(conn, "sends_on_date")["status"] == "AMBIGUOUS"
    assert ask(conn, "response_funnel", group="martians")["status"] == "AMBIGUOUS"


def test_the_read_only_connection_refuses_writes():
    with tools.read_only() as own:
        with pytest.raises(DBAPIError, match="read-only"):
            own.execute(text("UPDATE campaign.campaigns SET name = name"))
