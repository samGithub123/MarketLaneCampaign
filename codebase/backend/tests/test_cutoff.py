"""SC21: nothing dated on or after the cutoff may reach the features schema."""
# The test framework
import pytest
# text() marks a string as SQL
from sqlalchemy import text

# The database connection
# Gives each test empty campaign tables
from tests.conftest import clean_slate
from app.db.session import engine

# promised_delivery_at is an expectation, built_at is when a feature table was created.
# Date columns that may hold later dates
ALLOWED = {"promised_delivery_at", "built_at"}


# Find every date column in the features schema
def date_columns(conn):
    # Ask the database's own catalogue
    rows = conn.execute(text(
        # Columns of every table and view
        "SELECT table_name, column_name FROM information_schema.columns "
        # Only the features schema
        "WHERE table_schema = 'features' "
        # Only date and time types
        "AND data_type IN ('date', 'timestamp without time zone', 'timestamp with time zone')"
    ))
    # Return (table, column) pairs, skipping the allowed ones
    return [(t, c) for t, c in rows if c not in ALLOWED]


# Find columns holding dates on or after the cutoff
def leaks(conn):
    # Start with nothing found
    found = []
    # Check each date column
    for table, column in date_columns(conn):
        # Count the rows that break the rule
        count = conn.execute(text(
            # Compare the column with the cutoff
            f'SELECT count(*) FROM features."{table}" WHERE "{column}" >= features.cutoff()'
        # The count is a single number
        )).scalar_one()
        # If any rows break the rule
        if count:
            # Remember where and how many
            found.append((table, column, count))
    # An empty list means no leak
    return found


# A pytest fixture prepares something each test needs
@pytest.fixture
# Give a test its own connection
def conn():
    # Open the connection
    with engine.connect() as connection:
        # Start a transaction
        transaction = connection.begin()
        # Ignore anything saved by real use; undone with the rollback
        clean_slate(connection)
        # Hand it to the test
        yield connection
        # Undo everything the test did
        transaction.rollback()


# Test: the cutoff is the expected moment
def test_cutoff_is_1_january_2026(conn):
    # Read it from the database and compare
    assert str(conn.execute(text("SELECT features.cutoff()")).scalar_one()) == "2026-01-01 00:00:00"


# Test: no future data in features
def test_no_feature_data_from_after_the_cutoff(conn):
    # Guard against a check that looked at nothing
    assert date_columns(conn), "no date columns found, so nothing was checked"
    # No leaks allowed
    assert leaks(conn) == []


# Test: prove the check can catch a leak
def test_the_check_detects_a_leak(conn):
    """Plant a future row (rolled back afterwards) to prove the check can fail."""
    # Create a temporary table
    conn.execute(text("CREATE TABLE features.leak_probe (happened_at timestamp)"))
    # Put a date after the cutoff in it
    conn.execute(text("INSERT INTO features.leak_probe VALUES ('2026-01-02')"))
    # The check must report exactly this row
    assert ("leak_probe", "happened_at", 1) in leaks(conn)
