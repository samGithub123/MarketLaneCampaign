"""Check the policy's 'measured' numbers against the database and write evidence/simulation_policy.md.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.simulation.calibrate
"""
# Path handles file locations
from pathlib import Path

# text() marks a string as SQL
from sqlalchemy import text

# The shared database connection
from app.db.session import engine
# The policy loader (importing app.modules.simulation first makes the package findable)
from marketlane_sim.policy import config_hash, load_policy

# The project's evidence folder
EVIDENCE = Path(__file__).resolve().parents[5] / "evidence"
# How far a written number may differ from the measured one (rounding only)
TOLERANCE = 0.0005


def measured_rates(conn) -> dict:
    """The rates as they are in the historical data right now."""
    one = lambda sql: conn.execute(text(sql)).scalar_one()
    attempts = one("SELECT count(*) FROM source.campaign_deliveries")
    bounced = one("SELECT count(*) FROM source.campaign_deliveries WHERE provider_status = 'BOUNCED'")
    events = dict(conn.execute(text("SELECT event_type, count(*) FROM source.response_events GROUP BY event_type")).all())
    delivered = attempts - bounced
    return {
        "bounce_rate": bounced / attempts,
        "open_rate_of_delivered": events["OPENED"] / delivered,
        "click_rate_of_opened": events["CLICKED"] / events["OPENED"],
        "unsubscribe_rate_of_delivered": events["UNSUBSCRIBED"] / delivered,
        "refund_rate_of_purchases": events["REFUNDED"] / events["PURCHASED"],
        # The middle basket value of campaign orders
        "typical_basket_inr": float(one("SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY list_value_inr) FROM source.marketing_orders")),
    }


def compare(policy: dict, found: dict) -> list[str]:
    """Names of policy numbers that no longer match the data."""
    wrong = []
    for name, value in found.items():
        # Money is rounded to the rupee, rates to 4 decimals
        allowed = 1.0 if name.endswith("_inr") else TOLERANCE
        if abs(policy["measured"][name] - value) > allowed:
            wrong.append(name)
    return wrong


def report(policy: dict, found: dict) -> str:
    lines = [f"# Simulation policy `{policy['version']}`", "",
             f"Config hash: `{config_hash(policy)}`", "", policy["about"], "",
             "## Measured from history (checked against the database)", "",
             "| Setting | Policy | Database now |", "|---|---|---|"]
    lines += [f"| {name} | {policy['measured'][name]} | {round(value, 4)} |" for name, value in found.items()]
    for title, section in (("Organic purchases (no message)", "organic"), ("Message effects (assumed)", "message"), ("Timing", "timing")):
        lines += ["", f"## {title}", "", policy[section]["note"], "", "| Setting | Value |", "|---|---|"]
        lines += [f"| {name} | {value} |" for name, value in policy[section].items() if name != "note"]
    lines += ["", "## Sensitivity variants", "", policy["sensitivity"]["note"], ""]
    lines += [f"- `{name}`: {changes}" for name, changes in policy["sensitivity"].items() if name != "note"]
    lines += ["", "## Model, in words", "",
              "1. Every customer, in every arm, can buy without any message (the organic chance), inside the 7-day window.",
              "2. Only A and B customers are sent a message. It bounces at the measured rate; otherwise it may be opened, clicked or unsubscribed from.",
              "3. An opened message adds a small extra chance of a purchase, scaled by how well it fits the customer and reduced by recent contact and open support tickets.",
              "4. A purchase may later be refunded. Contribution counts list value, discount, refund, product cost, recovered cost, fulfilment, return handling and contact cost.",
              "", "## Limitations", ""]
    lines += [f"- {item}" for item in policy["limitations"]]
    return "\n".join(lines) + "\n"


def main() -> None:
    policy = load_policy()
    with engine.connect() as conn:
        found = measured_rates(conn)
    wrong = compare(policy, found)
    # Stop rather than publish a policy that disagrees with the data
    if wrong:
        raise SystemExit(f"policy does not match the database for: {', '.join(wrong)}")
    (EVIDENCE / "simulation_policy.md").write_text(report(policy, found), encoding="utf-8")
    print(f"policy matches the database; written evidence/simulation_policy.md ({policy['version']})")


if __name__ == "__main__":
    main()
