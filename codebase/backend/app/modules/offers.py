"""Offer, stock and budget checks for one campaign (SC13 and SC18).

Run these when a campaign is approved and again just before it is sent: stock, offer dates and
budget can change in between. Each check returns a Check with reason codes; nothing is raised.

Assumption: the subsidy limit (policy P05) covers campaigns created in this system. The completed
historical campaigns in the source data are not counted against it.
"""
# Used to read the claims in message copy
import re
# Used to build commitment IDs
import uuid
# A small helper to open a connection only when the caller gave none
from contextlib import contextmanager
# dataclass writes the boilerplate for a small record type
from dataclasses import dataclass
# Date and time type
from datetime import datetime

# text() marks a string as SQL
from sqlalchemy import text

# The shared database connection
from app.db.session import engine
# Turns a time with a zone into Asia/Kolkata business time
from app.modules.eligibility import business_time

# A discount stated in the copy: "20% off", "flat 20 percent discount"
PERCENT_OFF = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|per\s?cent)\s*(?:off|discount|cashback)", re.I)
# The other word order: "discount of 20%", "save up to 20%"
OFF_PERCENT = re.compile(r"(?:discount|off|save|saving)\s*(?:of\s*)?(?:up\s*to\s*)?(\d+(?:\.\d+)?)\s*(?:%|per\s?cent)", re.I)
# A money amount taken off: "INR 300 off", "Rs. 300 discount"
AMOUNT_OFF = re.compile(r"(?:₹|rs\.?|inr)\s*(\d[\d,]*)\s*(?:off|discount)", re.I)
# A shipping promise
FREE_SHIPPING = re.compile(r"free\s+(?:shipping|delivery)", re.I)


# frozen=True: the answer cannot be changed after it is made
@dataclass(frozen=True)
class Check:
    # Yes or no
    ok: bool
    # Why not; empty when ok
    reasons: tuple[str, ...] = ()
    # A useful number: discount in rupees, pieces in stock, or budget left
    value: float | None = None
    # An ID created by the check (the budget commitment)
    reference: str | None = None


@contextmanager
def _connection(conn, write: bool = False):
    # The caller's connection (tests use one that is rolled back)
    if conn is not None:
        yield conn
        return
    # Otherwise open one; a write is saved when the block ends
    with (engine.begin() if write else engine.connect()) as own:
        yield own


def _offer(conn, offer_id: str):
    # One row of the approved offer catalogue, or nothing
    return conn.execute(text("SELECT * FROM source.offer_catalog WHERE offer_id = :o"), {"o": offer_id}).first()


def check_offer(offer_id: str, at: datetime, basket_inr: float | None = None,
                until: datetime | None = None, conn=None) -> Check:
    """Is the offer approved, in date for the whole period, and in stock? Gives the discount for a basket."""
    with _connection(conn) as c:
        offer = _offer(c, offer_id)
        # Not in the approved catalogue: nothing else can be checked
        if offer is None:
            return Check(False, ("UNKNOWN_OFFER",))
        reasons = []
        # The offer must be valid at the start, and at the end of the period if one is given
        start = business_time(at).date()
        end = business_time(until).date() if until else start
        if start < datetime.fromisoformat(offer.valid_from).date():
            reasons.append("OFFER_NOT_STARTED")
        if end > datetime.fromisoformat(offer.valid_until).date():
            reasons.append("OFFER_EXPIRED")
        # At least one product in the offer's category must have stock
        in_stock = c.execute(text(
            "SELECT count(*) FROM source.products p JOIN source.product_inventory i USING (sku) "
            "WHERE p.category = :cat AND i.available_pieces > 0"), {"cat": offer.category}).scalar_one()
        if in_stock == 0:
            reasons.append("NO_STOCK_IN_CATEGORY")
        # Discount = percentage of the basket, limited by the cap, and only if the basket reaches the minimum
        discount = None
        if basket_inr is not None:
            discount = 0.0
            if basket_inr >= offer.min_basket_inr:
                discount = round(min(basket_inr * offer.discount_pct, offer.discount_cap_inr), 2)
        return Check(not reasons, tuple(reasons), discount)


def check_stock(sku: str, quantity: int = 1, conn=None) -> Check:
    """Is there enough stock of this product?"""
    with _connection(conn) as c:
        available = c.execute(text("SELECT available_pieces FROM source.product_inventory WHERE sku = :s"),
                              {"s": sku}).scalar()
        # No stock record at all
        if available is None:
            return Check(False, ("UNKNOWN_SKU",))
        # Nothing left
        if available <= 0:
            return Check(False, ("OUT_OF_STOCK",), float(available))
        # Some left, but less than asked for
        if available < quantity:
            return Check(False, ("INSUFFICIENT_STOCK",), float(available))
        return Check(True, (), float(available))


def check_copy(copy_text: str, offer_id: str, conn=None) -> Check:
    """Does the message copy promise more than the approved offer gives? Copy is untrusted text."""
    with _connection(conn) as c:
        offer = _offer(c, offer_id)
        if offer is None:
            return Check(False, ("UNKNOWN_OFFER",))
        reasons = []
        # Every percentage stated as a discount must not exceed the offer's percentage
        stated = [float(p) for p in PERCENT_OFF.findall(copy_text) + OFF_PERCENT.findall(copy_text)]
        if any(p > offer.discount_pct * 100 + 1e-9 for p in stated):
            reasons.append("UNSUPPORTED_DISCOUNT_CLAIM")
        # Every amount taken off must not exceed the offer's cap
        if any(float(a.replace(",", "")) > offer.discount_cap_inr for a in AMOUNT_OFF.findall(copy_text)):
            reasons.append("UNSUPPORTED_AMOUNT_CLAIM")
        # Free shipping may only be promised when the offer includes a shipping subsidy
        if FREE_SHIPPING.search(copy_text) and offer.shipping_subsidy_inr <= 0:
            reasons.append("UNSUPPORTED_SHIPPING_CLAIM")
        return Check(not reasons, tuple(reasons))


def commit_budget(campaign_id: str, offer_id: str, amount_inr: float, trace_id: str,
                  mode: str = "SIMULATED", conn=None) -> Check:
    """Set money aside for a campaign, unless it would pass the offer's limit or the overall limit."""
    # A commitment must be a positive amount
    if amount_inr <= 0:
        raise ValueError("amount_inr must be greater than zero")
    with _connection(conn, write=True) as c:
        # One caller at a time, so two campaigns cannot both take the last of the budget
        c.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": f"budget:{mode}"})
        offer = _offer(c, offer_id)
        if offer is None:
            return Check(False, ("UNKNOWN_OFFER",))
        # The overall limit (policy P05)
        limit = float(c.execute(text(
            "SELECT value FROM source.campaign_policies WHERE name = 'campaign_subsidy_limit_inr'")).scalar_one())
        # Money already set aside, in total and for this offer (released amounts do not count)
        spent = c.execute(text(
            "SELECT COALESCE(sum(amount_inr), 0), COALESCE(sum(amount_inr) FILTER (WHERE offer_id = :o), 0) "
            "FROM campaign.budget_commitments WHERE mode = CAST(:m AS audit.mode) AND status <> 'RELEASED'"),
            {"o": offer_id, "m": mode}).one()
        total, for_offer = float(spent[0]), float(spent[1])
        reasons = []
        if for_offer + amount_inr > offer.budget_limit_inr:
            reasons.append("OFFER_BUDGET_EXCEEDED")
        if total + amount_inr > limit:
            reasons.append("AGGREGATE_BUDGET_EXCEEDED")
        # Over budget: set nothing aside, and say how much is left
        if reasons:
            return Check(False, tuple(reasons), round(limit - total, 2))
        commitment_id = f"BUD-{uuid.uuid4().hex[:12]}"
        c.execute(text(
            "INSERT INTO campaign.budget_commitments (commitment_id, campaign_id, offer_id, amount_inr, mode, trace_id) "
            "VALUES (:id, :campaign, :offer, :amount, CAST(:mode AS audit.mode), :trace)"),
            {"id": commitment_id, "campaign": campaign_id, "offer": offer_id, "amount": amount_inr,
             "mode": mode, "trace": trace_id})
        return Check(True, (), round(limit - total - amount_inr, 2), commitment_id)


def release_budget(commitment_id: str, conn=None) -> None:
    """Give a commitment back, for example when a campaign is cancelled."""
    with _connection(conn, write=True) as c:
        c.execute(text("UPDATE campaign.budget_commitments SET status = 'RELEASED' WHERE commitment_id = :id"),
                  {"id": commitment_id})
