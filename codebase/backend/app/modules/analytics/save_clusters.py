"""Customer segmentation. Step 4: save each customer's group in the database.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.analytics.save_clusters
"""
# Makes a fingerprint of the inputs
import hashlib
# Turns the settings into text for the database
import json

# NumPy: maths on whole columns
import numpy as np
# The grouping library, for its version number
import sklearn
# text() marks a string as SQL
from sqlalchemy import text

# Step 2: the grouping
from app.modules.analytics.choose_k import MAIN_SEED, fit
# Step 1: the features and their preparation
from app.modules.analytics.clustering import MODEL_COLUMNS, NEVER_ORDERED_DAYS, load_features, prepare
# Step 3: the chosen group count
from app.modules.analytics.group_sizes import FINAL_K
# The shared database connection
from app.db.session import engine

# Change this when the grouping method changes
MODEL_VERSION = "kmeans_v1"


def build_run() -> tuple[dict, list[dict]]:
    """Work out the run record and one row per customer (nothing is saved here)."""
    # Load the features and prepare the inputs
    features = load_features()
    inputs = prepare(features)
    # Group the customers
    model = fit(inputs, FINAL_K, MAIN_SEED)
    # Distance from each customer to every group centre
    distances = model.transform(inputs)
    # Each row sorted, so the first is the nearest centre and the second is the next one
    nearest = np.sort(distances, axis=1)
    # 0 = equally close to two groups, near 1 = clearly in one
    confidence = 1 - nearest[:, 0] / nearest[:, 1]
    # Everything needed to repeat the run
    parameters = {
        "algorithm": "k-means",
        "n_init": 10,
        "columns": MODEL_COLUMNS,
        "never_ordered_days": NEVER_ORDERED_DAYS,
        "transform": "log1p then standard scaling",
        "scikit_learn": sklearn.__version__,
    }
    # The feature version is stored in the feature table itself
    feature_version = str(features["feature_version"].iloc[0])
    # Text describing the settings and every input value
    fingerprint = json.dumps([MODEL_VERSION, feature_version, FINAL_K, MAIN_SEED, parameters],
                             sort_keys=True) + inputs.round(6).to_csv()
    # Same inputs and settings give the same ID, so a rerun is recognised
    run_id = "run_" + hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()[:12]
    run = {"cluster_run_id": run_id, "cluster_model_version": MODEL_VERSION,
           "feature_version": feature_version, "k": FINAL_K, "seed": MAIN_SEED,
           "parameters": json.dumps(parameters), "customers": len(inputs)}
    # One row for every customer
    rows = [{"cluster_run_id": run_id, "customer_id": customer_id, "cluster_id": int(label),
             "distance_to_centre": round(float(distance), 4), "confidence": round(float(sure), 4)}
            for customer_id, label, distance, sure
            in zip(inputs.index, model.labels_, nearest[:, 0], confidence)]
    return run, rows


def save_run(conn) -> tuple[str, bool]:
    """Save the run unless it is already saved. Returns (run ID, True if newly saved)."""
    run, rows = build_run()
    # Look for a run with the same ID
    found = conn.execute(text("SELECT 1 FROM segments.cluster_runs WHERE cluster_run_id = :cluster_run_id"),
                         run).first()
    # Already there: add nothing
    if found:
        return run["cluster_run_id"], False
    # Save the run record first, because the customer rows point to it
    conn.execute(text(
        "INSERT INTO segments.cluster_runs "
        "(cluster_run_id, cluster_model_version, feature_version, k, seed, parameters, customers) "
        "VALUES (:cluster_run_id, :cluster_model_version, :feature_version, :k, :seed, "
        "CAST(:parameters AS jsonb), :customers)"), run)
    # Then save all customer rows
    conn.execute(text(
        "INSERT INTO segments.assignments "
        "(cluster_run_id, customer_id, cluster_id, distance_to_centre, confidence) "
        "VALUES (:cluster_run_id, :customer_id, :cluster_id, :distance_to_centre, :confidence)"), rows)
    return run["cluster_run_id"], True


if __name__ == "__main__":
    # One transaction: everything is saved, or nothing is
    with engine.begin() as conn:
        run_id, is_new = save_run(conn)
        # Count the saved customers per group
        counts = conn.execute(text(
            "SELECT cluster_id, count(*), round(avg(confidence), 2) FROM segments.assignments "
            "WHERE cluster_run_id = :run GROUP BY cluster_id ORDER BY cluster_id"), {"run": run_id}).all()
    print("run:", run_id, "(saved now)" if is_new else "(already saved, nothing added)")
    print("group  customers  average confidence")
    for group, customers, confidence in counts:
        print(f"{group:>5}  {customers:>9}  {confidence}")
