"""Evaluate every experiment at maturity and save the verdicts: the same as the "Evaluate at maturity" button.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.experiment.save_verdicts
"""
# The role of the person asking
from app.core.security import Role
# One ID per action
from app.core.trace import new_trace_id
# The shared database connection
from app.db.session import engine
# Evaluates and saves
from app.modules.experiment.decisions import evaluate_and_save


def main() -> None:
    with engine.begin() as conn:
        found = evaluate_and_save(conn, {"user_id": "analyst", "role": Role.ANALYST}, new_trace_id())
    for d in found:
        print(f"{d['campaign']}: {d['status']} (numerical leader {d['numerical_leader']})")
    print(f"{len(found)} verdict(s) saved")


if __name__ == "__main__":
    main()
