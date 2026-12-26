"""The cost ledger: measured usage from the database, dated prices, and the two 30-day projections.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.cost_report
It only reads the database and writes evidence/tool_cost_ledger.csv and evidence/cost_report.md.
Prices and limits below were read on 2026-12-19; change them here if they change.
"""
# Writes the CSV file
import csv
# Path handles file locations
from pathlib import Path

# text() marks a string as SQL
from sqlalchemy import text

from app.modules.assistant.tools import read_only

EVIDENCE = Path(__file__).resolve().parents[4] / "evidence"
CHECKED = "2026-12-19"
# INR per USD on 2026-12-18, from https://api.frankfurter.dev/v1/latest?from=USD&to=INR
INR = 92.31
OPENAI_URL = "https://developers.openai.com/api/docs/models/gpt-4o-mini"
GMAIL_URL = "https://support.google.com/mail/answer/22839"
# A personal Gmail account: more than 500 emails in a day is not allowed
GMAIL_DAILY = 500
SES_URL = "https://aws.amazon.com/ses/pricing/"
SES_PER_1000, SES_ESSENTIALS_PER_1000 = 0.10, 0.16
CEILING_INR = 500
# The course's 30-day benchmark
QUESTIONS, PEER_SENDS, PRODUCTION, CAMPAIGNS, PER_CAMPAIGN = 500, 100, 50_000, 10, 5000
HEADER = ("service,capability,mode,plan,pricing_url,checked_on,currency,setup_cost,usage_unit,sample_quantity,gross_sample_cost,"
          "allowance_or_credit,cash_sample_cost,classroom_month_usage,classroom_month_cost,production_50000_message_cost,"
          "request_evidence,exclusions").split(",")
# USD per 1 million tokens, from the OpenAI page above, read on CHECKED
PRICE = {"input": 0.15, "cached": 0.075, "output": 0.60}


def cost(input_tokens, cached_tokens, output_tokens) -> float:
    # Cached input is part of the input count and is cheaper
    cached = cached_tokens or 0
    return (((input_tokens or 0) - cached) * PRICE["input"] + cached * PRICE["cached"] + (output_tokens or 0) * PRICE["output"]) / 1_000_000


def measure(conn) -> dict:
    one = lambda sql: conn.execute(text(sql)).scalar_one()
    calls = conn.execute(text("SELECT purpose, input_tokens, output_tokens, cached_tokens, latency_ms, status, trace_id "
                              "FROM audit.model_usage")).mappings().all()
    asked = [c for c in calls if c["purpose"].startswith("assistant")]
    questions = len({c["trace_id"] for c in asked}) or 1
    events = one("SELECT count(*) FROM sim.events")
    return {
        "calls": len(calls), "failed_calls": sum(c["status"] != "OK" for c in calls),
        "tokens_in": sum(c["input_tokens"] or 0 for c in calls), "tokens_out": sum(c["output_tokens"] or 0 for c in calls),
        "usd": sum(cost(c["input_tokens"], c["cached_tokens"], c["output_tokens"]) for c in calls),
        "usd_per_question": sum(cost(c["input_tokens"], c["cached_tokens"], c["output_tokens"]) for c in asked) / questions,
        "questions": len({c["trace_id"] for c in asked}), "calls_per_question": len(asked) / questions,
        # Campaign emails are attempts; confirmation emails are only in the audit log
        "emails": one("SELECT count(*) FROM delivery.attempts WHERE provider = 'gmail'")
                  + one("SELECT count(*) FROM audit.trace_log WHERE action = 'SEND_CONFIRMATION' AND outcome = 'ALLOWED'"),
        "email_failures": one("SELECT count(*) FROM delivery.attempts WHERE provider = 'gmail' AND outcome <> 'ACCEPTED'"),
        "database_mb": one("SELECT pg_database_size(current_database())") / 1_048_576,
        "bytes_per_event": one("SELECT pg_total_relation_size('sim.events')") / events if events else 0,
    }


def ledger(m: dict) -> list[list]:
    month_llm = m["usd_per_question"] * QUESTIONS
    ses = PRODUCTION / 1000 * SES_PER_1000
    return [
        ["OpenAI gpt-4o-mini", "question routing and wording", "LIVE", "pay as you go", OPENAI_URL, CHECKED, "USD", 0, "model call",
         m["calls"], f"{m['usd']:.6f}", "none assumed", f"{m['usd']:.6f}", f"{QUESTIONS} questions", f"{month_llm:.4f}",
         f"{month_llm:.4f} (questions only; sending uses no model)", "evidence/model_usage.csv", "tax and currency conversion fees"],
        ["Gmail SMTP", "real email to consenting testers", "LIVE_TEST", "personal account", GMAIL_URL, CHECKED, "USD", 0, "email",
         m["emails"], 0, f"{GMAIL_DAILY} emails a day", 0, f"{PEER_SENDS} emails", 0, "not possible within the daily limit",
         "evidence/live_integration_receipts/live_send_receipt.md", "time to create an app password"],
        ["Amazon SES (not used)", "paid email, estimate only", "ESTIMATE", "a la carte", SES_URL, CHECKED, "USD", 0, "1000 emails", 0, 0,
         "none assumed", 0, "not needed", 0, f"{ses:.2f}", "pricing page", "attachments, dedicated IPs, domain name"],
        ["PostgreSQL (local)", "data and audit records", "LOCAL", "own computer", "https://www.postgresql.org/about/licence/", CHECKED, "USD",
         0, "database MB", f"{m['database_mb']:.0f}", 0, "free software", 0, f"{CAMPAIGNS * PER_CAMPAIGN} simulated outcomes", 0,
         "not estimated (no hosted database chosen)", "evidence/load_benchmark.md", "hardware, electricity, backups"],
        ["Ollama llama3.2 (alternative)", "local question routing", "LOCAL", "own computer", "https://ollama.com", CHECKED, "USD", 0,
         "model call", 20, 0, "free software", 0, f"{QUESTIONS} questions", 0, 0, "evidence/model_comparison.md", "hardware, electricity"],
    ]


def report(m: dict) -> str:
    month_llm = m["usd_per_question"] * QUESTIONS
    events = 87_713
    return "\n".join([
        "# Cost report", "", f"Measured from this project's database. Prices read on {CHECKED}; USD 1 = INR {INR} (rate of 2026-12-18).", "",
        "## Actual spend so far", "", "| Item | Measured |", "|---|---|",
        f"| Model calls (all, including setup checks) | {m['calls']}, of which {m['failed_calls']} failed |",
        f"| Tokens in / out | {m['tokens_in']} / {m['tokens_out']} |",
        f"| Model cost | USD {m['usd']:.6f} (INR {m['usd'] * INR:.2f}) |",
        f"| Real emails | {m['emails']}, {m['email_failures']} campaign attempt(s) not accepted; cost 0 |",
        f"| Database size | {m['database_mb']:.0f} MB |",
        f"| Setup cost | 0 (no domain, no subscription) |",
        f"| Against the INR {CEILING_INR} ceiling | INR {m['usd'] * INR:.2f} used |", "",
        "The model cost assumes paid credit with no free allowance. A few calls made on throw-away database copies while "
        "developing are not in this ledger (the model comparison reports its own cost).", "",
        "## Classroom month (the course benchmark)", "",
        f"- {CAMPAIGNS} campaigns x {PER_CAMPAIGN} customers: no external cost. About {events * m['bytes_per_event'] / 1_048_576:.0f} MB "
        f"of event storage for {events} events (measured bytes per stored event: {m['bytes_per_event']:.0f}). Time: evidence/load_benchmark.md.",
        f"- {QUESTIONS} marketing questions: {m['calls_per_question']:.2f} calls each on average, USD {month_llm:.4f} "
        f"(INR {month_llm * INR:.2f}), from {m['questions']} measured questions.",
        f"- {PEER_SENDS} peer test emails: USD 0, within Gmail's {GMAIL_DAILY} a day.", "",
        "## Production estimate (not sent)", "",
        f"- {PRODUCTION} emails a month is about {PRODUCTION // 30} a day, more than a personal Gmail account allows ({GMAIL_DAILY}).",
        f"- With Amazon SES: USD {PRODUCTION / 1000 * SES_PER_1000:.2f} a month a la carte (INR {PRODUCTION / 1000 * SES_PER_1000 * INR:.0f}), "
        f"or USD {PRODUCTION / 1000 * SES_ESSENTIALS_PER_1000:.2f} on the Essentials plan, before attachments, domain and support.",
        "- A hosted database, a public web address and monitoring would be needed and are not estimated.", "",
        "## Trade-offs", "",
        "- Gmail against SES: free and no domain needed, but a low daily limit and no delivery or bounce reports to this system.",
        "- OpenAI against a local model: see evidence/model_comparison.md (the local model was slower and routed fewer questions correctly, "
        "but costs nothing per call and sends no data out).",
        "- gpt-4o-mini is marked deprecated by OpenAI, so a replacement would need the 20 questions run again.",
        "- One gap: only one external service besides the model is used (email). No hosted database was set up.", ""])


def main() -> None:
    with read_only() as conn:
        m = measure(conn)
    EVIDENCE.mkdir(exist_ok=True)
    with open(EVIDENCE / "tool_cost_ledger.csv", "w", newline="", encoding="utf-8") as file:
        out = csv.writer(file)
        out.writerow(HEADER)
        out.writerows(ledger(m))
    (EVIDENCE / "cost_report.md").write_text(report(m), encoding="utf-8")
    print(f"written tool_cost_ledger.csv and cost_report.md: {m['calls']} model calls, {m['emails']} emails, INR {m['usd'] * INR:.2f}")


if __name__ == "__main__":
    main()
