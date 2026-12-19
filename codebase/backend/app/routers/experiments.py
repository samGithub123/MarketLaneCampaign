"""The experiment workspace: plan, freeze, assign and check an experiment for an approved campaign.

Reading is open to every signed-in role. Drafting a plan needs analyst or manager; freezing and assigning need
manager. Running diagnostics and logging a look at the results need analyst, manager or approver (viewers cannot).
Every change is written to audit.trace_log in the same transaction, and every refusal is logged too.
"""
# Date and time type
from datetime import datetime

# APIRouter groups routes; Depends and HTTPException are FastAPI helpers
from fastapi import APIRouter, Depends, HTTPException
# Describes the JSON a request must contain
from pydantic import BaseModel, Field
# text() marks a string as SQL
from sqlalchemy import text

# Writes each change to the audit log
from app.core.audit import record
# Roles and the "who is calling" checks
from app.core.security import Role, current_user, require_roles
# Makes a trace ID
from app.core.trace import new_trace_id
# Database connections: read-only, and one that saves on success
from app.db.deps import get_conn, get_tx
# The campaign flow's refusal type and business clock, and the campaign loader
from app.modules.campaign_flow import FlowError, experiment_start
# Turns a time with a zone into Asia/Kolkata business time
from app.modules.eligibility import business_time
# The experiment engine
from app.modules.experiment import assign, diagnostics, plans
from app.routers.campaigns import fail, load_campaign

# A group of routes under /experiments
router = APIRouter(prefix="/experiments", tags=["experiments"])
# Who may draft a plan
EDITORS = (Role.ANALYST, Role.MANAGER)
# Who may run checks and log a look at the results
REVIEWERS = (Role.ANALYST, Role.MANAGER, Role.APPROVER)


# The JSON to start a plan
class PlanCreate(BaseModel):
    campaign_id: str
    # Any of the plan settings; leave out what you want to keep at the default
    settings: dict = Field(default_factory=dict)


# The JSON to change a draft
class PlanUpdate(BaseModel):
    settings: dict = Field(min_length=1)


# The JSON to log a look at the results
class PeekRequest(BaseModel):
    # Business time of the look; leave empty to use the experiment start
    at: datetime | None = None


def run_step(conn, action: str, experiment_id: str, user: dict, step):
    """Run an engine step. A refusal undoes its partial changes and is written to the audit log."""
    try:
        # A savepoint, so a refusal in the middle undoes everything the step did
        with conn.begin_nested():
            return step()
    except FlowError as error:
        # Saved on its own connection, so it survives the undo
        record(action, "BLOCKED", None, user["user_id"], user["role"].value, reason_code=(error.reasons or ["REFUSED"])[0],
               entity_type="experiment", entity_id=experiment_id, detail={"message": error.message, "reasons": error.reasons})
        fail(error.status, error.message, error.reasons)


def load_plan(conn, experiment_id: str, version: int | None = None) -> dict:
    # One plan version (the latest if none is named), or a 404
    plan = plans.get_plan(conn, experiment_id, version)
    if plan is None:
        fail(404, "Experiment plan not found")
    return plan


def log(conn, action: str, trace_id: str, user: dict, experiment_id: str, detail: dict) -> None:
    # Write the success to the audit log inside the request's transaction
    record(action, "ALLOWED", trace_id, user["user_id"], user["role"].value, entity_type="experiment",
           entity_id=experiment_id, detail=detail, conn=conn)


# Answer GET /experiments
@router.get("")
def list_experiments(user: dict = Depends(current_user), conn=Depends(get_conn)):
    # The newest plan version of each experiment, with its campaign and whether customers are assigned
    rows = conn.execute(text(
        "SELECT DISTINCT ON (p.experiment_id) p.experiment_id, p.version, p.status, p.campaign_id, c.name AS campaign, "
        "p.created_by, p.frozen_at, EXISTS (SELECT 1 FROM experiment.assignments a WHERE a.experiment_id = p.experiment_id "
        "AND a.experiment_version = p.version) AS assigned "
        "FROM experiment.plans p JOIN campaign.campaigns c USING (campaign_id) "
        "ORDER BY p.experiment_id, p.version DESC")).mappings().all()
    return [dict(row) for row in rows]


# Answer POST /experiments
@router.post("", status_code=201)
def create_plan(body: PlanCreate, user: dict = Depends(require_roles(*EDITORS)), conn=Depends(get_tx)):
    campaign, trace_id = load_campaign(conn, body.campaign_id), new_trace_id()
    experiment_id = plans.experiment_id_for(body.campaign_id)
    made = run_step(conn, "CREATE_PLAN", experiment_id, user, lambda: plans.create_plan(conn, campaign, user, trace_id, body.settings))
    log(conn, "CREATE_PLAN", trace_id, user, experiment_id, made)
    return {**made, "trace_id": trace_id}


# Answer GET /experiments/{experiment_id}
@router.get("/{experiment_id}")
def get_experiment(experiment_id: str, version: int | None = None, user: dict = Depends(current_user), conn=Depends(get_conn)):
    plan = load_plan(conn, experiment_id, version)
    # Every version, newest first, so the page can show the history
    versions = conn.execute(text("SELECT version, status, created_by, frozen_by, frozen_at, plan_hash FROM experiment.plans "
                                 "WHERE experiment_id = :e ORDER BY version DESC"), {"e": experiment_id}).mappings().all()
    return {"plan": plan, "versions": [dict(v) for v in versions]}


# Answer PATCH /experiments/{experiment_id}/versions/{version}
@router.patch("/{experiment_id}/versions/{version}")
def update_draft(experiment_id: str, version: int, body: PlanUpdate, user: dict = Depends(require_roles(*EDITORS)), conn=Depends(get_tx)):
    trace_id = new_trace_id()
    load_plan(conn, experiment_id, version)
    run_step(conn, "UPDATE_PLAN", experiment_id, user, lambda: plans.update_draft(conn, experiment_id, version, body.settings))
    log(conn, "UPDATE_PLAN", trace_id, user, experiment_id, {"version": version, "changed": sorted(body.settings)})
    return {"experiment_id": experiment_id, "version": version, "status": "DRAFT", "trace_id": trace_id}


# Answer POST /experiments/{experiment_id}/versions/{version}/freeze
@router.post("/{experiment_id}/versions/{version}/freeze")
def freeze(experiment_id: str, version: int, user: dict = Depends(require_roles(Role.MANAGER)), conn=Depends(get_tx)):
    trace_id = new_trace_id()
    load_plan(conn, experiment_id, version)
    result = run_step(conn, "FREEZE_PLAN", experiment_id, user, lambda: plans.freeze_plan(conn, experiment_id, version, user))
    log(conn, "FREEZE_PLAN", trace_id, user, experiment_id, result)
    return {**result, "trace_id": trace_id}


# Answer POST /experiments/{experiment_id}/versions/{version}/assign
@router.post("/{experiment_id}/versions/{version}/assign")
def assign_customers(experiment_id: str, version: int, user: dict = Depends(require_roles(Role.MANAGER)), conn=Depends(get_tx)):
    trace_id = new_trace_id()
    load_plan(conn, experiment_id, version)
    result = run_step(conn, "ASSIGN_ARMS", experiment_id, user, lambda: assign.run_assignment(conn, experiment_id, version, trace_id))
    log(conn, "ASSIGN_ARMS", trace_id, user, experiment_id, {"version": version, "arm_counts": result["arm_counts"],
                                                            "fingerprint": result["assignment_fingerprint"]})
    return {**result, "trace_id": trace_id}


# Answer GET /experiments/{experiment_id}/versions/{version}/manifest
@router.get("/{experiment_id}/versions/{version}/manifest")
def get_manifest(experiment_id: str, version: int, user: dict = Depends(current_user), conn=Depends(get_conn)):
    load_plan(conn, experiment_id, version)
    return assign.manifest(conn, experiment_id, version)


# Answer GET /experiments/{experiment_id}/versions/{version}/reproducibility
@router.get("/{experiment_id}/versions/{version}/reproducibility")
def get_reproducibility(experiment_id: str, version: int, user: dict = Depends(current_user), conn=Depends(get_conn)):
    load_plan(conn, experiment_id, version)
    return assign.verify_reproducible(conn, experiment_id, version)


# Answer POST /experiments/{experiment_id}/versions/{version}/diagnostics
@router.post("/{experiment_id}/versions/{version}/diagnostics")
def run_checks(experiment_id: str, version: int, user: dict = Depends(require_roles(*REVIEWERS)), conn=Depends(get_tx)):
    trace_id = new_trace_id()
    load_plan(conn, experiment_id, version)
    result = run_step(conn, "RUN_DIAGNOSTICS", experiment_id, user, lambda: diagnostics.run_diagnostics(conn, experiment_id, version, trace_id, user))
    log(conn, "RUN_DIAGNOSTICS", trace_id, user, experiment_id, {"version": version, **{k: v["status"] for k, v in result.items()}})
    return {"results": result, "trace_id": trace_id}


# Answer GET /experiments/{experiment_id}/versions/{version}/diagnostics
@router.get("/{experiment_id}/versions/{version}/diagnostics")
def get_checks(experiment_id: str, version: int, user: dict = Depends(current_user), conn=Depends(get_conn)):
    load_plan(conn, experiment_id, version)
    rows = conn.execute(text("SELECT diagnostic_id, kind, status, details, checked_by, created_at, trace_id FROM experiment.diagnostics "
                             "WHERE experiment_id = :e AND experiment_version = :v ORDER BY diagnostic_id DESC"),
                        {"e": experiment_id, "v": version}).mappings().all()
    return [dict(row) for row in rows]


# Answer POST /experiments/{experiment_id}/versions/{version}/peek
@router.post("/{experiment_id}/versions/{version}/peek")
def log_look(experiment_id: str, version: int, body: PeekRequest, user: dict = Depends(require_roles(*REVIEWERS)), conn=Depends(get_tx)):
    trace_id = new_trace_id()
    load_plan(conn, experiment_id, version)
    at = business_time(body.at) if body.at else experiment_start(conn)
    result = run_step(conn, "PEEK", experiment_id, user, lambda: diagnostics.peek(conn, experiment_id, version, at, user, trace_id))
    log(conn, "PEEK", trace_id, user, experiment_id, result)
    return {**result, "trace_id": trace_id}


# Answer GET /experiments/{experiment_id}/versions/{version}/gate
@router.get("/{experiment_id}/versions/{version}/gate")
def get_gate(experiment_id: str, version: int, at: datetime | None = None, user: dict = Depends(current_user), conn=Depends(get_conn)):
    load_plan(conn, experiment_id, version)
    when = business_time(at) if at else experiment_start(conn)
    try:
        return diagnostics.decision_gate(conn, experiment_id, version, when)
    except FlowError as error:
        fail(error.status, error.message, error.reasons)
