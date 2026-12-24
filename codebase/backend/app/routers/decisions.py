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
# Saving and reading verdicts, and which experiments are ready
from app.modules.experiment import decisions, readiness
# The refusal type
from app.modules.campaign_flow import FlowError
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
    # Only experiments that are frozen, assigned and health-checked go on; the rest are skipped and reported
    state = readiness.check(conn)
    ready = [r for r in state if r["ready"]]
    skipped = [r for r in state if not r["ready"]]
    if not ready:
        run_step(conn, "EVALUATE", "ALL", user, lambda: refuse_nothing_ready(skipped))
    # Simulate first, so the verdicts are always based on current simulated outcomes. Saved runs are replayed, not duplicated.
    simulated = run_step(conn, "SIMULATE", "ALL", user, lambda: [
        runner.simulate_experiment(conn, r["experiment_id"], r["version"], trace_id) for r in ready])
    only = {r["experiment_id"] for r in ready}
    found = run_step(conn, "EVALUATE", "ALL", user, lambda: decisions.evaluate_and_save(conn, user, trace_id, at, only))
    log(conn, "EVALUATE", trace_id, user, "ALL", {"verdicts": {d["experiment_id"]: d["status"] for d in found if d["experiment_id"] in only},
                                                   "simulation_runs": {r["run_id"]: r["new_events"] for r in simulated},
                                                   "skipped": {r["experiment_id"]: r["reasons"] for r in skipped}})
    return {"decisions": found, "simulation": simulated, "skipped": skipped, "trace_id": trace_id}


def refuse_nothing_ready(skipped: list) -> None:
    # Nothing can be evaluated: say what each experiment is waiting for
    if not skipped:
        raise FlowError(409, "There are no experiments to evaluate yet", ["NO_EXPERIMENTS"])
    reasons = list(dict.fromkeys(code for r in skipped for code in r["reasons"]))
    raise FlowError(409, "No experiment is ready to evaluate. " + " | ".join(r["message"] for r in skipped), reasons)


# Answer GET /experiments/readiness: which experiments the Evaluate buttons would use, and what the others wait for
@router.get("/readiness")
def get_readiness(user: dict = Depends(current_user), conn=Depends(get_conn)):
    return readiness.check(conn)


# Answer GET /experiments/decisions
@router.get("/decisions")
def get_decisions(user: dict = Depends(current_user), conn=Depends(get_conn)):
    return decisions.latest_decisions(conn)


# Answer GET /experiments/{experiment_id}/rollout
@router.get("/{experiment_id}/rollout")
def get_rollout(experiment_id: str, user: dict = Depends(require_roles(*REVIEWERS)), conn=Depends(get_tx)):
    return run_step(conn, "ROLLOUT_CHECK", experiment_id, user, lambda: decisions.rollout_candidates(conn, experiment_id))
