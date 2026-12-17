"""Model inputs must cover every customer, with no blanks and one common scale."""
# The code being tested
from app.modules.analytics import clustering


# Test 1: nobody is lost and nothing is blank
def test_inputs_cover_every_customer_without_blanks():
    # Load the raw features
    features = clustering.load_features()
    # Prepare the model inputs
    inputs = clustering.prepare(features)
    # Both tables must have all 5,200 customers
    assert len(inputs) == len(features) == 5200
    # No cell anywhere may be blank
    assert not inputs.isna().any().any()


# Test 2: every column is on the same scale
def test_inputs_are_on_one_scale():
    # Load and prepare in one step
    inputs = clustering.prepare(clustering.load_features())
    # Every column average is 0 (allowing tiny rounding)
    assert inputs.mean().abs().max() < 1e-6
    # Every column spread is 1
    assert (inputs.std(ddof=0) - 1).abs().max() < 1e-6


# Test 3: never-ordered customers count as the least recent
def test_never_ordered_customers_look_least_recent():
    # Load the raw features
    features = clustering.load_features()
    # Prepare the model inputs
    inputs = clustering.prepare(features)
    # True for each customer who never ordered
    never = features["days_since_last_order"].isna()
    # Their smallest value is still above the largest value of everyone else
    assert inputs.loc[never, "days_since_last_order"].min() > inputs.loc[~never, "days_since_last_order"].max()
