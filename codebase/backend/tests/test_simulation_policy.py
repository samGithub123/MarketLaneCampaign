"""The simulation policy: valid values, honest measured rates, repeatable fingerprint and sensitivity variants."""
# The test framework
import pytest

# Makes the simulator package findable
import app.modules.simulation  # noqa: F401
# The database connection
from app.db.session import engine
# The code being tested
from app.modules.simulation import calibrate
from marketlane_sim import policy as policies


def test_measured_numbers_match_the_database():
    with engine.connect() as conn:
        found = calibrate.measured_rates(conn)
    assert calibrate.compare(policies.load_policy(), found) == []


def test_policy_states_its_assumptions_and_limits():
    policy = policies.load_policy()
    assert policy["version"] == "sim-policy-1.0" and len(policy["limitations"]) >= 4
    # No setting is tied to an arm label or a cluster number: that would let a winner be built in
    names = " ".join(policy["message"]).lower() + " " + " ".join(policy["organic"]).lower()
    assert "arm_" not in names and "variant" not in names and "cluster" not in names


def test_hash_changes_only_when_settings_change():
    first, second = policies.load_policy(), policies.load_policy()
    assert policies.config_hash(first) == policies.config_hash(second)
    assert policies.config_hash(policies.load_policy("uplift_double")) != policies.config_hash(first)


@pytest.mark.parametrize("variant", ["uplift_half", "uplift_double", "strong_fatigue"])
def test_each_sensitivity_variant_is_valid_and_named(variant):
    changed = policies.load_policy(variant)
    assert changed["version"].endswith(variant)
    # The standard policy is not altered by building a variant
    assert policies.load_policy()["message"]["extra_purchase_probability"] == 0.012


def test_unknown_variant_and_impossible_values_are_refused():
    with pytest.raises(ValueError):
        policies.load_policy("nope")
    broken = policies.load_policy()
    broken["measured"]["bounce_rate"] = 1.5
    with pytest.raises(ValueError):
        policies.validate(broken)


def test_a_refund_later_than_maturity_is_refused():
    broken = policies.load_policy()
    broken["timing"]["refund_delay_days_max"] = 30
    with pytest.raises(ValueError):
        policies.validate(broken)
