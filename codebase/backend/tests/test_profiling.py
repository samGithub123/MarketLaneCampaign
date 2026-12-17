"""Every saved group needs a name, a hypothesis and a row in the export."""
# Reads the CSV file back
import csv

# The code being tested
from app.modules.analytics import profiling


def test_every_saved_group_is_named_and_counted():
    # Load the saved groups and summarise them
    groups = profiling.load_groups()
    rows = profiling.profile_rows(groups)
    # The named groups are exactly the saved ones
    assert set(groups["cluster_id"]) == {r["cluster_id"] for r in rows}
    # Nobody is left out
    assert sum(r["size"] for r in rows) == 5200
    # Each has a name and a hypothesis
    assert all(r["name"] and r["hypothesis"] for r in rows)


def test_export_matches_the_template(tmp_path):
    # Write the CSV to a temporary folder
    path = tmp_path / "profiles.csv"
    profiling.write_csv(profiling.profile_rows(profiling.load_groups()), path)
    # Compare its header with the supplied template
    template = profiling.ROOT / "reference" / "templates" / "cluster_profiles.csv"
    with path.open(encoding="utf-8") as made, template.open(encoding="utf-8-sig") as wanted:
        assert next(csv.reader(made)) == next(csv.reader(wanted))
