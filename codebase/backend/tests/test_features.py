"""The feature table must be one row per customer and agree with its sources."""
# text() marks a string as SQL
from sqlalchemy import text

# The database connection
from app.db.session import engine

# The table being tested
TABLE = "features.customer_features_v1"


# Run a query that returns one value
def value(sql):
    # Open a connection
    with engine.connect() as conn:
        # Return that single value
        return conn.execute(text(sql)).scalar_one()


# Test: one row for every customer
def test_one_row_per_customer():
    # Row counts must match
    assert value(f"SELECT count(*) FROM {TABLE}") == value("SELECT count(*) FROM source.customers")


# Test: no order is lost or counted twice
def test_order_count_matches_source():
    # Total in the feature table...
    assert value(f"SELECT sum(orders_24m) FROM {TABLE}") == value(
        # ...equals the non-cancelled orders before the cutoff
        "SELECT count(*) FROM features.v_orders WHERE order_status <> 'CANCELLED'")


# Test: joins did not inflate money
def test_ordered_value_is_not_inflated():
    # Total in the feature table...
    assert value(f"SELECT sum(ordered_value_inr) FROM {TABLE}") == value(
        # ...equals the sum of order lines...
        "SELECT sum(i.line_total_inr::numeric) FROM source.order_items i "
        # ...for the same non-cancelled orders
        "JOIN features.v_orders o USING (order_id) WHERE o.order_status <> 'CANCELLED'")


# Test: kept money is part of ordered money
def test_kept_value_never_exceeds_ordered_value():
    # No row may break this
    assert value(f"SELECT count(*) FROM {TABLE} WHERE kept_value_inr > ordered_value_inr") == 0


# Test: customers without orders look empty
def test_customers_without_orders_have_no_recency_and_no_value():
    # Count rows with no orders...
    assert value(f"SELECT count(*) FROM {TABLE} WHERE orders_24m = 0 "
                 # ...that still show a last-order date or money; expect none
                 "AND (days_since_last_order IS NOT NULL OR ordered_value_inr <> 0)") == 0
