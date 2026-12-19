"""SC19: two workers at the same moment. This SAVES data, so it runs only on a throw-away database copy.

Run from codebase/backend with DATABASE_URL pointing at a copy whose name ends in "test":
    .venv\\Scripts\\python -m app.modules.delivery.concurrency_check
"""
# Runs two workers at once
import threading
import time
# A fixed time inside sending hours
from datetime import datetime, timezone
# Path handles file locations
from pathlib import Path

# text() marks a string as SQL
from sqlalchemy import text

from app.core.config import settings
from app.db.session import engine
from app.modules.delivery import dispatch, recipients
from app.modules.delivery.providers import FixtureProvider

NOON = datetime(2026, 12, 19, 6, 30, tzinfo=timezone.utc)
FILE = Path(__file__).resolve().parents[5] / "evidence" / "live_integration_receipts" / "concurrency_check.md"


class SlowProvider(FixtureProvider):
    """Takes a moment per message, so the two workers really overlap, and notes who sent what."""
    def send(self, to, subject, body, idempotency_key):
        time.sleep(0.2)
        result = super().send(to, subject, body, idempotency_key)
        self.sent[-1]["worker"] = threading.current_thread().name
        return result


def both(work) -> None:
    # Start two workers at the same moment and wait for them
    start = threading.Barrier(2)
    def run():
        start.wait()
        work()
    threads = [threading.Thread(target=run, name=f"worker-{n}") for n in (1, 2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()


def queue_people(campaign_id: str, numbers) -> None:
    # New made-up recipients, each with one queued message
    for n in numbers:
        address = f"marketlane.race.{n}@gmail.com"
        with engine.begin() as conn:
            who = recipients.register(conn, f"race {n}", address, 1, "manager", "trc_race")["recipient_id"]
            recipients.set_consent(conn, who, "OPTED_IN", "concurrency check", "trc_race")
            dispatch.enqueue(conn, campaign_id, "A", who, "trc_race", NOON)


def main() -> None:
    # Never run against the real database: the rows cannot be deleted afterwards
    if not engine.url.database.endswith("test"):
        raise SystemExit("refused: DATABASE_URL must point at a throw-away copy whose name ends in 'test'")
    settings.live_recipient_allowlist = ",".join(f"marketlane.race.{n}@gmail.com" for n in range(1, 30))
    with engine.connect() as conn:
        campaign_id = conn.execute(text("SELECT campaign_id FROM campaign.campaigns WHERE cluster_id = 1 AND channel = 'EMAIL' "
                                        "AND status = 'APPROVED' LIMIT 1")).scalar_one()
    provider = SlowProvider()

    # 1. Two workers drain eight queued messages
    queue_people(campaign_id, range(1, 9))
    both(lambda: dispatch.process_due(engine.begin, provider, NOON))
    keys = [m["key"] for m in provider.sent]
    shares = {w: sum(m["worker"] == w for m in provider.sent) for w in ("worker-1", "worker-2")}

    # 2. Two workers ask for the same send at once
    queue_people(campaign_id, [9])
    with engine.connect() as conn:
        who = conn.execute(text("SELECT recipient_id FROM delivery.recipients WHERE alias = 'race 9'")).scalar_one()
    answers = []
    def ask():
        with engine.begin() as conn:
            answers.append(dispatch.enqueue(conn, campaign_id, "A", who, "trc_race", NOON))
    both(ask)
    dispatch.process_due(engine.begin, provider, NOON)

    # 3. Two workers, money for only three more messages out of eight
    queue_people(campaign_id, range(10, 18))
    with engine.connect() as conn:
        spent = float(conn.execute(text("SELECT COALESCE(sum(cost_inr), 0) FROM delivery.attempts")).scalar_one())
    settings.max_demo_spend_inr = spent + 3 * provider.cost_per_send_inr + 0.001
    before = len(provider.sent)
    both(lambda: dispatch.process_due(engine.begin, provider, NOON))
    within = len(provider.sent) - before

    checks = [("8 queued messages, 2 workers: messages sent", len(keys), 8),
              ("different logical sends among them", len(set(keys)), 8),
              ("both workers did some of the work", all(shares.values()), True),
              ("same send requested twice at once: distinct send IDs", len({a["send_id"] for a in answers}), 1),
              ("budget for 3 more, 8 queued, 2 workers: messages sent", within, 3)]
    lines = ["# SC19: two workers at once", "",
             "Real PostgreSQL transactions and two threads, on a throw-away copy of the database, with a pretend provider "
             f"(shares of the first batch: {shares}).", "", "| Check | Got | Expected | Result |", "|---|---|---|---|"]
    lines += [f"| {name} | {got} | {want} | {'PASS' if got == want else 'FAIL'} |" for name, got, want in checks]
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[-5:]))
    if any(got != want for _, got, want in checks):
        raise SystemExit("FAILED")


if __name__ == "__main__":
    main()
