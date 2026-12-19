"""The campaign workspace: create a draft for a customer group, add A/B messages, check the audience,
and ask for approval.

Reading is open to every signed-in role. Drafting needs analyst or manager; asking for approval needs
manager. Approving and rejecting need approver; scheduling needs manager. Every change is written to audit.trace_log in the same transaction.
"""
# Used to build campaign and approval IDs
import uuid
# Date and time type
from datetime import datetime
# The list of allowed values for a field
from typing import Literal

# APIRouter groups routes; Depends and HTTPException are FastAPI helpers
from fastapi import APIRouter, Depends, HTTPException
# Describes the JSON a request must contain
from pydantic import BaseModel, Field
# text() marks a string as SQL; the error raised when the database refuses a change
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError

# Writes each change to the audit log
from app.core.audit import record
# Roles and the "who is calling" checks
from app.core.security import Role, current_user, require_roles
# The group profiles written in Phase 2 (names, hypotheses)
from app.modules.analytics import profiling
# Offer, copy and stock checks (step 2)
# Approval, freezing and the recheck (step 6), and the shared checks
from app.modules import campaign_flow
from app.modules.campaign_flow import FlowError, audience_report, experiment_start, validate_variant
# Turns a time with a zone into Asia/Kolkata business time
from app.modules.eligibility import business_time
# Makes a trace ID
from app.core.trace import new_trace_id
# Database connections: read-only, and one that saves on success
from app.db.deps import get_conn, get_tx

# A group of routes under /campaigns
router = APIRouter(prefix="/campaigns", tags=["campaigns"])
# Who may draft
EDITORS = (Role.ANALYST, Role.MANAGER)


# The JSON to create a campaign
class CampaignCreate(BaseModel):
    name: str = Field(min_length=3, max_length=80)
    cluster_id: int
    channel: Literal["EMAIL", "PUSH"]
    # Share of the audience that gets no message
    control_share: float = Field(default=0.20, ge=0, le=0.5)
    # Leave empty to use the hypothesis written for the group in Phase 2
    hypothesis: str | None = Field(default=None, max_length=500)


# The JSON to add one message variant
class VariantCreate(BaseModel):
    label: Literal["A", "B", "C"]
    offer_id: str
    language: Literal["English", "Hindi"]
    subject: str | None = Field(default=None, max_length=150)
    body: str = Field(min_length=1, max_length=1500)


def fail(code: int, message: str, reasons=()):
    # One error shape for every refusal: a message and the reason codes
    raise HTTPException(code, {"message": message, "reasons": list(reasons)})


def load_campaign(conn, campaign_id: str):
    # One campaign, or a 404
    row = conn.execute(text("SELECT * FROM campaign.campaigns WHERE campaign_id = :c"), {"c": campaign_id}).first()
    if row is None:
        fail(404, "Campaign not found")
    return row


def group_size(conn, campaign) -> int:
    # How many customers are in the campaign's group
    return conn.execute(text("SELECT count(*) FROM segments.assignments WHERE cluster_run_id = :r AND cluster_id = :g"),
                        {"r": campaign.cluster_run_id, "g": campaign.cluster_id}).scalar_one()


def run_flow(conn, action: str, campaign_id: str, user: dict, step):
    """Run a flow step. A refusal undoes its partial changes and is written to the audit log."""
    try:
        # A savepoint, so a refusal in the middle undoes everything the step did
        with conn.begin_nested():
            return step()
    except FlowError as error:
        # Saved on its own connection, so it survives the undo
        record(action, "BLOCKED", None, user["user_id"], user["role"].value, reason_code=(error.reasons or ["REFUSED"])[0],
               entity_type="campaign", entity_id=campaign_id, detail={"message": error.message, "reasons": error.reasons})
        fail(error.status, error.message, error.reasons)


# Answer GET /campaigns
@router.get("")
def list_campaigns(user: dict = Depends(current_user), conn=Depends(get_conn)):
    rows = conn.execute(text("SELECT campaign_id, name, status, cluster_id, channel, mode, created_by, created_at "
                             "FROM campaign.campaigns ORDER BY created_at DESC")).mappings().all()
    return [{**row, "group": profiling.PROFILES[row["cluster_id"]]["name"]} for row in rows]


def new_campaign_id() -> str:
    # Random. Only the lab setup script replaces this, to recreate the recorded experiments
    return f"CMP-{uuid.uuid4().hex[:8]}"


# Answer POST /campaigns
@router.post("", status_code=201)
def create_campaign(body: CampaignCreate, user: dict = Depends(require_roles(*EDITORS)), conn=Depends(get_tx)):
    # Only the groups profiled in Phase 2 exist
    if body.cluster_id not in profiling.PROFILES:
        fail(422, "Unknown customer group", ["UNKNOWN_CLUSTER"])
    profile = profiling.PROFILES[body.cluster_id]
    campaign_id, trace_id = new_campaign_id(), new_trace_id()
    conn.execute(text(
        "INSERT INTO campaign.campaigns (campaign_id, name, cluster_run_id, cluster_id, hypothesis, channel, "
        "control_share, created_by, trace_id) VALUES (:id, :name, :run, :cluster, :hyp, :channel, :control, :by, :trace)"),
        {"id": campaign_id, "name": body.name, "run": profiling.NAMED_RUN, "cluster": body.cluster_id,
         "hyp": body.hypothesis or profile["hypothesis"], "channel": body.channel,
         "control": body.control_share, "by": user["user_id"], "trace": trace_id})
    record("CREATE_CAMPAIGN", "ALLOWED", trace_id, user["user_id"], user["role"].value,
           entity_type="campaign", entity_id=campaign_id, detail={"group": profile["name"], "channel": body.channel}, conn=conn)
    return {"campaign_id": campaign_id, "status": "DRAFT", "group": profile["name"],
            "hypothesis": body.hypothesis or profile["hypothesis"], "trace_id": trace_id}


# Answer GET /campaigns/{campaign_id}
@router.get("/{campaign_id}")
def get_campaign(campaign_id: str, user: dict = Depends(current_user), conn=Depends(get_conn)):
    campaign = load_campaign(conn, campaign_id)
    variants = conn.execute(text("SELECT label, offer_id, language, subject, body FROM campaign.variants "
                                 "WHERE campaign_id = :c ORDER BY label"), {"c": campaign_id}).mappings().all()
    profile = profiling.PROFILES[campaign.cluster_id]
    return {**dict(campaign._mapping), "group": profile["name"], "group_profile": profile["profile"],
            "group_caution": profile["caution"], "group_size": group_size(conn, campaign),
            "variants": [dict(v) for v in variants]}


# Answer GET /campaigns/{campaign_id}/audience
@router.get("/{campaign_id}/audience")
def get_audience(campaign_id: str, user: dict = Depends(current_user), conn=Depends(get_conn)):
    # Worked out now from today's data; it is only frozen when the campaign is approved
    return audience_report(conn, load_campaign(conn, campaign_id))


# Answer POST /campaigns/{campaign_id}/variants
@router.post("/{campaign_id}/variants", status_code=201)
def add_variant(campaign_id: str, body: VariantCreate, user: dict = Depends(require_roles(*EDITORS)), conn=Depends(get_tx)):
    campaign = load_campaign(conn, campaign_id)
    if campaign.status != "DRAFT":
        fail(409, f"Variants can only be changed while the campaign is a draft (it is {campaign.status})")
    # Refuse an unapproved offer or a copy that promises too much
    reasons = validate_variant(conn, body.offer_id, body.subject, body.body)
    if reasons:
        fail(422, "This offer or message is not allowed", reasons)
    try:
        # A savepoint, so a duplicate label does not spoil the transaction
        with conn.begin_nested():
            conn.execute(text(
                "INSERT INTO campaign.variants (variant_id, campaign_id, label, offer_id, language, subject, body) "
                "VALUES (:id, :c, :label, :offer, :lang, :subject, :body)"),
                {"id": f"{campaign_id}-{body.label}", "c": campaign_id, "label": body.label, "offer": body.offer_id,
                 "lang": body.language, "subject": body.subject, "body": body.body})
    except IntegrityError:
        fail(409, f"Variant {body.label} already exists")
    record("ADD_VARIANT", "ALLOWED", None, user["user_id"], user["role"].value, entity_type="campaign",
           entity_id=campaign_id, detail={"label": body.label, "offer_id": body.offer_id}, conn=conn)
    return {"campaign_id": campaign_id, "variant": body.label}


# Answer DELETE /campaigns/{campaign_id}/variants/{label}
@router.delete("/{campaign_id}/variants/{label}")
def delete_variant(campaign_id: str, label: str, user: dict = Depends(require_roles(*EDITORS)), conn=Depends(get_tx)):
    campaign = load_campaign(conn, campaign_id)
    if campaign.status != "DRAFT":
        fail(409, f"Variants can only be changed while the campaign is a draft (it is {campaign.status})")
    removed = conn.execute(text("DELETE FROM campaign.variants WHERE campaign_id = :c AND label = :l"),
                           {"c": campaign_id, "l": label}).rowcount
    if removed == 0:
        fail(404, "Variant not found")
    record("DELETE_VARIANT", "ALLOWED", None, user["user_id"], user["role"].value, entity_type="campaign",
           entity_id=campaign_id, detail={"label": label}, conn=conn)
    return {"campaign_id": campaign_id, "deleted": label}


# Answer POST /campaigns/{campaign_id}/request-approval
@router.post("/{campaign_id}/request-approval")
def request_approval(campaign_id: str, user: dict = Depends(require_roles(Role.MANAGER)), conn=Depends(get_tx)):
    campaign = load_campaign(conn, campaign_id)
    if campaign.status != "DRAFT":
        fail(409, f"Only a draft can be sent for approval (it is {campaign.status})")
    variants = conn.execute(text("SELECT label, offer_id, subject, body FROM campaign.variants WHERE campaign_id = :c "
                                 "ORDER BY label"), {"c": campaign_id}).all()
    # An A/B test needs both messages
    reasons = [f"MISSING_VARIANT_{label}" for label in ("A", "B") if label not in {v.label for v in variants}]
    # Offers and copy are checked again now, in case stock or dates changed since they were added
    reasons += campaign_flow.variant_problems(conn, campaign_id)
    # There must be someone to contact
    if audience_report(conn, campaign)["eligible"] == 0:
        reasons.append("NO_ELIGIBLE_AUDIENCE")
    if reasons:
        fail(422, "The campaign is not ready for approval", reasons)
    approval_id, trace_id = f"APR-{uuid.uuid4().hex[:8]}", new_trace_id()
    try:
        conn.execute(text("INSERT INTO campaign.approvals (approval_id, campaign_id, requested_by, trace_id) "
                          "VALUES (:a, :c, :by, :t)"),
                     {"a": approval_id, "c": campaign_id, "by": user["user_id"], "t": trace_id})
        conn.execute(text("UPDATE campaign.campaigns SET status = 'PENDING_APPROVAL' WHERE campaign_id = :c"),
                     {"c": campaign_id})
    except DBAPIError as error:
        # The database's own lifecycle rules refused the change
        fail(409, str(error.orig).splitlines()[0])
    record("REQUEST_APPROVAL", "ALLOWED", trace_id, user["user_id"], user["role"].value, entity_type="campaign",
           entity_id=campaign_id, detail={"approval_id": approval_id}, conn=conn)
    return {"campaign_id": campaign_id, "approval_id": approval_id, "status": "PENDING_APPROVAL", "trace_id": trace_id}


# The JSON for a decision
class Decision(BaseModel):
    note: str | None = Field(default=None, max_length=500)


# The JSON to recheck the audience
class RecheckRequest(BaseModel):
    # Leave empty to check as at the experiment start
    at: datetime | None = None


# Answer POST /campaigns/{campaign_id}/approve
@router.post("/{campaign_id}/approve")
def approve_campaign(campaign_id: str, body: Decision, user: dict = Depends(require_roles(Role.APPROVER)), conn=Depends(get_tx)):
    campaign, trace_id = load_campaign(conn, campaign_id), new_trace_id()
    result = run_flow(conn, "APPROVE_CAMPAIGN", campaign_id, user, lambda: campaign_flow.approve(conn, campaign, user, body.note, trace_id))
    record("APPROVE_CAMPAIGN", "ALLOWED", trace_id, user["user_id"], user["role"].value, entity_type="campaign",
           entity_id=campaign_id, detail={"approval_id": result["approval_id"], "eligible": result["eligible"]}, conn=conn)
    return {**result, "campaign_id": campaign_id, "trace_id": trace_id}


# Answer POST /campaigns/{campaign_id}/reject
@router.post("/{campaign_id}/reject")
def reject_campaign(campaign_id: str, body: Decision, user: dict = Depends(require_roles(Role.APPROVER)), conn=Depends(get_tx)):
    campaign, trace_id = load_campaign(conn, campaign_id), new_trace_id()
    # A rejection must say why
    if not body.note or len(body.note.strip()) < 3:
        fail(422, "Say why the campaign is rejected", ["NOTE_REQUIRED"])
    if campaign.status != "PENDING_APPROVAL":
        fail(409, f"Only a campaign waiting for approval can be rejected (it is {campaign.status})")
    conn.execute(text("UPDATE campaign.approvals SET status = 'REJECTED', decided_by = :by, decided_at = now(), decision_note = :note "
                      "WHERE campaign_id = :c AND status = 'PENDING'"), {"by": user["user_id"], "note": body.note, "c": campaign_id})
    conn.execute(text("UPDATE campaign.campaigns SET status = 'REJECTED' WHERE campaign_id = :c"), {"c": campaign_id})
    record("REJECT_CAMPAIGN", "ALLOWED", trace_id, user["user_id"], user["role"].value, entity_type="campaign",
           entity_id=campaign_id, detail={"note": body.note}, conn=conn)
    return {"campaign_id": campaign_id, "status": "REJECTED", "trace_id": trace_id}


# Answer POST /campaigns/{campaign_id}/revise
@router.post("/{campaign_id}/revise")
def revise_campaign(campaign_id: str, user: dict = Depends(require_roles(*EDITORS)), conn=Depends(get_tx)):
    campaign = load_campaign(conn, campaign_id)
    if campaign.status != "REJECTED":
        fail(409, f"Only a rejected campaign can be revised (it is {campaign.status})")
    # Back to a draft, so it can be edited and sent for approval again
    conn.execute(text("UPDATE campaign.campaigns SET status = 'DRAFT' WHERE campaign_id = :c"), {"c": campaign_id})
    record("REVISE_CAMPAIGN", "ALLOWED", None, user["user_id"], user["role"].value, entity_type="campaign", entity_id=campaign_id, conn=conn)
    return {"campaign_id": campaign_id, "status": "DRAFT"}


# Answer GET /campaigns/{campaign_id}/approval
@router.get("/{campaign_id}/approval")
def get_approval(campaign_id: str, user: dict = Depends(current_user), conn=Depends(get_conn)):
    load_campaign(conn, campaign_id)
    rows = conn.execute(text("SELECT approval_id, status, requested_by, requested_at, decided_by, decided_at, decision_note, frozen "
                             "FROM campaign.approvals WHERE campaign_id = :c ORDER BY requested_at"), {"c": campaign_id}).mappings().all()
    return [dict(row) for row in rows]


# Answer POST /campaigns/{campaign_id}/recheck
@router.post("/{campaign_id}/recheck")
def recheck_campaign(campaign_id: str, body: RecheckRequest, user: dict = Depends(require_roles(Role.MANAGER, Role.APPROVER)),
                     conn=Depends(get_tx)):
    campaign, trace_id = load_campaign(conn, campaign_id), new_trace_id()
    # Only an approved campaign has a frozen audience to check
    if campaign.status not in ("APPROVED", "SCHEDULED", "RUNNING", "PAUSED"):
        fail(409, f"There is no frozen audience to check (the campaign is {campaign.status})")
    at = business_time(body.at) if body.at else experiment_start(conn)
    result = campaign_flow.recheck(conn, campaign, at, trace_id)
    record("RECHECK_AUDIENCE", "ALLOWED", trace_id, user["user_id"], user["role"].value, entity_type="campaign",
           entity_id=campaign_id, detail=result, conn=conn)
    return {**result, "campaign_id": campaign_id, "trace_id": trace_id}


# Answer POST /campaigns/{campaign_id}/schedule
@router.post("/{campaign_id}/schedule")
def schedule_campaign(campaign_id: str, user: dict = Depends(require_roles(Role.MANAGER)), conn=Depends(get_tx)):
    campaign, trace_id = load_campaign(conn, campaign_id), new_trace_id()
    # Nothing can be scheduled without approval
    if campaign.status != "APPROVED":
        fail(409, f"Only an approved campaign can be scheduled (it is {campaign.status})")
    # Offers, stock and copy are checked once more just before the send
    problems = campaign_flow.variant_problems(conn, campaign_id)
    if problems:
        # Blocked, not failed: the campaign stops safely and the reasons are kept
        conn.execute(text("UPDATE campaign.campaigns SET status = 'BLOCKED' WHERE campaign_id = :c"), {"c": campaign_id})
        record("SCHEDULE_CAMPAIGN", "BLOCKED", trace_id, user["user_id"], user["role"].value, reason_code=problems[0],
               entity_type="campaign", entity_id=campaign_id, detail={"reasons": problems}, conn=conn)
        return {"campaign_id": campaign_id, "status": "BLOCKED", "reasons": problems, "trace_id": trace_id}
    # Customers who opted out or were suppressed since the freeze are skipped
    result = campaign_flow.recheck(conn, campaign, experiment_start(conn), trace_id)
    conn.execute(text("UPDATE campaign.campaigns SET status = 'SCHEDULED' WHERE campaign_id = :c"), {"c": campaign_id})
    record("SCHEDULE_CAMPAIGN", "ALLOWED", trace_id, user["user_id"], user["role"].value, entity_type="campaign",
           entity_id=campaign_id, detail=result, conn=conn)
    return {"campaign_id": campaign_id, "status": "SCHEDULED", **result, "trace_id": trace_id}


# A second router, for the approved offer catalogue (read-only)
offers_router = APIRouter(prefix="/offers", tags=["offers"])


# Answer GET /offers
@offers_router.get("")
def list_offers(user: dict = Depends(current_user), conn=Depends(get_conn)):
    # The offers a variant may use, with their terms
    rows = conn.execute(text("SELECT offer_id, category, offer_type, discount_pct, discount_cap_inr, min_basket_inr, valid_until "
                             "FROM source.offer_catalog ORDER BY offer_id")).mappings().all()
    return [dict(row) for row in rows]
