"""The database itself must enforce mode separation, one arm per customer and immutability."""
# The test framework
import pytest
# text() marks a string as SQL
from sqlalchemy import text
# The error raised when the database refuses something
from sqlalchemy.exc import DBAPIError

# The database connection
# Gives each test empty campaign tables
from tests.conftest import clean_slate
from app.db.session import engine


# A fixture: a connection for each test
@pytest.fixture
def conn():
    """Everything a test inserts is rolled back."""
    # Open the connection
    with engine.connect() as connection:
        # Start a transaction
        transaction = connection.begin()
        # Ignore anything saved by real use; undone with the rollback
        clean_slate(connection)
        # Hand it to the test
        yield connection
        # Undo everything the test inserted
        transaction.rollback()


# Shortcut to run one SQL statement
def run(conn, sql):
    # Execute it
    conn.execute(text(sql))


# Check that the database refuses a statement
def assert_rejected(conn, sql):
    # The test passes only if a database error happens
    with pytest.raises(DBAPIError):
        # A savepoint, so the failure does not spoil the outer transaction
        with conn.begin_nested():
            # Try the statement
            run(conn, sql)


# Helper: put one customer in the control group
def add_control_customer(conn):
    # These tests are about arms and modes, not plans. Phase 4 requires a frozen plan before any assignment,
    # so switch that one rule off inside this rolled-back transaction (test_experiment_plans.py tests the rule itself)
    run(conn, "ALTER TABLE experiment.assignments DISABLE TRIGGER trg_require_frozen_plan")
    # Insert the assignment row
    run(conn, "INSERT INTO experiment.assignments VALUES "
              # Values: IDs, version, customer, cluster, arm, seed, time, trace
              "('T-AS1','T-EXP',1,'CU000001','C1','CONTROL',73,'2026-01-05 10:00','t1')")


# Helper: add one frozen message
def add_snapshot(conn):
    # Insert the snapshot row
    run(conn, "INSERT INTO campaign.message_snapshots "
              # Name the columns being filled
              "(snapshot_id,variant_id,version,offer_id,channel,language,body,content_hash) "
              # Sample values
              "VALUES ('T-SN1','T-V1',1,'OF01-I','EMAIL','English','Hello','x')")


# Test: one customer, one arm
def test_customer_cannot_be_in_two_arms(conn):
    # First assignment succeeds
    add_control_customer(conn)
    # A second one for the same customer must fail
    assert_rejected(conn, "INSERT INTO experiment.assignments VALUES "
                          # Same experiment and customer, different arm
                          "('T-AS2','T-EXP',1,'CU000001','C1','A',73,'2026-01-05 10:00','t2')")


# Test: control customers can still buy
def test_control_customer_can_purchase_without_a_message(conn):
    # Assign to control
    add_control_customer(conn)
    # Record a purchase although no message was sent
    run(conn, "INSERT INTO sim.events (event_id,assignment_id,event_type,event_time,amount_inr,policy_version,trace_id) "
              # Sample values
              "VALUES ('T-E1','T-AS1','PURCHASED','2026-01-06 12:00',500,'v0','t1')")


# Test: live and simulated records stay apart
def test_live_record_cannot_enter_simulated_events(conn):
    # Assign a customer
    add_control_customer(conn)
    # A LIVE_TEST row must be refused by the simulated table
    assert_rejected(conn, "INSERT INTO sim.events (event_id,assignment_id,mode,event_type,event_time,policy_version,trace_id) "
                          # Sample values
                          "VALUES ('T-E2','T-AS1','LIVE_TEST','CLICKED','2026-01-06','v0','t1')")


# Test: no double sending
def test_same_send_cannot_be_created_twice(conn):
    # A send needs a message snapshot
    add_snapshot(conn)
    # And, since Phase 7, a registered recipient (a made-up one, inside this rolled-back transaction)
    run(conn, "INSERT INTO delivery.recipients (recipient_id, alias, destination, destination_hash, registered_by, trace_id) "
              "VALUES ('T-R1', 'Test person', 'person@college.edu', 'hash-t-r1', 'manager', 't1')")
    # SQL with a placeholder for the send ID
    insert = ("INSERT INTO delivery.sends (send_id,idempotency_key,campaign_id,recipient_id,snapshot_id,trace_id) "
              # Both sends use the same idempotency key, KEY-1
              "VALUES ('{}','KEY-1','T-C1','T-R1','T-SN1','t1')")
    # The first send is accepted
    run(conn, insert.format("T-S1"))
    # The second is refused
    assert_rejected(conn, insert.format("T-S2"))


# Test: approved messages cannot be edited
def test_message_snapshot_cannot_be_changed(conn):
    # Add a snapshot
    add_snapshot(conn)
    # Changing its text must fail
    assert_rejected(conn, "UPDATE campaign.message_snapshots SET body = 'changed' WHERE snapshot_id = 'T-SN1'")
