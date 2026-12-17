"""Grouping must cover everyone and give the same result on a rerun."""
# The code being tested
from app.modules.analytics import choose_k, clustering


def test_same_seed_gives_same_groups():
    # Prepare the inputs once
    inputs = clustering.prepare(clustering.load_features())
    # Group twice with the same seed
    first = choose_k.fit(inputs, 4, choose_k.MAIN_SEED).labels_
    second = choose_k.fit(inputs, 4, choose_k.MAIN_SEED).labels_
    # Every customer lands in the same group
    assert (first == second).all()


def test_every_customer_is_in_one_group():
    # Load and prepare
    features = clustering.load_features()
    inputs = clustering.prepare(features)
    # Group sizes must add up to all customers
    averages = choose_k.group_averages(features, inputs, 4)
    assert averages["customers"].sum() == len(features)
    # Four groups were asked for
    assert len(averages) == 4
