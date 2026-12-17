"""Apply every SQL file under database/ once, in order. Already-applied files are skipped.

Order:  database/source/**/*.sql  (source tables, then seed data)
        database/migrations/*.sql (application schema, numbered 001, 002, ...)

A file is recorded in public.schema_migrations (name + SHA-256) after it succeeds. Each file runs in
its own transaction, so a failure leaves nothing half-applied. If an applied file is later edited the
runner stops: add a new numbered migration instead of editing an old one.

Usage (from the repo folder, with the backend virtualenv active):
    python database/apply_migrations.py            # apply pending files
    python database/apply_migrations.py --status   # list applied/pending, change nothing

Connection: DATABASE_URL from the environment, else from codebase/.env.
"""
# Makes a fingerprint of a file's contents
import hashlib
# Reads environment variables
import os
# Command-line arguments and exit codes
import sys
# Handles file locations
from pathlib import Path

# The PostgreSQL driver
import psycopg

# The folder holding this script (database/)
DB_DIR = Path(__file__).resolve().parent
# The settings file, codebase/.env
ENV_FILE = DB_DIR.parent / "codebase" / ".env"


# Find the database address
def database_url() -> str:
    # First look in the environment
    url = os.environ.get("DATABASE_URL")
    # If it is not there and .env exists
    if not url and ENV_FILE.exists():
        # Read .env line by line
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            # Find the DATABASE_URL line
            if line.startswith("DATABASE_URL="):
                # Keep the part after the first "="
                url = line.split("=", 1)[1].strip()
    # Still nothing
    if not url:
        # Stop with an explanation
        sys.exit("DATABASE_URL is not set (environment or codebase/.env).")
    # The driver does not understand the "+psycopg" part, so remove it
    return url.replace("postgresql+psycopg://", "postgresql://")


# List the SQL files in the order they must run
def sql_files() -> list[Path]:
    # Source files first, sorted by path (includes the seed folder)
    source = sorted((DB_DIR / "source").rglob("*.sql"), key=lambda p: p.relative_to(DB_DIR).as_posix())
    # Then migrations, sorted by their number
    migrations = sorted((DB_DIR / "migrations").glob("*.sql"))
    # One combined list
    return source + migrations


# The main program
def main() -> int:
    # True when run with --status
    status_only = "--status" in sys.argv
    # Connect to the database
    with psycopg.connect(database_url()) as conn:
        # Create the record of applied files if it does not exist
        conn.execute(
            # Its name
            "CREATE TABLE IF NOT EXISTS public.schema_migrations ("
            # Its columns: file name, fingerprint, time applied
            "filename TEXT PRIMARY KEY, sha256 TEXT NOT NULL, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
        )
        # Save that now
        conn.commit()
        # Read what was already applied, as {file name: fingerprint}
        applied = dict(conn.execute("SELECT filename, sha256 FROM public.schema_migrations").fetchall())

        # Go through every SQL file
        for path in sql_files():
            # Short name such as migrations/001_create_schemas.sql
            name = path.relative_to(DB_DIR).as_posix()
            # Read the file
            sql = path.read_text(encoding="utf-8")
            # Compute its fingerprint
            digest = hashlib.sha256(sql.encode("utf-8")).hexdigest()

            # Applied before
            if name in applied:
                # But the file is different now
                if applied[name] != digest:
                    # Explain the problem
                    print(f"STOP  {name} was changed after it was applied. Add a new migration instead.")
                    # Stop with an error code
                    return 1
                # Unchanged: nothing to do
                print(f"skip     {name}")
                # Move to the next file
                continue
            # Only reporting
            if status_only:
                # Show it as not yet applied
                print(f"pending  {name}")
                # Do not run it
                continue

            # All or nothing: a failure undoes this whole file
            with conn.transaction():
                # Source files
                if name.startswith("source/"):
                    # create their tables inside the source schema
                    conn.execute("SET LOCAL search_path TO source, public")
                # Run the file
                conn.execute(sql)
                # Record that it was applied
                conn.execute(
                    # Name and fingerprint
                    "INSERT INTO public.schema_migrations (filename, sha256) VALUES (%s, %s)", (name, digest)
                )
            # Report success
            print(f"applied  {name}")
    # Exit code 0 means everything worked
    return 0


# Run only when launched directly
if __name__ == "__main__":
    # Run main() and use its result as the exit code
    sys.exit(main())
