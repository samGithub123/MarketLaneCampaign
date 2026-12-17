"""Customer segmentation. Step 1: turn the feature table into model inputs.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.analytics.clustering
"""
# NumPy: fast maths on whole columns (used for the log step)
import numpy as np
# pandas: holds the data as a table (DataFrame)
import pandas as pd
# StandardScaler: rescales columns to average 0 and equal spread
from sklearn.preprocessing import StandardScaler

# The shared database connection
from app.db.session import engine

# The Phase 1 table with one row per customer
FEATURE_TABLE = "features.customer_features_v1"

# The columns customers are grouped on. Everything else is only used to describe groups.
MODEL_COLUMNS = [
    # Days since the latest order (higher = away longer)
    "days_since_last_order",
    # Orders in the last 24 months
    "orders_24m",
    # Orders in the last 90 days
    "orders_90d",
    # Money from delivered orders, in rupees
    "kept_value_inr",
    # How many product categories the customer bought from
    "categories_bought",
    # App visits in the last 90 days
    "sessions_90d",
    # Add-to-cart actions in the last 90 days
    "cart_adds_90d",
    # Support tickets raised in total
    "tickets_total",
]

# A customer who never ordered counts as "longer ago than anyone who did".
NEVER_ORDERED_DAYS = 730


# Read the whole feature table from the database
def load_features() -> pd.DataFrame:
    # Build the query text; sorting keeps the row order the same on every run
    sql = f"SELECT * FROM {FEATURE_TABLE} ORDER BY customer_id"  # fixed order: reproducible
    # Run the query; customer_id becomes the row label
    return pd.read_sql(sql, engine, index_col="customer_id")


# Turn raw features into the numbers the grouping method will use
def prepare(features: pd.DataFrame) -> pd.DataFrame:
    """One row per customer, no blanks, all columns on the same scale."""
    # Keep only the grouping columns, as decimal numbers
    inputs = features[MODEL_COLUMNS].astype(float)
    # Replace the blank "days since last order" of never-ordered customers
    inputs["days_since_last_order"] = inputs["days_since_last_order"].fillna(NEVER_ORDERED_DAYS)
    # log(1 + value) for every column
    inputs = np.log1p(inputs)  # stops a few very large values from dominating
    # Subtract each column's average and divide by its spread
    scaled = StandardScaler().fit_transform(inputs)
    # The scaler returns bare numbers, so put customer IDs and column names back
    return pd.DataFrame(scaled, index=features.index, columns=MODEL_COLUMNS)


# True only when this file is run directly, not when it is imported
if __name__ == "__main__":
    # Load the raw features
    features = load_features()
    # Turn them into model inputs
    inputs = prepare(features)
    # Print how many customers there are
    print("customers:", len(inputs))
    # Print how many columns are used
    print("columns:  ", len(inputs.columns))
    # Count blank cells (first per column, then overall); expected 0
    print("blanks:   ", int(inputs.isna().sum().sum()))
    # Count customers who never ordered
    print("never ordered:", int(features["days_since_last_order"].isna().sum()))
    # Print an empty line
    print()
    # Print average, spread, smallest and largest of each column (.T swaps rows and columns)
    print(inputs.agg(["mean", "std", "min", "max"]).T.round(2))
