"""The feature table must be one row per customer and agree with its sources."""
from sqlalchemy import text

from app.db.session import engine

TABLE = "features.customer_features_v1"


def value(sql):
    with engine.connect() as conn:
        return conn.execute(text(sql)).scalar_one()


def test_one_row_per_customer():
    assert value(f"SELECT count(*) FROM {TABLE}") == value("SELECT count(*) FROM source.customers")


def test_order_count_matches_source():
    assert value(f"SELECT sum(orders_24m) FROM {TABLE}") == value(
        "SELECT count(*) FROM features.v_orders WHERE order_status <> 'CANCELLED'")


def test_ordered_value_is_not_inflated():
    assert value(f"SELECT sum(ordered_value_inr) FROM {TABLE}") == value(
        "SELECT sum(i.line_total_inr::numeric) FROM source.order_items i "
        "JOIN features.v_orders o USING (order_id) WHERE o.order_status <> 'CANCELLED'")


def test_kept_value_never_exceeds_ordered_value():
    assert value(f"SELECT count(*) FROM {TABLE} WHERE kept_value_inr > ordered_value_inr") == 0


def test_customers_without_orders_have_no_recency_and_no_value():
    assert value(f"SELECT count(*) FROM {TABLE} WHERE orders_24m = 0 "
                 "AND (days_since_last_order IS NOT NULL OR ordered_value_inr <> 0)") == 0
