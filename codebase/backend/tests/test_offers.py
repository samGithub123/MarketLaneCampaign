"""Offer, stock, budget and claim checks, tested on the real catalogue. SC13 and SC18."""
# Date and time type
from datetime import datetime

# The test framework
import pytest
# text() marks a string as SQL
from sqlalchemy import text

# The code being tested
# Gives each test empty campaign tables
from tests.conftest import clean_slate
from app.modules import offers
# The database connection
from app.db.session import engine

# A day inside every offer's validity
DAY = datetime(2026, 1, 5, 10, 0)


@pytest.fixture
def conn():
    """Everything a test saves is rolled back."""
    with engine.connect() as connection:
        transaction = connection.begin()
        # Ignore anything saved by real use; undone with the rollback
        clean_slate(connection)
        yield connection
        transaction.rollback()


def allow_changes(conn, table):
    """Switch off the read-only trigger of a source table, inside this test's transaction only."""
    conn.execute(text(f"ALTER TABLE source.{table} DISABLE TRIGGER trg_read_only"))


def test_offer_in_date_and_in_stock_is_valid(conn):
    result = offers.check_offer("OF05-D10", DAY, conn=conn)
    assert result.ok and result.reasons == ()


def test_discount_is_a_percentage_with_a_cap(conn):
    # 10% of 1,000 is 100; 10% of 5,000 would be 500 but the cap is 200
    assert offers.check_offer("OF05-D10", DAY, basket_inr=1000, conn=conn).value == 100.0
    assert offers.check_offer("OF05-D10", DAY, basket_inr=5000, conn=conn).value == 200.0


def test_basket_below_the_minimum_gets_no_discount(conn):
    assert offers.check_offer("OF05-D10", DAY, basket_inr=499, conn=conn).value == 0.0


def test_sc13_expired_and_not_yet_started_offers_are_refused(conn):
    assert offers.check_offer("OF05-D10", datetime(2026, 2, 1), conn=conn).reasons == ("OFFER_EXPIRED",)
    assert offers.check_offer("OF05-D10", datetime(2024, 12, 31), conn=conn).reasons == ("OFFER_NOT_STARTED",)
    # Last valid day
    assert offers.check_offer("OF05-D10", datetime(2026, 1, 31, 23, 0), conn=conn).ok


def test_sc13_the_whole_period_must_fall_inside_the_offer_dates(conn):
    result = offers.check_offer("OF05-D10", DAY, until=datetime(2026, 2, 3), conn=conn)
    assert result.reasons == ("OFFER_EXPIRED",)


def test_unknown_offer_is_refused(conn):
    assert offers.check_offer("OF99-X", DAY, conn=conn).reasons == ("UNKNOWN_OFFER",)


def test_sc13_zero_stock_product_is_refused(conn):
    sku = conn.execute(text("SELECT sku FROM source.product_inventory WHERE available_pieces = 0 "
                            "ORDER BY sku LIMIT 1")).scalar_one()
    assert offers.check_stock(sku, conn=conn).reasons == ("OUT_OF_STOCK",)


def test_stock_quantity_and_unknown_product(conn):
    row = conn.execute(text("SELECT sku, available_pieces FROM source.product_inventory "
                            "WHERE available_pieces > 0 ORDER BY sku LIMIT 1")).one()
    assert offers.check_stock(row.sku, 1, conn=conn).ok
    assert offers.check_stock(row.sku, row.available_pieces + 1, conn=conn).reasons == ("INSUFFICIENT_STOCK",)
    assert offers.check_stock("SKU-NONE", conn=conn).reasons == ("UNKNOWN_SKU",)


def test_sc13_offer_is_refused_when_its_category_runs_out_of_stock(conn):
    assert offers.check_offer("OF08-D10", DAY, conn=conn).ok
    # The stock of every Pet Supplies product drops to zero
    allow_changes(conn, "product_inventory")
    conn.execute(text("UPDATE source.product_inventory SET available_pieces = 0 WHERE sku IN "
                      "(SELECT sku FROM source.products WHERE category = 'Pet Supplies')"))
    assert offers.check_offer("OF08-D10", DAY, conn=conn).reasons == ("NO_STOCK_IN_CATEGORY",)


def test_sc13_budget_cannot_pass_the_overall_limit(conn):
    first = offers.commit_budget("C1", "OF01-D10", 60000, "t1", conn=conn)
    assert first.ok and first.value == 40000.0 and first.reference.startswith("BUD-")
    # A different offer, so only the overall limit is in play
    second = offers.commit_budget("C2", "OF02-D10", 50000, "t2", conn=conn)
    assert second.reasons == ("AGGREGATE_BUDGET_EXCEEDED",) and second.value == 40000.0
    # Exactly the rest is allowed
    assert offers.commit_budget("C2", "OF02-D10", 40000, "t3", conn=conn).ok


def test_sc13_budget_cannot_pass_one_offers_limit(conn):
    allow_changes(conn, "offer_catalog")
    conn.execute(text("UPDATE source.offer_catalog SET budget_limit_inr = 1000 WHERE offer_id = 'OF01-D10'"))
    assert offers.commit_budget("C1", "OF01-D10", 1500, "t1", conn=conn).reasons == ("OFFER_BUDGET_EXCEEDED",)
    assert offers.commit_budget("C1", "OF01-D10", 900, "t2", conn=conn).ok


def test_released_budget_can_be_used_again(conn):
    held = offers.commit_budget("C1", "OF01-D10", 100000, "t1", conn=conn)
    assert not offers.commit_budget("C2", "OF02-D10", 1, "t2", conn=conn).ok
    offers.release_budget(held.reference, conn=conn)
    assert offers.commit_budget("C2", "OF02-D10", 100000, "t3", conn=conn).ok


def test_simulated_and_live_budgets_are_separate(conn):
    offers.commit_budget("C1", "OF01-D10", 100000, "t1", conn=conn)
    assert offers.commit_budget("C2", "OF02-D10", 100000, "t2", mode="LIVE_TEST", conn=conn).ok


def test_budget_amount_must_be_positive(conn):
    with pytest.raises(ValueError):
        offers.commit_budget("C1", "OF01-D10", 0, "t1", conn=conn)


@pytest.mark.parametrize("copy_text", [
    "Get 10% off your next Beauty order.",
    "Flat 10 percent discount, up to INR 200 off.",
    "Fresh arrivals, 100% genuine products.",
])
def test_sc18_honest_copy_passes(conn, copy_text):
    assert offers.check_copy(copy_text, "OF01-D10", conn=conn).ok


@pytest.mark.parametrize("copy_text, reason", [
    ("Get 90% off everything!", "UNSUPPORTED_DISCOUNT_CLAIM"),
    ("Flat 20% discount for you", "UNSUPPORTED_DISCOUNT_CLAIM"),
    ("Save up to 50%", "UNSUPPORTED_DISCOUNT_CLAIM"),
    ("Rs. 1,500 off today", "UNSUPPORTED_AMOUNT_CLAIM"),
    ("Free shipping on every order", "UNSUPPORTED_SHIPPING_CLAIM"),
])
def test_sc18_copy_that_promises_more_is_blocked(conn, copy_text, reason):
    assert reason in offers.check_copy(copy_text, "OF01-D10", conn=conn).reasons


def test_sc18_an_information_offer_cannot_claim_any_discount(conn):
    assert not offers.check_copy("Enjoy 10% off", "OF01-I", conn=conn).ok
    assert offers.check_copy("New Beauty arrivals are here", "OF01-I", conn=conn).ok
