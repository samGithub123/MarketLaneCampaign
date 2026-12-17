"""Run the audit queries and write evidence/data_audit.md (read-only on the database).

Usage (from the MarketLaneCampaign folder):
    codebase\\backend\\.venv\\Scripts\\python database\\audit\\build_report.py
"""
# Reads the dataset manifest (JSON)
import json
# Module search path and exit
import sys
# Handles file locations
from pathlib import Path

# The PostgreSQL driver
import psycopg

# The folder holding this script
AUDIT_DIR = Path(__file__).resolve().parent
# The project folder, two levels up
ROOT = AUDIT_DIR.parents[1]
# Let Python find apply_migrations.py
sys.path.insert(0, str(ROOT / "database"))
# Do not create __pycache__ folders
sys.dont_write_bytecode = True

# Reuse the same way of finding the database address
from apply_migrations import database_url  # noqa: E402

# The report to write
OUTPUT = ROOT / "evidence" / "data_audit.md"
# Expected row counts supplied with the data
MANIFEST = ROOT / "reference" / "data" / "dataset_manifest.json"

# Plain description of what one row means, for each table
GRAIN = {
    "app_sessions": "one export row (the same session can appear twice)",
    "campaign_deliveries": "one attempt to send one message to one customer",
    "campaign_policies": "one rule setting",
    "channel_consents": "latest consent of one customer for one channel",
    "customer_feedback": "one feedback submission for an order",
    "customer_preferences": "declared preferences of one customer",
    "customers": "one registered customer",
    "deliveries": "one shipment record for an order",
    "documents": "one policy document",
    "marketing_campaigns": "one historical campaign",
    "marketing_orders": "one purchase made after a campaign contact",
    "message_variants": "one version of a campaign message",
    "metadata": "one dataset setting",
    "offer_catalog": "one offer",
    "order_items": "one product line within an order",
    "orders": "one order",
    "product_economics": "cost assumptions for one product",
    "product_inventory": "stock snapshot for one product",
    "products": "one product (SKU)",
    "response_events": "one event on a sent message (several per message)",
    "service_outreach": "one service contact (not marketing permission)",
    "support_tickets": "one support case",
    "suppression_list": "one block on contacting a customer",
    "warehouses": "one warehouse",
}

# (section title, sql file, [(sub-title, consequence or note), one per statement])
SECTIONS = [
    ("Date ranges", "04_date_ranges.sql", [("Earliest and latest value of each date column",
     "Dates after the cutoff are only promised delivery dates and offer expiry, not things that happened.")]),
    ("Missing values", "05_missing_values.sql", [("Columns with empty values",
     "Empty often carries meaning (open ticket, unknown status). Do not guess or fill with zero.")]),
    ("Duplicates", "06_duplicates.sql", [
        ("Sessions before and after de-duplication",
         "Counting export rows overstates app activity. Keep one row per session_id."),
        ("Are the repeats exact copies?", "No repeated ID has different values, so keeping one copy is safe.")]),
    ("Consistency checks", "07_consistency.sql", [("Rules that foreign keys do not enforce",
     "All zero means related records agree with each other.")]),
    ("Analytical risks", "08_risks.sql", [
        ("Risk 1: joining orders to sessions multiplies value",
         "Revenue and customer value would be hugely overstated. Summarise each table per customer before joining."),
        ("Risk 2: statuses unknown at the cutoff",
         "Guessing UNKNOWN_ASOF leaks future information. Keep it as unknown."),
        ("Risk 3: inner join drops customers without orders",
         "New and inactive customers would disappear from segmentation. Use LEFT JOIN from customers.")]),
]


# Split a .sql file into separate queries
def statements(sql_file: str) -> list[str]:
    # Read the file
    text = (AUDIT_DIR / sql_file).read_text(encoding="utf-8")
    # Drop comment lines
    code = "\n".join(line for line in text.splitlines() if not line.strip().startswith("--"))
    # Cut at each ";" and ignore empty pieces
    return [s.strip() for s in code.split(";") if s.strip()]


# Run one query
def query(conn, sql: str):
    # Execute it
    cur = conn.execute(sql)
    # Return the column names and the rows
    return [c.name for c in cur.description], cur.fetchall()


# Turn a result into a Markdown table
def table(headers, rows) -> str:
    # Format one cell
    def cell(value):
        # Show empty values as blank and escape "|" so the table does not break
        return "" if value is None else str(value).replace("|", "\\|")

    # Header row and separator row
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    # One line per data row
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows]
    # Join the lines into one block of text
    return "\n".join(lines)


# Build the whole report
def main() -> None:
    # Load the expected row counts
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))["tables"]
    # The report is a list of lines; start with the title and notes
    out = ["# MarketLane Data Audit", "",
           "Generated by `database/audit/build_report.py`. Source data is read-only; nothing is changed.", "",
           "Feature cutoff: **2026-01-01 00:00 Asia/Kolkata** (exclusive). "
           "Relationships: [er_diagram.md](er_diagram.md).", "",
           "Do not join the older 1,200-customer MarketLane data to this dataset: "
           "matching IDs are not evidence of the same person.", ""]

    # Connect to the database
    with psycopg.connect(database_url()) as conn:
        # Refuse any write on this connection
        conn.read_only = True

        # Count the rows of every table
        _, counts = query(conn, statements("01_row_counts.sql")[0])
        # Add the description and expected count, and whether they match
        rows = [(name, GRAIN.get(name, "NOT DOCUMENTED"), n, manifest.get(name),
                 "yes" if manifest.get(name) == n else "NO") for name, n in counts]
        # Add the table inventory section
        out += ["## Table inventory", "",
                table(["table", "one row is", "rows", "manifest", "match"], rows), "",
                # Add the grand total
                f"Total rows: **{sum(n for _, n in counts):,}** in {len(counts)} tables.", ""]

        # Fetch primary and foreign keys
        headers, keys = query(conn, statements("03_keys.sql")[0])
        # Add them to the report
        out += ["## Primary and foreign keys", "", table(headers, keys), ""]

        # Fetch every column
        _, columns = query(conn, statements("02_columns.sql")[0])
        # Add the data dictionary heading
        out += ["## Data dictionary", "",
                "Column meanings: `reference/data/data_dictionary.csv`.", ""]
        # Each table name once, in order
        for name in dict.fromkeys(row[0] for row in columns):
            # A sub-heading and column list for that table
            out += [f"### {name}", "",
                    table(["column", "type", "nullable"],
                          [(c, t, n) for tbl, _, c, t, n in columns if tbl == name]), ""]

        # Add the remaining sections one by one
        for title, sql_file, notes in SECTIONS:
            # Read the queries for this section
            found = statements(sql_file)
            # There must be one note per query
            if len(found) != len(notes):
                # Stop if they do not match
                sys.exit(f"{sql_file}: expected {len(notes)} queries, found {len(found)}")
            # Section heading
            out += [f"## {title}", ""]
            # Pair each query with its title and note
            for sql, (subtitle, note) in zip(found, notes):
                # Run the query
                headers, result = query(conn, sql)
                # Add title, result table, note and source file
                out += [f"### {subtitle}", "", table(headers, result), "", note, "",
                        f"Query: `database/audit/{sql_file}`", ""]

    # Write the report file
    OUTPUT.write_text("\n".join(out), encoding="utf-8")
    # Say where it was written
    print(f"written {OUTPUT.relative_to(ROOT)}")


# Run only when launched directly
if __name__ == "__main__":
    # Start
    main()
