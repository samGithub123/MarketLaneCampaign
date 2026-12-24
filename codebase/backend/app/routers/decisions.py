"""Verdicts: evaluate the experiments, read the results, and see who a supported rollout could reach.

Reading is open to every signed-in role. Evaluating needs analyst, manager or approver, and first simulates every assigned experiment (saved runs are replayed). Every evaluation and
every refusal is written to the audit log. Nothing here sends a message.
"""
# Date and time type
from datetime import datetime

# APIRouter groups routes; Depends is a FastAPI helper
from fastapi import APIRouter, Depends
# Describes the JSON a request must contain
from pydantic import BaseModel

# Roles and the "who is calling" checks
from app.core.security import Role, current_user, require_roles
# Makes a trace ID
from app.core.trace import new_trace_id
# Database connections: read-only, and one that saves on success
from app.db.deps import get_conn, get_tx
# Turns a time with a zone into Asia/Kolkata business time
from app.modules.eligibility import business_time
# Saving and reading verdicts
from app.modules.experiment import decisions
# Simulates the responses of every assigned experiment (a replay saves nothing new)
from app.modules.simulation import runner
# The shared refusal and audit helpers
from app.routers.experiments import REVIEWERS, log, run_step

# These paths must be registered before /experiments/{experiment_id}, so main.py includes this router first
router = APIRouter(prefix="/experiments", tags=["decisions"])


# The JSON to evaluate
class EvaluateRequest(BaseModel):
    # Business time of the look; leave empty to use each plan's analysis time (maturity)
    at: datetime | None = None


# Answer POST /experiments/evaluate
@router.post("/evaluate")
def evaluate(body: EvaluateRequest, user: dict = Depends(require_roles(*REVIEWERS)), conn=Depends(get_tx)):
    trace_id = new_trace_id()
    at = business_time(body.at) if body.at else None
    # Simulate first, so the verdicts are always based on current simulated outcomes. Saved runs are replayed, not duplicated.
    simulated = run_step(conn, "SIMULATE", "ALL", user, lambda: [
        runner.simulate_experiment(conn, experiment_id, version, trace_id)
        for experiment_id, version in runner.assigned_experiments(conn)])
    found = run_step(conn, "EVALUATE", "ALL", user, lambda: decisions.evaluate_and_save(conn, user, trace_id, at))
    log(conn, "EVALUATE", trace_id, user, "ALL", {"verdicts": {d["experiment_id"]: d["status"] for d in found},
                                                   "simulation_runs": {r["run_id"]: r["new_events"] for r in simulated}})
    return {"decisions": found, "simulation": simulated, "trace_id": trace_id}


# Answer GET /experiments/decisions
@router.get("/decisions")
def get_decisions(user: dict = Depends(current_user), conn=Depends(get_conn)):
    return decisions.latest_decisions(conn)


# Answer GET /experiments/{experiment_id}/rollout
@router.get("/{experiment_id}/rollout")
def get_rollout(experiment_id: str, user: dict = Depends(require_roles(*REVIEWERS)), conn=Depends(get_tx)):
    return run_step(conn, "ROLLOUT_CHECK", experiment_id, user, lambda: decisions.rollout_candidates(conn, experiment_id))
