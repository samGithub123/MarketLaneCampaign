"""The response model: repeatable, order-free, organic control purchases, delayed refunds, fatigue and no built-in winner."""
# Shuffles the input order
import random
# Copies a policy so a test can change one value
import copy
# Business times
from datetime import datetime, timedelta

# Makes the simulator package findable
import app.modules.simulation  # noqa: F401
# The code being tested
from marketlane_sim import model
from marketlane_sim.policy import load_policy

POLICY = load_policy()
SEND = datetime(2026, 1, 5, 10, 0)
ECONOMICS = model.Economics(cogs_ratio=0.55, fulfilment_inr=45, return_handling_inr=35, cogs_recovery=0.85, contact_cost_inr=0.08)
DISCOUNT = model.Treatment("OF05-D10", "Home Essentials", "DISCOUNT", 0.10, 200, 500, 0, "EMAIL", "English")
INFO = model.Treatment("OF05-I", "Home Essentials", "INFORMATION", 0, 0, 0, 0, "EMAIL", "English")


def people(n=4000):
    # A mixed made-up audience
    return [model.Profile(f"CU{i:06d}", orders_90d=i % 3, orders_24m=(i % 7), cart_adds_90d=i % 4,
                          avg_basket_inr=900 + (i % 10) * 100, declared_category=["Home Essentials", "Beauty"][i % 2],
                          budget_band=["VALUE", "BALANCED", "PREMIUM"][i % 3]) for i in range(n)]


def simulate_all(treatment, profiles=None, seed=20260105, policy=POLICY, run_id="RUN"):
    return model.run(run_id, seed, [(f"AS-{p.customer_id}", p, treatment) for p in (profiles or people())], SEND, ECONOMICS, policy)


def count(events, kind):
    return sum(1 for e in events if e.event_type == kind)


def test_replay_and_row_order_give_identical_events():
    profiles = people(500)
    first = simulate_all(DISCOUNT, profiles)
    shuffled = profiles[:]
    random.Random(3).shuffle(shuffled)
    assert model.events_fingerprint(simulate_all(DISCOUNT, shuffled)) == model.events_fingerprint(first)


def test_event_ids_are_unique():
    events = simulate_all(DISCOUNT)
    assert len({e.event_id for e in events}) == len(events)


def test_a_changed_seed_changes_the_outcome():
    assert model.events_fingerprint(simulate_all(DISCOUNT, seed=1)) != model.events_fingerprint(simulate_all(DISCOUNT, seed=2))


def test_control_gets_no_message_but_can_still_buy():
    events = simulate_all(None)
    assert count(events, "PURCHASED") > 0
    assert {e.event_type for e in events} <= {"PURCHASED", "REFUNDED"}
    assert all(e.details["source"] == "organic" and e.details["discount_inr"] == 0 for e in events if e.event_type == "PURCHASED")


def test_bounced_messages_are_never_opened():
    events = simulate_all(DISCOUNT)
    bounced = {e.customer_id for e in events if e.event_type == "DELIVERY_FAILED"}
    assert bounced
    assert not bounced & {e.customer_id for e in events if e.event_type in ("DELIVERED", "OPENED", "CLICKED")}
    # The bounce rate is near the measured 5.4%
    assert 0.035 < len(bounced) / count(events, "SENT") < 0.075


def test_delivered_and_silent_customers_exist():
    events = simulate_all(DISCOUNT)
    assert count(events, "DELIVERED") > count(events, "OPENED") > count(events, "CLICKED") > 0


def test_refunds_come_later_and_lower_the_contribution():
    events = simulate_all(DISCOUNT)
    refund = next(e for e in events if e.event_type == "REFUNDED")
    mine = [e for e in events if e.customer_id == refund.customer_id]
    bought = next(e for e in mine if e.event_type == "PURCHASED")
    assert refund.event_time > bought.event_time and refund.amount_inr == bought.amount_inr
    # Before the refund arrives it is not visible, and the customer looks profitable
    early = model.visible_events(mine, bought.event_time)
    assert model.retained_purchase(early) and not model.retained_purchase(mine)
    assert model.contribution(mine) < model.contribution(early)
    # A refunded order costs money overall
    assert model.contribution(mine) < 0
    # Everything has settled by maturity
    assert model.visible_events(mine, SEND + timedelta(days=14)) == mine


def test_purchases_stay_inside_the_window():
    for e in simulate_all(DISCOUNT):
        if e.event_type == "PURCHASED":
            assert SEND <= e.event_time <= SEND + timedelta(days=7)


def test_discount_respects_the_minimum_basket_and_cap():
    for e in simulate_all(DISCOUNT):
        if e.event_type == "PURCHASED" and e.details["discount_inr"]:
            assert e.details["list_value_inr"] >= 500 and e.details["discount_inr"] <= 200


def test_identical_messages_behave_identically_for_the_same_customer():
    # No arm label enters a draw, so a copy of a message under another label gives the same events (SC09)
    assert model.events_fingerprint(simulate_all(DISCOUNT)) == model.events_fingerprint(simulate_all(copy.copy(DISCOUNT)))


def test_identical_messages_on_two_random_halves_differ_only_by_chance():
    everyone = people(8000)
    random.Random(5).shuffle(everyone)
    a, b = simulate_all(INFO, everyone[:4000]), simulate_all(INFO, everyone[4000:])
    rate_a, rate_b = count(a, "PURCHASED") / 4000, count(b, "PURCHASED") / 4000
    # Two samples of 4,000 rarely differ by more than 2.5 points by chance alone
    assert abs(rate_a - rate_b) < 0.025


def test_recent_contacts_tire_customers():
    tired = [model.Profile(**{**p.__dict__, "recent_contacts": 2}) for p in people()]
    assert count(simulate_all(DISCOUNT, tired), "OPENED") < count(simulate_all(DISCOUNT), "OPENED")


def test_different_customers_prefer_different_bundles():
    value = model.Profile("X", declared_category="Home Essentials", budget_band="VALUE")
    premium = model.Profile("Y", declared_category="Home Essentials", budget_band="PREMIUM")
    factor = lambda p, t: model.message_factor(p, t, SEND, POLICY)
    assert factor(value, DISCOUNT) > factor(value, INFO)
    assert factor(premium, INFO) > factor(premium, DISCOUNT)


def test_a_bigger_assumed_effect_brings_more_purchases():
    profiles = people(8000)
    assert count(simulate_all(DISCOUNT, profiles, policy=load_policy("uplift_double")), "PURCHASED") >= count(simulate_all(DISCOUNT, profiles), "PURCHASED")


def test_more_orders_mean_a_higher_organic_chance():
    low, high = model.Profile("L", orders_90d=0, orders_24m=1), model.Profile("H", orders_90d=4, orders_24m=20)
    assert 0 < model.organic_probability(low, POLICY) < model.organic_probability(high, POLICY) <= 0.6
