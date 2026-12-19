"""The pre-registered experiment plan: written down and frozen before anyone is assigned or any outcome exists.

A plan has versions. A draft may be edited; a frozen plan never changes (the database refuses it),
so a change means a new version. The plan names the thresholds and the analysis method in advance,
so the result cannot be bent to fit afterwards.
"""
# Makes a fingerprint of the plan and of the customer list
import hashlib
# Turns plan fields into text for hashing and for the database
import json
# Date and time tools
from datetime import timedelta

# text() marks a string as SQL
from sqlalchemy import text

# The refusal type and the business clock, shared with the campaign flow
from app.modules.campaign_flow import FlowError, experiment_start

# The fixed random seed agreed for this project (the experiment start date)
DEFAULT_SEED = 20260105
# Share of eligible customers per arm: two messages, a no-message control, and an untouched rollout pool
DEFAULT_SPLIT = {"A": 0.20, "B": 0.20, "CONTROL": 0.20, "POOL": 0.40}
# The arms in a fixed order, so counts and tables always read the same way
ARMS = ("A", "B", "CONTROL", "POOL")
# Settings written into every plan unless the caller changes them before the freeze
DEFAULTS = {
    # The smallest gain per customer (INR) that is worth acting on
    "practical_effect_inr": 25.00,
    # A variant may not lose more than this per customer against control (INR)
    "guardrail_inr": 5.00,
    # 95% intervals
    "confidence_level": 0.950,
    # Fewer customers than this in an arm means the group cannot be tested (same rule as Phase 2)
    "min_n_per_arm": 100,
    # A split that would happen by chance less than 1 time in 1,000 is flagged as a sample-ratio mismatch
    "srm_p_cutoff": 0.001,
    # Purchases count for 7 days after the message
    "purchase_window_days": 7,
    # Refunds and returns are allowed to settle for 14 days
    "maturity_days": 14,
    # Several variants and groups are compared, so p-values are corrected in a stated way
    "multiple_testing": "HOLM",
}
# Written before the outcomes exist: how the primary and companion metrics will be analysed
ANALYSIS_METHOD = (
    "Primary: retained contribution per customer (zeros and negatives included), difference versus control, "
    "95% bootstrap interval (10,000 resamples, seed from the plan). Companion: retained-purchase rate, "
    "two-proportion test versus control. One fixed look at maturity; earlier looks are labelled interim and "
    "cannot call a winner. Several variants and groups: Holm correction across all comparisons."
)
# The settings a caller may change on a draft (everything else comes from the campaign)
EDITABLE = set(DEFAULTS) | {"seed", "split"}


def experiment_id_for(campaign_id: str) -> str:
    # One experiment per campaign
    return f"EXP-{campaign_id}"


def fingerprint(customer_ids) -> str:
    # A short SHA-256 of the sorted customer list: proves later which customers were in the snapshot
    return hashlib.sha256("\n".join(sorted(customer_ids)).encode()).hexdigest()


def validate_split(split: dict) -> None:
    """A split must name exactly the four arms and add up to 1."""
    # Same keys as ARMS, nothing missing and nothing extra
    if set(split) != set(ARMS):
        raise FlowError(422, "The split must name arms A, B, CONTROL and POOL", ["BAD_SPLIT"])
    # No negative shares, and the total must be 1 (allowing for tiny decimal error)
    if any(share < 0 for share in split.values()) or abs(sum(split.values()) - 1) > 1e-9:
        raise FlowError(422, "The split must add up to 1 with no negative shares", ["BAD_SPLIT"])


def eligible_customers(conn, campaign_id: str) -> list[str]:
    # The frozen audience's eligible customers. Later opt-outs are NOT removed: they keep their arm
    return list(conn.execute(text(
        "SELECT customer_id FROM campaign.audience WHERE campaign_id = :c AND eligible ORDER BY customer_id"),
        {"c": campaign_id}).scalars())


def plan_hash(row: dict) -> str:
    # Fingerprint of every pre-registered field, so any later change is detectable
    return hashlib.sha256(json.dumps(row, sort_keys=True, default=str).encode()).hexdigest()


def create_plan(conn, campaign, user: dict, trace_id: str, settings: dict | None = None) -> dict:
    """Write a new draft plan version for an approved campaign."""
    # Only an approved (or scheduled) campaign has a frozen audience and frozen messages
    if campaign.status not in ("APPROVED", "SCHEDULED"):
        raise FlowError(409, "The campaign must be approved before an experiment is planned", ["CAMPAIGN_NOT_APPROVED"])
    # Only the settings we know about may be changed
    settings = settings or {}
    unknown = set(settings) - EDITABLE
    if unknown:
        raise FlowError(422, f"Unknown plan settings: {sorted(unknown)}", ["UNKNOWN_SETTING"])
    # Defaults first, then the caller's changes on top
    chosen = {**DEFAULTS, "seed": DEFAULT_SEED, "split": dict(DEFAULT_SPLIT), **settings}
    # The control share in the campaign must agree with the split, so the two cannot disagree silently
    validate_split(chosen["split"])
    if abs(chosen["split"]["CONTROL"] - float(campaign.control_share)) > 1e-9:
        raise FlowError(422, "The split's CONTROL share must equal the campaign's control share", ["CONTROL_MISMATCH"])
    # The next version number for this experiment
    experiment_id = experiment_id_for(campaign.campaign_id)
    version = conn.execute(text("SELECT COALESCE(MAX(version), 0) + 1 FROM experiment.plans WHERE experiment_id = :e"),
                           {"e": experiment_id}).scalar_one()
    # A new version cannot be written while an earlier one is still a draft: finish or delete it first
    if conn.execute(text("SELECT count(*) FROM experiment.plans WHERE experiment_id = :e AND status = 'DRAFT'"),
                    {"e": experiment_id}).scalar_one():
        raise FlowError(409, "An earlier draft of this plan is still open", ["DRAFT_EXISTS"])
    # The approved messages, copied from the approval record so the plan carries them
    frozen = conn.execute(text("SELECT frozen FROM campaign.approvals WHERE campaign_id = :c AND status = 'APPROVED' "
                               "ORDER BY decided_at DESC LIMIT 1"), {"c": campaign.campaign_id}).scalar_one_or_none()
    if frozen is None:
        raise FlowError(409, "The campaign has no approved record", ["NO_APPROVAL_RECORD"])
    # Who is in the experiment: the frozen eligible audience, with a fingerprint of the list
    customers = eligible_customers(conn, campaign.campaign_id)
    population = {"eligible": len(customers), "fingerprint": fingerprint(customers),
                  "excluded": frozen["audience"]["members"] - frozen["audience"]["eligible"]}
    # The grouping run's method version
    model_version = conn.execute(text("SELECT cluster_model_version FROM segments.cluster_runs WHERE cluster_run_id = :r"),
                                 {"r": campaign.cluster_run_id}).scalar_one()
    # The business clock: the first message, and the one fixed look after the maturity window
    starts = experiment_start(conn)
    analysis_at = starts + timedelta(days=int(chosen["maturity_days"]))
    # The bundle: messages, offers and channel exactly as approved
    bundle = {"channel": campaign.channel, "mode": str(campaign.mode), "variants": frozen["variants"]}
    # Save the draft
    conn.execute(text(
        "INSERT INTO experiment.plans (experiment_id, version, campaign_id, cluster_run_id, cluster_id, cluster_model_version, "
        "seed, split, primary_metric, companion_metric, practical_effect_inr, guardrail_inr, confidence_level, min_n_per_arm, "
        "srm_p_cutoff, purchase_window_days, maturity_days, starts_at, analysis_at, analysis_method, multiple_testing, "
        "population, bundle, created_by, trace_id) VALUES (:e, :v, :c, :run, :g, :mv, :seed, CAST(:split AS jsonb), "
        "'retained_contribution_per_customer', 'retained_purchase_per_customer', :eff, :guard, :conf, :minn, :srm, :pw, :mat, "
        ":starts, :at, :method, :mt, CAST(:pop AS jsonb), CAST(:bundle AS jsonb), :by, :trace)"),
        {"e": experiment_id, "v": version, "c": campaign.campaign_id, "run": campaign.cluster_run_id, "g": campaign.cluster_id,
         "mv": model_version, "seed": chosen["seed"], "split": json.dumps(chosen["split"]), "eff": chosen["practical_effect_inr"],
         "guard": chosen["guardrail_inr"], "conf": chosen["confidence_level"], "minn": chosen["min_n_per_arm"],
         "srm": chosen["srm_p_cutoff"], "pw": chosen["purchase_window_days"], "mat": chosen["maturity_days"],
         "starts": starts, "at": analysis_at, "method": ANALYSIS_METHOD, "mt": chosen["multiple_testing"],
         "pop": json.dumps(population), "bundle": json.dumps(bundle), "by": user["user_id"], "trace": trace_id})
    return {"experiment_id": experiment_id, "version": version, "status": "DRAFT"}


def get_plan(conn, experiment_id: str, version: int | None = None) -> dict | None:
    """One plan version (the latest if none is named) as a plain dictionary."""
    row = conn.execute(text(
        "SELECT * FROM experiment.plans WHERE experiment_id = :e AND (CAST(:v AS integer) IS NULL OR version = CAST(:v AS integer)) "
        "ORDER BY version DESC LIMIT 1"), {"e": experiment_id, "v": version}).mappings().first()
    return dict(row) if row else None


def update_draft(conn, experiment_id: str, version: int, settings: dict) -> None:
    """Change settings on a draft. A frozen plan is refused by the database."""
    # Only known settings
    unknown = set(settings) - EDITABLE
    if unknown:
        raise FlowError(422, f"Unknown plan settings: {sorted(unknown)}", ["UNKNOWN_SETTING"])
    plan = get_plan(conn, experiment_id, version)
    if plan is None:
        raise FlowError(404, "No such plan", ["UNKNOWN_PLAN"])
    # Say it clearly here too, before the database would refuse
    if plan["status"] == "FROZEN":
        raise FlowError(409, "The plan is frozen: write a new version instead", ["PLAN_FROZEN"])
    if "split" in settings:
        validate_split(settings["split"])
    for name, value in settings.items():
        # Column names come from the EDITABLE allow-list above, never from the caller's text
        column = name
        if name == "split":
            value = json.dumps(value)
        conn.execute(text(f"UPDATE experiment.plans SET {column} = {'CAST(:v AS jsonb)' if name == 'split' else ':v'} "
                          "WHERE experiment_id = :e AND version = :ver"), {"v": value, "e": experiment_id, "ver": version})
    # If the maturity window changed, the analysis time moves with it
    if "maturity_days" in settings:
        conn.execute(text("UPDATE experiment.plans SET analysis_at = starts_at + make_interval(days => maturity_days) "
                          "WHERE experiment_id = :e AND version = :ver"), {"e": experiment_id, "ver": version})


def freeze_plan(conn, experiment_id: str, version: int, user: dict) -> dict:
    """Freeze a draft: from now on it cannot change, and assignments may be made."""
    plan = get_plan(conn, experiment_id, version)
    if plan is None:
        raise FlowError(404, "No such plan", ["UNKNOWN_PLAN"])
    if plan["status"] == "FROZEN":
        raise FlowError(409, "The plan is already frozen", ["PLAN_FROZEN"])
    # The fingerprint covers every pre-registered field (not who or when)
    skip = {"status", "created_at", "frozen_by", "frozen_at", "plan_hash", "trace_id", "created_by"}
    digest = plan_hash({k: v for k, v in plan.items() if k not in skip})
    conn.execute(text("UPDATE experiment.plans SET status = 'FROZEN', frozen_by = :by, frozen_at = now(), plan_hash = :h "
                      "WHERE experiment_id = :e AND version = :v"),
                 {"by": user["user_id"], "h": digest, "e": experiment_id, "v": version})
    return {"experiment_id": experiment_id, "version": version, "status": "FROZEN", "plan_hash": digest}
