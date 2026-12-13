"""SC21: nothing dated on or after the cutoff may reach the features schema."""
import pytest
from sqlalchemy import text

from app.db.session import engine

# promised_delivery_at is an expectation, built_at is when a feature table was created.
ALLOWED = {"promised_delivery_at", "built_at"}


def date_columns(conn):
    rows = conn.execute(text(
        "SELECT table_name, column_name FROM information_schema.columns "
        "WHERE table_schema = 'features' "
        "AND data_type IN ('date', 'timestamp without time zone', 'timestamp with time zone')"
    ))
    return [(t, c) for t, c in rows if c not in ALLOWED]


def leaks(conn):
    found = []
    for table, column in date_columns(conn):
        count = conn.execute(text(
            f'SELECT count(*) FROM features."{table}" WHERE "{column}" >= features.cutoff()'
        )).scalar_one()
        if count:
            found.append((table, column, count))
    return found


@pytest.fixture
def conn():
    with engine.connect() as connection:
        transaction = connection.begin()
        yield connection
        transaction.rollback()


def test_cutoff_is_1_january_2026(conn):
    assert str(conn.execute(text("SELECT features.cutoff()")).scalar_one()) == "2026-01-01 00:00:00"


def test_no_feature_data_from_after_the_cutoff(conn):
    assert date_columns(conn), "no date columns found, so nothing was checked"
    assert leaks(conn) == []


def test_the_check_detects_a_leak(conn):
    """Plant a future row (rolled back afterwards) to prove the check can fail."""
    conn.execute(text("CREATE TABLE features.leak_probe (happened_at timestamp)"))
    conn.execute(text("INSERT INTO features.leak_probe VALUES ('2026-01-02')"))
    assert ("leak_probe", "happened_at", 1) in leaks(conn)
