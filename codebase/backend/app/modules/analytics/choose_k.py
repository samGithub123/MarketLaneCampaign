"""Customer segmentation. Step 2: compare group counts (k) before choosing one.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.analytics.choose_k
"""
# Path handles file locations
from pathlib import Path

# pandas holds the results as tables
import pandas as pd
# KMeans is the grouping method
from sklearn.cluster import KMeans
# Two quality scores, and a score for how much two groupings agree
from sklearn.metrics import adjusted_rand_score, davies_bouldin_score, silhouette_score

# Step 1: load the features and turn them into model inputs
from app.modules.analytics.clustering import MODEL_COLUMNS, load_features, prepare

# Group counts to try: 3, 4, 5, 6 and 7
K_VALUES = range(3, 8)
# Random starting points to rerun with
SEEDS = [11, 22, 33, 44, 55]
# The seed used for the grouping we keep
MAIN_SEED = 42
# The report written by this step
OUTPUT = Path(__file__).resolve().parents[5] / "evidence" / "k_comparison.md"

# The choice made from the tables, and why; written into the report
DECISION = """## Decision: k = 5

- **Algorithm:** k-means. The inputs are 8 numeric columns on one scale, and a group's averages are easy to explain. Other algorithms were not compared.
- **Why not 3:** it separates best, but mostly splits customers into active, quiet and non-buyers.
- **Why not 4:** good customers who stopped buying are mixed with light buyers.
- **Why 5:** stable on rerun and when 20% of customers are left out, and each group suggests a different campaign.
- **Why not 7:** unstable.
- **Limit:** separation is low for every k, so these are segments of a continuous spread, not distinct clusters.

## Columns used and left out

- **Used:** days since last order, orders in 24 months and 90 days, kept value, categories bought, sessions and cart adds in 90 days, support tickets.
- **Left out of grouping, used to describe:** category, preferences, language, budget band, registration age.
- **Left out:** ordered value (repeats kept value); past clicks (about 5% ever clicked); average rating (often blank); open tickets (used for eligibility).
- **Blanks:** only days since last order, set to 730 for customers who never ordered.
"""


def fit(inputs: pd.DataFrame, k: int, seed: int) -> KMeans:
    # n_init=10: try 10 starting positions and keep the tightest result
    return KMeans(n_clusters=k, random_state=seed, n_init=10).fit(inputs)


def compare(inputs: pd.DataFrame) -> pd.DataFrame:
    """One row of scores for each group count."""
    # Collect one dictionary per k
    rows = []
    for k in K_VALUES:
        # The grouping the other runs are compared with
        main = fit(inputs, k, MAIN_SEED).labels_
        # Agreement when only the random seed changes (1.0 = identical groups)
        seed_scores = [adjusted_rand_score(main, fit(inputs, k, seed).labels_) for seed in SEEDS]
        # Agreement when 20% of customers are left out
        sample_scores = []
        for seed in SEEDS:
            # Pick 80% of customers at random
            sample = inputs.sample(frac=0.8, random_state=seed)
            # Learn groups from the sample, then assign every customer to them
            labels = fit(sample, k, MAIN_SEED).predict(inputs)
            # Compare with the grouping learned from everyone
            sample_scores.append(adjusted_rand_score(main, labels))
        # Customers in each group
        sizes = pd.Series(main).value_counts()
        rows.append({
            "k": k,
            # Higher is better: groups are compact and apart (-1 to 1)
            "silhouette": round(silhouette_score(inputs, main), 3),
            # Lower is better: groups overlap less
            "davies_bouldin": round(davies_bouldin_score(inputs, main), 3),
            # Report the worst run, not the average
            "seed_stability": round(min(seed_scores), 3),
            "sample_stability": round(min(sample_scores), 3),
            "smallest_group": int(sizes.min()),
            "largest_group": int(sizes.max()),
        })
    return pd.DataFrame(rows)


def group_averages(features: pd.DataFrame, inputs: pd.DataFrame, k: int) -> pd.DataFrame:
    """Average of each grouping column per group, in real units (not scaled)."""
    # Group number for every customer
    labels = fit(inputs, k, MAIN_SEED).labels_
    # Real values, averaged per group
    table = features[MODEL_COLUMNS].astype(float).groupby(labels).mean().round(1)
    # Put the group size first
    table.insert(0, "customers", pd.Series(labels).value_counts().sort_index().values)
    # Name the group number column
    table.index.name = "group"
    return table.reset_index()


def markdown(table: pd.DataFrame) -> str:
    """A pandas table as Markdown text."""
    # Header line and separator line
    lines = ["| " + " | ".join(map(str, table.columns)) + " |", "|" + "---|" * len(table.columns)]
    # One line per row; column by column so whole numbers stay whole
    for row in zip(*(table[c].tolist() for c in table.columns)):
        lines.append("| " + " | ".join(map(str, row)) + " |")
    return "\n".join(lines)


def build_report() -> str:
    # Raw values, for the averages
    features = load_features()
    # Scaled values, for grouping
    inputs = prepare(features)
    # Title and how to read the scores
    out = ["# Choosing the number of customer groups", "",
           "Method: k-means on the 8 scaled columns from step 1. Main seed 42; reruns use seeds "
           + ", ".join(map(str, SEEDS)) + ".", "",
           "Silhouette: higher is better. Davies-Bouldin: lower is better. Stability: 1.0 means the "
           "same groups again (worst of 5 runs).", "",
           "## Scores", "", markdown(compare(inputs)), "",
           "## Group averages for each k", "",
           "Blank days_since_last_order (never ordered) is left out of that average.", ""]
    # A profile table per k, to judge whether the groups are useful
    for k in K_VALUES:
        out += [f"### k = {k}", "", markdown(group_averages(features, inputs, k)), ""]
    # Finish with the decision and its reasons
    out.append(DECISION)
    return "\n".join(out)


if __name__ == "__main__":
    # Build the report, save it, and show it
    report = build_report()
    OUTPUT.write_text(report, encoding="utf-8")
    print(report)
    print(f"written {OUTPUT}")
