"""Load and check the simulation policy, and fingerprint it so a run can say exactly which rules it used."""
# Copies the settings so a variant does not change the original
import copy
# Fingerprint of the settings
import hashlib
# The policy file is JSON
import json
# Locates the policy file next to this code
from pathlib import Path

# The default policy file
DEFAULT_PATH = Path(__file__).with_name("policy_v1.json")
# Settings that are probabilities and so must be between 0 and 1
PROBABILITIES = [
    ("measured", "bounce_rate"), ("measured", "open_rate_of_delivered"), ("measured", "click_rate_of_opened"),
    ("measured", "unsubscribe_rate_of_delivered"), ("measured", "refund_rate_of_purchases"),
    ("organic", "floor_probability"), ("organic", "max_probability"), ("message", "extra_purchase_probability"),
]


def validate(policy: dict) -> None:
    """Refuse a policy with impossible values."""
    for section, name in PROBABILITIES:
        value = policy[section][name]
        if not 0 <= value <= 1:
            raise ValueError(f"{section}.{name} must be between 0 and 1, not {value}")
    # Multipliers cannot be negative
    for name, value in policy["message"].items():
        if name != "note" and value < 0:
            raise ValueError(f"message.{name} cannot be negative")
    timing = policy["timing"]
    # Refunds happen after the purchase and before maturity, otherwise the final result would still change
    if timing["purchase_window_days"] + timing["refund_delay_days_max"] > timing["maturity_days"]:
        raise ValueError("the last possible refund must fall within the maturity window")
    if timing["refund_delay_days_min"] > timing["refund_delay_days_max"]:
        raise ValueError("refund delay minimum is above the maximum")


def config_hash(policy: dict) -> str:
    # SHA-256 of the settings in a fixed order: two runs with the same hash used the same rules
    return hashlib.sha256(json.dumps(policy, sort_keys=True).encode()).hexdigest()


def load_policy(variant: str | None = None, path: Path = DEFAULT_PATH) -> dict:
    """The policy, optionally with one of the named sensitivity changes applied."""
    policy = json.loads(Path(path).read_text(encoding="utf-8"))
    if variant:
        changes = policy["sensitivity"].get(variant)
        if not isinstance(changes, dict):
            raise ValueError(f"unknown sensitivity variant: {variant}")
        policy = copy.deepcopy(policy)
        # Each change is written as "section.setting"
        for key, value in changes.items():
            section, name = key.split(".")
            policy[section][name] = value
        # The version name records that this is not the standard policy
        policy["version"] = f"{policy['version']}+{variant}"
    validate(policy)
    return policy
