"""The one place that decides whether a customer may be contacted.

Simulation, approval and live sending must all call eligibility(). Phase 3 adds the rules
(consent, suppression, open tickets, frequency cap, quiet hours, offer, stock, budget).
Until then it refuses everyone, so nothing can be sent by accident.
"""
# dataclass writes the boilerplate for a small record type
from dataclasses import dataclass
# Date and time type
from datetime import datetime


# frozen=True: the answer cannot be changed after it is made
@dataclass(frozen=True)
# The answer to "may we contact this customer?"
class Eligibility:
    # Yes or no
    allowed: bool
    reasons: tuple[str, ...]  # why the customer is excluded; empty when allowed


# Decide for one customer, channel and moment
def eligibility(customer_id: str, channel: str, at: datetime) -> Eligibility:
    # Placeholder: always refuse until the Phase 3 rules exist
    return Eligibility(allowed=False, reasons=("RULES_NOT_IMPLEMENTED",))
