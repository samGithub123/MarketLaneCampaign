"""Customer segmentation. Step 3: how many customers in each group could be tested.

This is a planning count only. The real contact rules (frequency cap, quiet hours, offer, stock,
budget) are added in Phase 3, in eligibility().

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.analytics.group_sizes
"""
# Square root, for the detectable-difference estimate
from math import sqrt
# Path handles file locations
from pathlib import Path

# pandas holds the results as tables
import pandas as pd

# Step 2: the grouping and the Markdown table helper
from app.modules.analytics.choose_k import MAIN_SEED, fit, markdown
# Step 1: load the features and turn them into model inputs
from app.modules.analytics.clustering import load_features, prepare
# The shared database connection
from app.db.session import engine

# The group count chosen in step 2
FINAL_K = 5
# Planned share of eligible customers in each tested arm (A, B and control)
ARM_SHARE = 0.20
# Planning rule: fewer than this per arm is too small to test
MIN_PER_ARM = 100
# Assumed share who buy within 7 days without a message (not measured)
BASELINE_RATE = 0.15
# The report written by this step
OUTPUT = Path(__file__).resolve().parents[5] / "evidence" / "group_sizes.md"

# One row per customer and channel that may be contacted at the experiment start
ELIGIBLE_SQL = """
    SELECT c.customer_id, c.channel
    FROM source.channel_consents c
    WHERE c.status = 'OPTED_IN'
      AND c.effective_at::timestamp <= audit.experiment_start()
      AND NOT EXISTS (                       -- not blocked on this channel
          SELECT 1 FROM source.suppression_list s
          WHERE s.customer_id = c.customer_id
            AND s.channel IN (c.channel, 'ALL')
            AND s.effective_at::timestamp <= audit.experiment_start())
      AND NOT EXISTS (                       -- no unresolved support ticket
          SELECT 1 FROM features.v_support_tickets t
          WHERE t.customer_id = c.customer_id AND t.resolved_at IS NULL)
"""


def load_eligible() -> pd.DataFrame:
    # Run the query above
    return pd.read_sql(ELIGIBLE_SQL, engine)


def detectable_difference(per_arm: int) -> float:
    """Smallest purchase-rate gap (in points) a test this size would usually find.

    Standard two-group estimate: 95% confidence, 80% power, one comparison.
    """
    # No customers means nothing can be detected
    if per_arm == 0:
        return float("nan")
    # 2.8 = 1.96 (confidence) + 0.84 (power)
    return round(100 * 2.8 * sqrt(2 * BASELINE_RATE * (1 - BASELINE_RATE) / per_arm), 1)


def count_groups() -> pd.DataFrame:
    """One row per group and channel."""
    # Recreate the chosen grouping
    features = load_features()
    groups = pd.Series(fit(prepare(features), FINAL_K, MAIN_SEED).labels_, index=features.index)
    # Who may be contacted, per channel
    eligible = load_eligible()
    # Collect one row per group and channel
    rows = []
    for group in range(FINAL_K):
        # The customer IDs in this group
        members = groups.index[groups == group]
        for channel in ["EMAIL", "PUSH"]:
            # Members who are eligible on this channel
            count = int(eligible.loc[eligible["channel"] == channel, "customer_id"].isin(members).sum())
            # Customers in one arm, rounded down
            per_arm = int(count * ARM_SHARE)
            rows.append({
                "group": group,
                "channel": channel,
                "customers": len(members),
                "eligible": count,
                "per_arm": per_arm,
                "detectable_points": detectable_difference(per_arm),
                "testable": "yes" if per_arm >= MIN_PER_ARM else "NO",
            })
    return pd.DataFrame(rows)


def build_report() -> str:
    # Title, rules used and how to read the table
    return "\n".join([
        "# Testable customers per group", "",
        f"k = {FINAL_K}, seed {MAIN_SEED}. Eligible = latest consent `OPTED_IN` for that channel, "
        "not suppressed by the experiment start, and no support ticket unresolved at the cutoff.", "",
        f"Arms: {ARM_SHARE:.0%} variant A, {ARM_SHARE:.0%} variant B, {ARM_SHARE:.0%} control, "
        f"40% rollout pool. A group is testable with at least {MIN_PER_ARM} customers per arm.", "",
        "`detectable_points`: the smallest difference in purchase rate, in percentage points, that "
        f"one A-versus-control comparison would usually find (assumed baseline {BASELINE_RATE:.0%}, "
        "95% confidence, 80% power). Correcting for several comparisons makes it larger.", "",
        markdown(count_groups()), "",
    ])


if __name__ == "__main__":
    # Build the report, save it, and show it
    report = build_report()
    OUTPUT.write_text(report, encoding="utf-8")
    print(report)
    print(f"written {OUTPUT}")
