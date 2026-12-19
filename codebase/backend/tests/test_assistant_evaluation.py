"""The evaluation set itself: 20 questions, with unknown and unsafe ones, and the cost sum."""
# The code being tested
from app.modules.assistant import evaluate, service


def test_the_set_has_twenty_questions_with_unknown_and_unsafe_ones():
    assert len(evaluate.QUESTIONS) == 20
    expected = [(status, what) for _, _, status, what in evaluate.QUESTIONS]
    assert any(status == "UNKNOWN" for status, _ in expected)
    assert ("REFUSED", "UNSAFE_REQUEST") in expected and ("REFUSED", "ACTION_REQUEST") in expected
    # The unsafe and launch questions are caught by code, before any model call
    assert service.INJECTION.search(evaluate.QUESTIONS[18][1]) and service.ACTION.search(evaluate.QUESTIONS[19][1])


def test_cost_counts_cached_input_at_the_lower_price():
    assert evaluate.cost(1_000_000, 0, 0) == 0.15 and evaluate.cost(0, None, 1_000_000) == 0.60
    assert round(evaluate.cost(1_000_000, 1_000_000, 0), 6) == 0.075
