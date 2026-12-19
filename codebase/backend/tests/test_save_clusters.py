"""Saved groups must cover everyone, be repeatable and be impossible to edit."""
# The test framework
import pytest
# text() marks a string as SQL
from sqlalchemy import text
# The error raised when the database refuses something
from sqlalchemy.exc import DBAPIError

# The code being tested
# Gives each test empty campaign tables
from tests.conftest import clean_slate
from app.modules.analytics import save_clusters
# The database connection
from app.db.session import engine


@pytest.fixture
def conn():
    """Everything a test saves is rolled back."""
    with engine.connect() as connection:
        transaction = connection.begin()
        # Ignore anything saved by real use; undone with the rollback
        clean_slate(connection)
        yield connection
        transaction.rollback()


def test_every_customer_is_saved_once(conn):
    # Save (or find) the run
    run_id, _ = save_clusters.save_run(conn)
    # One row for each of the 5,200 customers
    count = conn.execute(text("SELECT count(*) FROM segments.assignments WHERE cluster_run_id = :r"),
                         {"r": run_id}).scalar_one()
    assert count == 5200


def test_rerun_gives_the_same_run_and_adds_nothing(conn):
    # Save twice
    first, _ = save_clusters.save_run(conn)
    second, is_new = save_clusters.save_run(conn)
    # Same ID, and the second call saved nothing
    assert first == second and not is_new


def test_saved_groups_cannot_be_changed(conn):
    save_clusters.save_run(conn)
    # An edit must be refused by the database
    with pytest.raises(DBAPIError):
        with conn.begin_nested():
            conn.execute(text("UPDATE segments.assignments SET cluster_id = 0"))
