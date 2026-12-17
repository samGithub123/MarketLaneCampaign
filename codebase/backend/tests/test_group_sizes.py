"""Testable counts must cover every group and never include people we may not contact."""
# text() marks a string as SQL
from sqlalchemy import text

# The code being tested
from app.modules.analytics import group_sizes
# The database connection
from app.db.session import engine


def test_every_customer_is_counted_once_per_channel():
    # One table with a row per group and channel
    table = group_sizes.count_groups()
    # Group sizes add up to all customers on each channel
    assert (table.groupby("channel")["customers"].sum() == 5200).all()
    # Eligible can never exceed the group size
    assert (table["eligible"] <= table["customers"]).all()


def test_suppressed_and_opted_out_customers_are_not_eligible():
    # Everyone counted as contactable
    eligible = group_sizes.load_eligible()
    pairs = set(zip(eligible["customer_id"], eligible["channel"]))
    with engine.connect() as conn:
        # Customers who refused or whose consent is unknown
        refused = conn.execute(text(
            "SELECT customer_id, channel FROM source.channel_consents WHERE status <> 'OPTED_IN'"))
        assert not pairs & {tuple(row) for row in refused}
        # Customers on the suppression list
        blocked = {row[0] for row in conn.execute(text("SELECT customer_id FROM source.suppression_list"))}
        assert not blocked & set(eligible["customer_id"])
