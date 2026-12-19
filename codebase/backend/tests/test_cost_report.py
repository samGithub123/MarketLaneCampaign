"""The cost ledger has the course's columns and honest projections."""
# The code being tested
from app.modules import cost_report

MEASURED = {"calls": 40, "failed_calls": 2, "tokens_in": 1000, "tokens_out": 100, "usd": 0.003, "usd_per_question": 0.0001, "questions": 20,
            "calls_per_question": 1.5, "emails": 3, "email_failures": 0, "database_mb": 100.0, "bytes_per_event": 500.0}


def test_every_row_fills_the_template_columns():
    rows = cost_report.ledger(MEASURED)
    assert len(cost_report.HEADER) == 18 and all(len(row) == 18 for row in rows)


def test_projections():
    report = cost_report.report(MEASURED)
    # 500 questions at the measured price, and 50,000 emails on the paid service
    assert "USD 0.0500" in report and "USD 5.00 a month" in report and "personal Gmail account allows (500)" in report
