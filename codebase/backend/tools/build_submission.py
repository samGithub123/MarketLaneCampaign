"""Build TEAM_NAME_MarketLane_Campaign_Submission.zip, after checking that nothing private is inside.

Run from the project root:  codebase\\backend\\.venv\\Scripts\\python tools\\build_submission.py "Your Team Name"

It packs only files git can see (so codebase/.env, node_modules and virtual environments never get in),
looks for your secret values and the registered recipients' addresses in those files and in git history,
checks that the required deliverables are present and that links between documents work, then writes dist/.
It prints which file and which setting matched, never the value itself.
"""
# Reads the DATABASE_URL parts
from urllib.parse import unquote, urlsplit
import posixpath
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Folders and files that belong in the hand-in
FOLDERS = ("codebase/", "database/", "evidence/", "report/", "reference/", "requirements/", "tools/")
FILES = ("approach_and_results.pdf", "product.md", "architecture.md", "README.md", "COMMANDS.md", ".gitignore")
# Left over from the hosted database that was not used
LEFT_OUT = ("database/copy_to_hosted.py",)
# The submission checklist, reference/SUBMISSION_CHECKLIST.md
REQUIRED = ["approach_and_results.pdf", "product.md", "architecture.md", "codebase/README.md", "codebase/.env.example",
            "codebase/backend/requirements.lock.txt", "codebase/frontend/package-lock.json", "database/apply_migrations.py",
            "codebase/simulator/marketlane_sim/model.py", "evidence/experiment_plan.md", "evidence/scenario_results.csv",
            "evidence/cluster_profiles.csv", "evidence/experiment_results.csv", "evidence/tool_cost_ledger.csv",
            "evidence/model_usage.csv", "evidence/trace.jsonl", "evidence/demo.md",
            "evidence/live_integration_receipts/live_send_receipt.md", "evidence/live_integration_receipts/delivery_safety.md"]
# Documents that carry the team name
NAMED = ("product.md", "architecture.md")
# Shapes of real keys, whether or not they are in .env
PATTERNS = {"an OpenAI-style key": r"sk-(?:proj-)?[A-Za-z0-9_-]{24,}", "a Pinecone key": r"pcsk_[A-Za-z0-9_]{24,}",
            "a private key": r"BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY"}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def env_values() -> dict:
    """NAME=value lines of codebase/.env."""
    values = {}
    for line in (ROOT / "codebase" / ".env").read_text(encoding="utf-8-sig").splitlines():
        name, found, value = line.partition("=")
        if found and not name.strip().startswith("#"):
            values[name.strip()] = value.strip().strip('"').strip("'")
    return values


def private_values() -> dict:
    """label -> a value that must not leave this computer. Only the label is ever printed."""
    env, private = env_values(), {}
    for name, value in env.items():
        if re.search(r"KEY|SECRET|PASSWORD|TOKEN|ADDRESS|ALLOWLIST", name):
            for number, part in enumerate(value.split(",")):
                private[f"{name} #{number + 1}"] = part.strip()
    database = env.get("DATABASE_URL", "")
    password = urlsplit(database).password or ""
    private["DATABASE_URL password"] = unquote(password)
    private["DATABASE_URL password (encoded)"] = password
    private["your git email"] = git("config", "user.email").strip()
    # The people registered for live email
    import psycopg
    with psycopg.connect(database.replace("postgresql+psycopg://", "postgresql://")) as conn:
        for number, (address,) in enumerate(conn.execute("SELECT destination FROM delivery.recipients").fetchall()):
            private[f"recipient address #{number + 1}"] = address
    # Short values would match ordinary words
    return {label: value for label, value in private.items() if len(value) >= 8}


def matches(text: str, private: dict) -> list:
    lower = text.lower()
    found = [label for label, value in private.items() if value.lower() in lower]
    return found + [label for label, pattern in PATTERNS.items() if re.search(pattern, text)]


def submission_files() -> list:
    listed = git("ls-files", "-co", "--exclude-standard", "-z").split("\0")
    return sorted(name for name in listed if name and name not in LEFT_OUT
                  and (name in FILES or name.startswith(FOLDERS)) and (ROOT / name).is_file())


def broken_links(contents: dict) -> list:
    # A link must point at a file or folder that is also in the ZIP
    folders = {posixpath.dirname(name) for name in contents}
    folders |= {posixpath.dirname(folder) for folder in folders}
    broken = []
    for name, data in contents.items():
        # The course's own documents are passed on unchanged
        if not name.endswith(".md") or name.startswith(("reference/", "requirements/")):
            continue
        for target in re.findall(r"\]\(([^)#\s]+)", data.decode("utf-8", errors="replace")):
            if "://" in target:
                continue
            path = posixpath.normpath(posixpath.join(posixpath.dirname(name), target)).rstrip("/")
            if path not in contents and path not in folders:
                broken.append(f"{name} -> {target}")
    return broken


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit('Give the team name: tools\\build_submission.py "Your Team Name"')
    team = sys.argv[1]
    safe = re.sub(r"[^A-Za-z0-9]+", "_", team).strip("_")
    # The PDF must have been built for this team (report/build_report.py records the name)
    record = ROOT / "report" / "built_for.txt"
    if not record.exists() or record.read_text(encoding="utf-8").strip() != team:
        raise SystemExit(f'STOPPED: first build the PDF for this team:  python report\\build_report.py "{team}"')
    contents = {name: (ROOT / name).read_bytes() for name in submission_files()}
    for name in NAMED:
        contents[name] = contents[name].replace(b"TEAM_NAME", team.encode("utf-8"))

    private = private_values()
    problems = [f"private value: {name} contains {label}" for name, data in contents.items()
                for label in matches(data.decode("utf-8", errors="replace"), private)]
    problems += [f"private value in git history: {label}" for label in matches(git("log", "--all", "-p", "--format="), private)]
    problems += [f"missing deliverable: {name}" for name in REQUIRED if name not in contents]
    problems += [f"broken link: {link}" for link in broken_links(contents)]
    print(f"checked {len(contents)} files for {len(private)} private values")
    if problems:
        print("\n".join(problems))
        raise SystemExit(f"STOPPED: {len(problems)} problem(s). No ZIP was written.")

    folder = f"{safe}_MarketLane_Campaign_Submission"
    target = ROOT / "dist" / f"{folder}.zip"
    target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in contents.items():
            archive.writestr(f"{folder}/{name}", data)
    print(f"written dist/{target.name}: {len(contents)} files, {target.stat().st_size / 1_000_000:.1f} MB")


if __name__ == "__main__":
    main()
