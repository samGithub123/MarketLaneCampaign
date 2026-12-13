"""The one place that decides whether a customer may be contacted.

Simulation, approval and live sending must all call eligibility(). Phase 3 adds the rules
(consent, suppression, open tickets, frequency cap, quiet hours, offer, stock, budget).
Until then it refuses everyone, so nothing can be sent by accident.
"""
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Eligibility:
    allowed: bool
    reasons: tuple[str, ...]  # why the customer is excluded; empty when allowed


def eligibility(customer_id: str, channel: str, at: datetime) -> Eligibility:
    return Eligibility(allowed=False, reasons=("RULES_NOT_IMPLEMENTED",))
