"""The database itself must enforce mode separation, one arm per customer and immutability."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.db.session import engine


@pytest.fixture
def conn():
    """Everything a test inserts is rolled back."""
    with engine.connect() as connection:
        transaction = connection.begin()
        yield connection
        transaction.rollback()


def run(conn, sql):
    conn.execute(text(sql))


def assert_rejected(conn, sql):
    with pytest.raises(DBAPIError):
        with conn.begin_nested():
            run(conn, sql)


def add_control_customer(conn):
    run(conn, "INSERT INTO experiment.assignments VALUES "
              "('T-AS1','T-EXP',1,'CU000001','C1','CONTROL',73,'2026-01-05 10:00','t1')")


def add_snapshot(conn):
    run(conn, "INSERT INTO campaign.message_snapshots "
              "(snapshot_id,variant_id,version,offer_id,channel,language,body,content_hash) "
              "VALUES ('T-SN1','T-V1',1,'OF01-I','EMAIL','English','Hello','x')")


def test_customer_cannot_be_in_two_arms(conn):
    add_control_customer(conn)
    assert_rejected(conn, "INSERT INTO experiment.assignments VALUES "
                          "('T-AS2','T-EXP',1,'CU000001','C1','A',73,'2026-01-05 10:00','t2')")


def test_control_customer_can_purchase_without_a_message(conn):
    add_control_customer(conn)
    run(conn, "INSERT INTO sim.events (event_id,assignment_id,event_type,event_time,amount_inr,policy_version,trace_id) "
              "VALUES ('T-E1','T-AS1','PURCHASED','2026-01-06 12:00',500,'v0','t1')")


def test_live_record_cannot_enter_simulated_events(conn):
    add_control_customer(conn)
    assert_rejected(conn, "INSERT INTO sim.events (event_id,assignment_id,mode,event_type,event_time,policy_version,trace_id) "
                          "VALUES ('T-E2','T-AS1','LIVE_TEST','CLICKED','2026-01-06','v0','t1')")


def test_same_send_cannot_be_created_twice(conn):
    add_snapshot(conn)
    insert = ("INSERT INTO delivery.sends (send_id,idempotency_key,campaign_id,recipient_id,snapshot_id,trace_id) "
              "VALUES ('{}','KEY-1','T-C1','T-R1','T-SN1','t1')")
    run(conn, insert.format("T-S1"))
    assert_rejected(conn, insert.format("T-S2"))


def test_message_snapshot_cannot_be_changed(conn):
    add_snapshot(conn)
    assert_rejected(conn, "UPDATE campaign.message_snapshots SET body = 'changed' WHERE snapshot_id = 'T-SN1'")
