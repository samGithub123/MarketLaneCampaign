"""Copy the local database to a hosted PostgreSQL (for example Neon), give the app a limited login, and prove it.

Run from the project folder:
    codebase\\backend\\.venv\\Scripts\\python database\\copy_to_hosted.py            # copy once, then verify
    codebase\\backend\\.venv\\Scripts\\python database\\copy_to_hosted.py --verify   # only verify and write the evidence

Reads DATABASE_URL (local) and HOSTED_DATABASE_URL (the hosted owner login, direct not pooled) from codebase/.env.
It adds HOSTED_APP_DATABASE_URL (the limited login) to that file. No address or password is ever printed.
The copy includes the recipient registry, so the registered test addresses are stored with the hosting provider.
"""
# Finds the PostgreSQL tools
import glob
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
# Handles file locations
from pathlib import Path
# Takes a database address apart and builds one
from urllib.parse import quote, unquote, urlsplit

# The PostgreSQL driver
import psycopg

DB_DIR = Path(__file__).resolve().parent
ENV_FILE = DB_DIR.parent / "codebase" / ".env"
EVIDENCE = DB_DIR.parent / "evidence" / "hosted_database.md"
# The limited login the application uses
APP_ROLE = "marketlane_app"
# Schemas the app may change; source is read only and audit rows may be added but not removed
WRITE = ["features", "segments", "campaign", "experiment", "sim", "delivery", "public"]


def setting(name: str) -> str:
    # The environment wins over the .env file
    if os.environ.get(name):
        return os.environ[name]
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip()
    return ""


def plain(url: str) -> str:
    # The driver and the tools do not understand the "+psycopg" part
    return url.replace("postgresql+psycopg://", "postgresql://")


def tool(name: str) -> str:
    # pg_dump and pg_restore from the newest local PostgreSQL
    found = shutil.which(name)
    if found:
        return found
    # Usual Windows install folders on each drive (a wildcard cannot stand for the drive letter)
    places = sorted(found for drive in "CDEFG" for folder in ("PostgreSQL", "Program Files/PostgreSQL")
                    for found in glob.glob(f"{drive}:/{folder}/*/bin/{name}.exe"))
    if not places:
        sys.exit(f"cannot find {name}; add the PostgreSQL bin folder to PATH")
    return places[-1]


def run_tool(name: str, url: str, *args: str) -> None:
    # The password goes in the environment, never on the command line
    parts = urlsplit(url)
    env = {**os.environ, "PGPASSWORD": unquote(parts.password or "")}
    if "sslmode=" in parts.query:
        env["PGSSLMODE"] = parts.query.split("sslmode=")[1].split("&")[0]
    target = ["-h", parts.hostname, "-p", str(parts.port or 5432), "-U", unquote(parts.username), "-d", parts.path.lstrip("/")]
    subprocess.run([tool(name), *target, *args], env=env, check=True)


def tables(conn) -> list:
    return conn.execute("SELECT table_schema, table_name FROM information_schema.tables WHERE table_type = 'BASE TABLE' "
                        "AND table_schema NOT IN ('pg_catalog', 'information_schema') ORDER BY 1, 2").fetchall()


def counts(conn) -> dict:
    return {f"{s}.{t}": conn.execute(f'SELECT count(*) FROM "{s}"."{t}"').fetchone()[0] for s, t in tables(conn)}


def triggers(conn) -> int:
    # The protections: read-only source, frozen plans, unchangeable logs
    return conn.execute("SELECT count(*) FROM pg_trigger WHERE NOT tgisinternal AND tgenabled <> 'D'").fetchone()[0]


def copy(local: str, hosted: str) -> None:
    with psycopg.connect(hosted, autocommit=True) as conn:
        if tables(conn):
            sys.exit("the hosted database is not empty; use --verify, or create a new empty database")
        # The same time zone as the local database, so dates mean the same thing (hosted services default to UTC)
        with psycopg.connect(local) as source:
            zone = source.execute("SHOW timezone").fetchone()[0]
        name = conn.execute("SELECT current_database()").fetchone()[0]
        conn.execute(f'ALTER DATABASE "{name}" SET timezone TO \'{zone}\'')
    with tempfile.TemporaryDirectory() as folder:
        dump = str(Path(folder) / "copy.dump")
        print("reading the local database...")
        run_tool("pg_dump", local, "-Fc", "--no-owner", "--no-privileges", "-f", dump)
        print("writing to the hosted database...")
        run_tool("pg_restore", hosted, "--no-owner", "--no-privileges", "--exit-on-error", dump)
    print("copied")


def limited_login(hosted: str) -> str:
    """Create the app's login with only the rights it needs, and save its address in .env."""
    existing = setting("HOSTED_APP_DATABASE_URL")
    password = unquote(urlsplit(plain(existing)).password) if existing else secrets.token_urlsafe(24)
    with psycopg.connect(hosted, autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (APP_ROLE,)).fetchone()
        # The password is generated from letters, digits, - and _ only, so it is safe inside quotes
        conn.execute(f"{'ALTER' if exists else 'CREATE'} ROLE {APP_ROLE} LOGIN PASSWORD '{password}'")
        schemas = [r[0] for r in conn.execute("SELECT DISTINCT table_schema FROM information_schema.tables WHERE table_schema NOT IN "
                                              "('pg_catalog', 'information_schema')")]
        for schema in schemas:
            conn.execute(f'GRANT USAGE ON SCHEMA "{schema}" TO {APP_ROLE}')
            conn.execute(f'GRANT SELECT ON ALL TABLES IN SCHEMA "{schema}" TO {APP_ROLE}')
            conn.execute(f'GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA "{schema}" TO {APP_ROLE}')
            if schema in WRITE:
                conn.execute(f'GRANT INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA "{schema}" TO {APP_ROLE}')
            if schema == "audit":
                conn.execute(f'GRANT INSERT ON ALL TABLES IN SCHEMA "{schema}" TO {APP_ROLE}')
            conn.execute(f'GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA "{schema}" TO {APP_ROLE}')
    parts = urlsplit(hosted)
    host = f"{parts.hostname}:{parts.port}" if parts.port else parts.hostname
    url = f"postgresql+psycopg://{APP_ROLE}:{quote(password)}@{host}{parts.path}" + (f"?{parts.query}" if parts.query else "")
    if not existing:
        text = ENV_FILE.read_text(encoding="utf-8")
        ENV_FILE.write_text(text.rstrip("\n") + f"\nHOSTED_APP_DATABASE_URL={url}\n", encoding="utf-8")
    return plain(url)


def verify(local: str, hosted: str, app: str) -> int:
    with psycopg.connect(local) as a, psycopg.connect(hosted) as b:
        here, there = counts(a), counts(b)
        guards = (triggers(a), triggers(b))
    rows = [f"| {name} | {here.get(name)} | {there.get(name)} |" for name in sorted(set(here) | set(there))]
    # What the app's login must NOT be able to do
    forbidden = [("turn off a protection", "ALTER TABLE experiment.plans DISABLE TRIGGER USER"),
                 ("drop a table", "DROP TABLE campaign.campaigns"),
                 ("change the original data", "UPDATE source.customers SET customer_id = customer_id"),
                 ("delete audit records", "DELETE FROM audit.trace_log"),
                 ("empty a table", "TRUNCATE delivery.attempts")]
    attempts = []
    for label, sql in forbidden:
        with psycopg.connect(app) as conn:
            try:
                conn.execute(sql)
                attempts.append((label, "ALLOWED (a problem)"))
            except psycopg.Error as error:
                attempts.append((label, "refused: " + type(error).__name__))
            conn.rollback()
    started = time.perf_counter()
    with psycopg.connect(app) as conn:
        connect_ms = (time.perf_counter() - started) * 1000
        timings = []
        for _ in range(20):
            tick = time.perf_counter()
            conn.execute("SELECT count(*) FROM campaign.campaigns").fetchone()
            timings.append((time.perf_counter() - tick) * 1000)
        size = conn.execute("SELECT pg_size_pretty(pg_database_size(current_database()))").fetchone()[0]
        version = conn.execute("SHOW server_version").fetchone()[0]
    ok = all(a.startswith("refused") for _, a in attempts)
    lines = ["# Hosted database", "", f"Checked {datetime.now():%Y-%m-%d %H:%M} (local time). PostgreSQL {version}, size {size}. "
             "No host name, login or password is recorded here.", "",
             f"Connecting took {connect_ms:.0f} ms; a small query took a median {sorted(timings)[10]:.0f} ms over 20 runs.", "",
             "## The app's limited login", "", "| Attempt | Result |", "|---|---|"]
    lines += [f"| {label} | {result} |" for label, result in attempts]
    lines += ["", f"## Local and hosted contents (protective triggers enabled: local {guards[0]}, hosted {guards[1]})", "",
              "Counts differ after either database is used.", "", "| Table | Local rows | Hosted rows |", "|---|---|---|", *rows, ""]
    EVIDENCE.parent.mkdir(exist_ok=True)
    EVIDENCE.write_text("\n".join(lines), encoding="utf-8")
    same = sum(here.get(n) == there.get(n) for n in there)
    print(f"tables matching: {same} of {len(here)}; protections: {guards[1]} of {guards[0]}; "
          f"forbidden actions refused: {sum(a.startswith('refused') for _, a in attempts)} of {len(attempts)}")
    print(f"written {EVIDENCE.name}")
    return 0 if ok else 1


def main() -> int:
    local, hosted = plain(setting("DATABASE_URL")), plain(setting("HOSTED_DATABASE_URL"))
    if not hosted:
        sys.exit("add HOSTED_DATABASE_URL to codebase/.env first")
    if "-pooler." in hosted:
        sys.exit("use the direct connection string (turn off connection pooling in Neon)")
    if "--verify" not in sys.argv:
        copy(local, hosted)
    return verify(local, hosted, limited_login(hosted))


if __name__ == "__main__":
    sys.exit(main())
