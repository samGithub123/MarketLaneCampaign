"""Customer segmentation. Step 5: describe and name each saved group.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.analytics.profiling
"""
# Writes the CSV file
import csv
# Path handles file locations
from pathlib import Path

# pandas holds the data as tables
import pandas as pd

# The Markdown table helper from step 2
from app.modules.analytics.choose_k import markdown
# The grouping columns from step 1
from app.modules.analytics.clustering import MODEL_COLUMNS
# Who may be contacted (step 3)
from app.modules.analytics.group_sizes import load_eligible
# The shared database connection
from app.db.session import engine

# The saved run these names were written for (step 4). Names do not carry over to another run.
NAMED_RUN = "run_046760e57cad"
# The project folder
ROOT = Path(__file__).resolve().parents[5]
# The two files written by this step
REPORT = ROOT / "evidence" / "cluster_profiles.md"
CSV_FILE = ROOT / "evidence" / "cluster_profiles.csv"

# Written by hand from the averages. The hypotheses are ideas to test, not findings.
PROFILES = {
    1: {
        "name": "Engaged regulars",
        "profile": "Order often and recently, add to cart in the app more than any other group, "
                   "and hold the largest share of kept value.",
        "hypothesis": "A message about new items in the customer's top category, with no discount, raises "
                      "retained contribution per customer compared with no message.",
        "caution": "They may buy anyway, so a discount could lose money. Highest average of open tickets: "
                   "check service status first.",
    },
    4: {
        "name": "Quiet-app regulars",
        "profile": "Order often and recently but rarely add to cart in the app.",
        "hypothesis": "A replenishment reminder for the customer's top category raises retained contribution "
                      "per customer compared with no message.",
        "caution": "Low app use does not prove they prefer email: use only a channel they opted in to.",
    },
    3: {
        "name": "Lapsed buyers",
        "profile": "Bought regularly in the past, but have typically been away for more than four months.",
        "hypothesis": "A time-limited win-back offer raises the share who make a retained purchase, without "
                      "lowering retained contribution per customer, compared with no message.",
        "caution": "Some may have left after a bad experience: exclude unresolved tickets.",
    },
    0: {
        "name": "Newer light buyers",
        "profile": "Registered more recently than the regulars and have bought only a little.",
        "hypothesis": "An offer with a minimum basket for the next order raises retained contribution per "
                      "customer compared with no message.",
        "caution": "Discount cost can exceed the gain on small baskets.",
    },
    2: {
        "name": "Browsers yet to buy",
        "profile": "Visit the app but have almost never completed an order.",
        "hypothesis": "A first-order message raises the share who make a retained purchase. "
                      "Not tested now: the group is too small.",
        "caution": "About 21 customers per arm, so no A/B test. Do not roll out on a guess.",
    },
}


def load_groups() -> pd.DataFrame:
    """One row per customer: saved group, confidence and features."""
    sql = f"""
        SELECT a.cluster_id, a.distance_to_centre, a.confidence, f.*
        FROM segments.assignments a
        JOIN features.customer_features_v1 f USING (customer_id)
        WHERE a.cluster_run_id = '{NAMED_RUN}'
        ORDER BY customer_id
    """
    groups = pd.read_sql(sql, engine)
    # Stop with a clear message instead of writing an empty report
    if groups.empty:
        raise SystemExit(f"Run {NAMED_RUN} is not saved. Run save_clusters first (step 4).")
    return groups


def common(values: pd.Series) -> str:
    """The most frequent value and its share, ignoring blanks."""
    shares = values.dropna().value_counts(normalize=True)
    return f"{shares.index[0]} ({shares.iloc[0]:.0%})"


def profile_rows(groups: pd.DataFrame) -> list[dict]:
    """One summary per group, largest group first."""
    # Who may be contacted, per channel
    eligible = load_eligible()
    # Total money kept across all customers
    total_value = groups["kept_value_inr"].sum()
    rows = []
    for cluster_id, text in PROFILES.items():
        # The customers in this group
        members = groups[groups["cluster_id"] == cluster_id]
        # Eligible members per channel
        reach = eligible[eligible["customer_id"].isin(members["customer_id"])]["channel"].value_counts()
        rows.append({
            "cluster_id": cluster_id,
            "size": len(members),
            "value_share": f"{members['kept_value_inr'].sum() / total_value:.1%}",
            # Median = the middle customer, less affected by extremes than the average
            "days_away": members["days_since_last_order"].median(),
            "orders_90d": round(members["orders_90d"].mean(), 1),
            "cart_adds": round(members["cart_adds_90d"].mean(), 1),
            "tickets": round(members["tickets_total"].mean(), 1),
            "registered_days": round(members["days_since_registered"].mean()),
            "category": common(members["top_category"]),
            "language": common(members["preferred_language"]),
            "email": int(reach.get("EMAIL", 0)),
            "push": int(reach.get("PUSH", 0)),
            "confidence": round(members["confidence"].astype(float).mean(), 2),
            # The three customers closest to the group centre (synthetic IDs)
            "examples": members.nsmallest(3, "distance_to_centre"),
            **text,
        })
    return rows


def build_report(groups: pd.DataFrame, rows: list[dict]) -> str:
    # Average of each grouping column: per group and for everyone
    averages = groups.groupby("cluster_id")[MODEL_COLUMNS].mean().T.round(1)
    averages.columns = [PROFILES[c]["name"] for c in averages.columns]
    averages.insert(0, "All customers", groups[MODEL_COLUMNS].mean().round(1))
    averages.insert(0, "measure", averages.index)
    # Title, notes and the comparison table
    out = ["# Customer groups", "",
           f"Run `{NAMED_RUN}` (k-means, k = 5). Data before 1 January 2026 only.", "",
           "**The hypotheses are ideas to test, not facts.** Groups overlap: many customers sit near a "
           "border (see confidence). Category and language are similar in every group, so they "
           "do not separate the groups.", "",
           "## What sets the groups apart", "", markdown(averages), ""]
    # One section per group
    for r in rows:
        examples = r["examples"][["customer_id", "orders_24m", "days_since_last_order",
                                  "kept_value_inr", "cart_adds_90d", "tickets_total"]]
        out += [f"## {r['name']} (group {r['cluster_id']})", "",
                r["profile"], "",
                f"- Customers: {r['size']}; share of kept value: {r['value_share']}",
                f"- Days since last order (middle customer): {r['days_away']:.0f}",
                f"- Days registered (average): {r['registered_days']}",
                f"- Most common top category: {r['category']}; language: {r['language']}",
                f"- Eligible: email {r['email']}, push {r['push']}",
                f"- Average confidence: {r['confidence']}",
                f"- **Hypothesis:** {r['hypothesis']}",
                f"- **Caution:** {r['caution']}", "",
                "Typical customers:", "", markdown(examples), ""]
    # What happens to customers who do not fit neatly
    out += ["## New, sparse and borderline customers", "",
            "- **No orders:** still grouped, using app and ticket data; days since last order counts as 730.",
            "- **Registered on or after the cutoff:** no group. Leave them out of tests until a later run.",
            "- **Near a border (low confidence):** keep the assigned group, and do not describe it as certain.", ""]
    return "\n".join(out)


def write_csv(rows: list[dict], path: Path) -> None:
    """The columns of reference/templates/cluster_profiles.csv."""
    columns = ["cluster_version", "cluster_id", "size", "name", "feature_profile",
               "external_business_profile", "eligibility_count", "campaign_hypothesis", "evidence_reference"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        # Header line
        writer.writeheader()
        for r in rows:
            writer.writerow({
                "cluster_version": NAMED_RUN,
                "cluster_id": r["cluster_id"],
                "size": r["size"],
                "name": r["name"],
                # The measured behaviour
                "feature_profile": f"orders_90d={r['orders_90d']}; cart_adds_90d={r['cart_adds']}; "
                                   f"tickets={r['tickets']}; median_days_since_order={r['days_away']:.0f}",
                # The description in business words
                "external_business_profile": r["profile"],
                "eligibility_count": f"email={r['email']}; push={r['push']}",
                "campaign_hypothesis": r["hypothesis"],
                "evidence_reference": "evidence/cluster_profiles.md",
            })


if __name__ == "__main__":
    # Load, summarise, write both files
    groups = load_groups()
    rows = profile_rows(groups)
    REPORT.write_text(build_report(groups, rows), encoding="utf-8")
    write_csv(rows, CSV_FILE)
    # Short summary on screen
    for r in rows:
        print(f"group {r['cluster_id']}  {r['size']:>5}  {r['value_share']:>6}  {r['name']}")
    print(f"written {REPORT}")
    print(f"written {CSV_FILE}")
