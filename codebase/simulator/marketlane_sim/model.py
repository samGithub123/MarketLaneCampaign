"""The response model: what one customer does after being assigned. Pure Python, no database, no clock of its own.

Every random draw is a hash of (seed, run, customer, event name). So a replay gives the same events, the order
in which customers are processed does not matter, and the arm label (A, B, CONTROL) is never part of a draw:
two identical messages therefore behave identically for the same customer.
"""
# Turns a hash into a number
import hashlib
# Exponential, logarithm, cosine
import math
# Simple record types
from dataclasses import dataclass, field
# Dates and durations
from datetime import datetime, timedelta


@dataclass(frozen=True)
class Profile:
    """What is known about a customer before the cutoff, plus recent contact load."""
    customer_id: str
    orders_90d: int = 0
    orders_24m: int = 0
    cart_adds_90d: int = 0
    avg_basket_inr: float | None = None
    declared_category: str | None = None
    top_category: str | None = None
    preferred_language: str = "English"
    preferred_channel: str = "EMAIL"
    preferred_send_hour: int = 18
    budget_band: str = "BALANCED"
    open_tickets: int = 0
    recent_contacts: int = 0


@dataclass(frozen=True)
class Treatment:
    """The message and offer as approved. Control has no Treatment at all (None)."""
    offer_id: str
    category: str
    offer_type: str
    discount_pct: float
    discount_cap_inr: float
    min_basket_inr: float
    shipping_subsidy_inr: float
    channel: str
    language: str


@dataclass(frozen=True)
class Economics:
    """Cost rules used to turn a purchase into contribution."""
    cogs_ratio: float            # product cost as a share of list value
    fulfilment_inr: float        # cost to ship one order
    return_handling_inr: float   # cost to handle one return
    cogs_recovery: float         # share of product cost recovered on a return
    contact_cost_inr: float      # cost of sending one message


@dataclass(frozen=True)
class Event:
    """One thing that happened, at a simulated business time."""
    event_id: str
    assignment_id: str
    customer_id: str
    event_type: str
    event_time: datetime
    amount_inr: float | None = None
    details: dict = field(default_factory=dict)


def draw(seed: int, run_id: str, customer_id: str, key: str) -> float:
    """A repeatable number in [0, 1) for one customer and one question."""
    digest = hashlib.sha256(f"{seed}|{run_id}|{customer_id}|{key}".encode()).digest()
    # First 8 bytes as a whole number, divided by the largest possible value plus one
    return int.from_bytes(digest[:8], "big") / 2**64


def organic_probability(profile: Profile, policy: dict) -> float:
    """Chance of buying in the purchase window with no message at all."""
    rules, window = policy["organic"], policy["timing"]["purchase_window_days"]
    if profile.orders_24m == 0:
        # Never ordered: a small floor, raised a little by recent cart adds
        probability = rules["floor_probability"] + rules["cart_add_bonus_per_add"] * profile.cart_adds_90d
    else:
        # Orders per day: recent behaviour and the two-year habit, weighted
        weight = rules["weight_last_90_days"]
        per_day = weight * profile.orders_90d / 90 + (1 - weight) * profile.orders_24m / 730
        # Chance of at least one order in the window
        probability = 1 - math.exp(-per_day * window)
    # Keep it between the floor and the cap
    return min(max(probability, rules["floor_probability"]), rules["max_probability"])


def message_factor(profile: Profile, treatment: Treatment, send_at: datetime, policy: dict) -> float:
    """How well this message fits this customer now. 1.0 is neutral. Depends on content and context, never on the arm."""
    rules = policy["message"]
    # Is the offer about something the customer has shown interest in?
    interested = treatment.category in (profile.declared_category, profile.top_category)
    factor = rules["category_match"] if interested else rules["category_mismatch"]
    # Wrong language reads badly
    if treatment.language != profile.preferred_language:
        factor *= rules["language_mismatch"]
    if treatment.channel == profile.preferred_channel:
        factor *= rules["preferred_channel_match"]
    # Sent within two hours of the preferred time
    if abs(send_at.hour - profile.preferred_send_hour) <= 2:
        factor *= rules["hour_match"]
    if treatment.offer_type == "INFORMATION":
        # News without a discount suits premium shoppers slightly better
        if profile.budget_band == "PREMIUM":
            factor *= rules["information_for_premium_shopper"]
    else:
        # Discounts matter most to value-minded shoppers
        factor *= rules.get(f"discount_for_{profile.budget_band.lower()}_shopper", 1.0)
    # Each recent contact tires the customer a little more
    factor *= rules["fatigue_per_recent_contact"] ** profile.recent_contacts
    # An unsolved problem makes promotions less welcome
    if profile.open_tickets:
        factor *= rules["open_support_ticket"]
    return factor


def basket_value(seed: int, run_id: str, profile: Profile, policy: dict) -> float:
    """The list value of an order: the customer's usual basket with some spread."""
    usual = profile.avg_basket_inr or policy["measured"]["typical_basket_inr"]
    spread = policy["organic"]["basket_spread"]
    # Two uniform draws make one bell-curve number (Box-Muller)
    u1 = max(draw(seed, run_id, profile.customer_id, "basket_1"), 1e-12)
    u2 = draw(seed, run_id, profile.customer_id, "basket_2")
    z = math.sqrt(-2 * math.log(u1)) * math.cos(2 * math.pi * u2)
    # Log-normal with average equal to the usual basket
    return round(usual * math.exp(spread * z - spread**2 / 2), 2)


def simulate(run_id: str, seed: int, assignment_id: str, profile: Profile, treatment: Treatment | None,
             send_at: datetime, economics: Economics, policy: dict) -> list[Event]:
    """All events for one assigned customer, in time order. `treatment=None` means control: no message, organic buying only."""
    customer = profile.customer_id
    events: list[Event] = []
    timing, measured, rules = policy["timing"], policy["measured"], policy["message"]
    window_end = send_at + timedelta(days=timing["purchase_window_days"])

    def chance(key: str) -> float:
        return draw(seed, run_id, customer, key)

    def emit(kind: str, when: datetime, amount: float | None = None, **details) -> None:
        # One event of each kind per customer and run, so the ID is stable and a replay cannot add a second one
        events.append(Event(f"{run_id}:{customer}:{kind}", assignment_id, customer, kind, when.replace(microsecond=0), amount, details))

    # The message, only for customers who are sent one
    opened_at, extra_probability = None, 0.0
    if treatment is not None:
        emit("SENT", send_at, contact_cost_inr=economics.contact_cost_inr)
        if chance("bounce") < measured["bounce_rate"]:
            # A bounced message is never opened or clicked
            emit("DELIVERY_FAILED", send_at + timedelta(minutes=1))
        else:
            emit("DELIVERED", send_at + timedelta(minutes=1))
            factor = message_factor(profile, treatment, send_at, policy)
            if chance("open") < min(1.0, measured["open_rate_of_delivered"] * factor):
                opened_at = send_at + timedelta(hours=1 + chance("open_delay") * (timing["open_delay_hours_max"] - 1))
                emit("OPENED", opened_at)
                clicked = chance("click") < min(1.0, measured["click_rate_of_opened"] * factor)
                if clicked:
                    emit("CLICKED", opened_at + timedelta(minutes=2))
                # The small extra chance of buying that an opened message adds
                extra_probability = min(1.0, rules["extra_purchase_probability"] * factor * (rules["click_bonus_for_purchase"] if clicked else 1.0))
                tired = rules["fatigue_unsubscribe_multiplier"] if profile.recent_contacts else 1.0
                if chance("unsubscribe") < measured["unsubscribe_rate_of_delivered"] * tired:
                    emit("UNSUBSCRIBED", opened_at + timedelta(minutes=10))

    # At most one order in the window: the customer's own (organic), or one the message brought about
    bought_at, source = None, None
    if chance("organic") < organic_probability(profile, policy):
        bought_at, source = send_at + (window_end - send_at) * chance("organic_time"), "organic"
    elif opened_at is not None and chance("message_buy") < extra_probability:
        bought_at, source = opened_at + (window_end - opened_at) * chance("message_time"), "message"

    if bought_at is not None:
        value = basket_value(seed, run_id, profile, policy)
        discount, shipping = 0.0, 0.0
        # An offer is used only by someone who saw it before buying and whose basket is big enough
        if opened_at is not None and bought_at >= opened_at and value >= treatment.min_basket_inr:
            discount = round(min(value * treatment.discount_pct, treatment.discount_cap_inr), 2)
            shipping = treatment.shipping_subsidy_inr
        cogs = round(value * economics.cogs_ratio, 2)
        # `source` is the simulator's own knowledge, kept for evidence; the analysis must not use it
        emit("PURCHASED", bought_at, round(value - discount, 2), list_value_inr=value, discount_inr=discount, cogs_inr=cogs,
             fulfilment_inr=economics.fulfilment_inr, shipping_subsidy_inr=shipping, source=source)
        if chance("refund") < measured["refund_rate_of_purchases"]:
            days = timing["refund_delay_days_min"] + chance("refund_delay") * (timing["refund_delay_days_max"] - timing["refund_delay_days_min"])
            emit("REFUNDED", bought_at + timedelta(days=days), round(value - discount, 2),
                 cogs_recovered_inr=round(cogs * economics.cogs_recovery, 2), return_handling_inr=economics.return_handling_inr)
    return sorted(events, key=lambda e: (e.event_time, e.event_id))


def visible_events(events: list[Event], at: datetime) -> list[Event]:
    """Only what had happened by `at`: a later refund cannot be seen early."""
    return [e for e in events if e.event_time <= at]


def contribution(events: list[Event]) -> float:
    """Money kept: what was paid, minus refunds, product, shipping, return and contact costs."""
    total = 0.0
    for event in events:
        d = event.details
        if event.event_type == "SENT":
            total -= d["contact_cost_inr"]
        elif event.event_type == "PURCHASED":
            # amount is list value minus discount
            total += event.amount_inr - d["cogs_inr"] - d["fulfilment_inr"] - d["shipping_subsidy_inr"]
        elif event.event_type == "REFUNDED":
            total += d["cogs_recovered_inr"] - event.amount_inr - d["return_handling_inr"]
    return round(total, 2)


def retained_purchase(events: list[Event]) -> bool:
    # Bought and not refunded
    kinds = {e.event_type for e in events}
    return "PURCHASED" in kinds and "REFUNDED" not in kinds


def run(run_id: str, seed: int, assignments, send_at: datetime, economics: Economics, policy: dict) -> list[Event]:
    """Simulate many customers. `assignments` yields (assignment_id, Profile, Treatment or None). Input order does not matter."""
    events: list[Event] = []
    for assignment_id, profile, treatment in assignments:
        events.extend(simulate(run_id, seed, assignment_id, profile, treatment, send_at, economics, policy))
    return sorted(events, key=lambda e: e.event_id)


def events_fingerprint(events: list[Event]) -> str:
    # One SHA-256 over every event: two runs match only if everything about every event matches
    lines = sorted(f"{e.event_id}|{e.event_type}|{e.event_time.isoformat()}|{e.amount_inr}|{sorted(e.details.items())}" for e in events)
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()
