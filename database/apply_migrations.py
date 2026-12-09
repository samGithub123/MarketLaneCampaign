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
import hashlib
import os
import sys
from pathlib import Path

import psycopg

DB_DIR = Path(__file__).resolve().parent
ENV_FILE = DB_DIR.parent / "codebase" / ".env"


def database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url and ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if line.startswith("DATABASE_URL="):
                url = line.split("=", 1)[1].strip()
    if not url:
        sys.exit("DATABASE_URL is not set (environment or codebase/.env).")
    return url.replace("postgresql+psycopg://", "postgresql://")


def sql_files() -> list[Path]:
    source = sorted((DB_DIR / "source").rglob("*.sql"), key=lambda p: p.relative_to(DB_DIR).as_posix())
    migrations = sorted((DB_DIR / "migrations").glob("*.sql"))
    return source + migrations


def main() -> int:
    status_only = "--status" in sys.argv
    with psycopg.connect(database_url()) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS public.schema_migrations ("
            "filename TEXT PRIMARY KEY, sha256 TEXT NOT NULL, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
        )
        conn.commit()
        applied = dict(conn.execute("SELECT filename, sha256 FROM public.schema_migrations").fetchall())

        for path in sql_files():
            name = path.relative_to(DB_DIR).as_posix()
            sql = path.read_text(encoding="utf-8")
            digest = hashlib.sha256(sql.encode("utf-8")).hexdigest()

            if name in applied:
                if applied[name] != digest:
                    print(f"STOP  {name} was changed after it was applied. Add a new migration instead.")
                    return 1
                print(f"skip     {name}")
                continue
            if status_only:
                print(f"pending  {name}")
                continue

            with conn.transaction():
                if name.startswith("source/"):
                    conn.execute("SET LOCAL search_path TO source, public")
                conn.execute(sql)
                conn.execute(
                    "INSERT INTO public.schema_migrations (filename, sha256) VALUES (%s, %s)", (name, digest)
                )
            print(f"applied  {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
