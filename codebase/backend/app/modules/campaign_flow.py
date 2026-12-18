"""What happens to a campaign between draft and send: checks, approval, freezing and the recheck.

The routes in app/routers/campaigns.py call these functions. They raise FlowError for any refusal,
and the route turns that into an error response and undoes the partial changes.
"""
# Makes a fingerprint of each approved message
import hashlib
# Turns the frozen record into text for the database
import json
# Date and time tools
from datetime import timedelta
# Used to count customers per exclusion reason
from collections import Counter

# text() marks a string as SQL
from sqlalchemy import text

# Offer, copy, stock and budget checks (step 2)
from app.modules import offers
# Eligibility for a whole group at once (step 1)
from app.modules.eligibility import business_time, eligibility_many
# The planning rule for a testable group (Phase 2 step 3)
from app.modules.analytics.group_sizes import ARM_SHARE, MIN_PER_ARM

# Every offer must stay valid this long after the experiment starts (the 14-day maturity window)
OFFER_MUST_LAST = timedelta(days=14)
# Assumption: this share of customers who get a message will use the offer. Not measured: it only sizes the budget.
ASSUMED_REDEMPTION_RATE = 0.15


class FlowError(Exception):
    """A refusal with an HTTP status, a message and reason codes."""

    def __init__(self, status: int, message: str, reasons=()):
        super().__init__(message)
        self.status, self.message, self.reasons = status, message, list(reasons)


def experiment_start(conn):
    # The simulated business clock starts here
    return conn.execute(text("SELECT audit.experiment_start()")).scalar_one()


def group_members(conn, campaign) -> list[str]:
    # The customers in the campaign's group, in a fixed order
    return list(conn.execute(text(
        "SELECT customer_id FROM segments.assignments WHERE cluster_run_id = :r AND cluster_id = :g ORDER BY customer_id"),
        {"r": campaign.cluster_run_id, "g": campaign.cluster_id}).scalars())


def audience_report(conn, campaign) -> dict:
    """Who in the group can be contacted, and why the others cannot."""
    members = group_members(conn, campaign)
    # The same rules every other part of the system uses
    answers = eligibility_many(members, campaign.channel, experiment_start(conn), campaign.mode, conn)
    eligible = sum(1 for answer in answers.values() if answer.allowed)
    reasons = Counter(code for answer in answers.values() for code in answer.reasons)
    # Customers per test arm, if arms are the planned share of the eligible customers
    per_arm = int(eligible * ARM_SHARE)
    return {"members": len(members), "eligible": eligible, "excluded": len(members) - eligible,
            "exclusion_reasons": dict(reasons), "per_arm": per_arm,
            "small_group_warning": per_arm < MIN_PER_ARM}


def validate_variant(conn, offer_id: str, subject: str | None, body: str) -> list[str]:
    """Reason codes why this offer or copy may not be used; empty if fine."""
    start = experiment_start(conn)
    # The offer must be approved, in date through the maturity window, and in stock
    reasons = list(offers.check_offer(offer_id, start, until=start + OFFER_MUST_LAST, conn=conn).reasons)
    # The copy must not promise more than the offer gives; the subject counts as copy too
    if "UNKNOWN_OFFER" not in reasons:
        reasons += offers.check_copy(f"{subject or ''} {body}", offer_id, conn=conn).reasons
    return reasons


def load_variants(conn, campaign_id: str):
    # The campaign's messages, A first
    return conn.execute(text("SELECT label, offer_id, language, subject, body FROM campaign.variants "
                             "WHERE campaign_id = :c ORDER BY label"), {"c": campaign_id}).all()


def variant_problems(conn, campaign_id: str) -> list[str]:
    """Check every variant's offer, stock and copy again. Codes are prefixed with the variant label."""
    return [f"{v.label}:{code}" for v in load_variants(conn, campaign_id)
            for code in validate_variant(conn, v.offer_id, v.subject, v.body)]


def estimate_budget(eligible: int, control_share: float, variants) -> list[tuple[str, str, float]]:
    """(label, offer_id, rupees to set aside) for each variant whose offer costs money.

    `variants` is a list of (label, offer_id, offer catalogue row).

    Customers who get a message are the eligible ones minus the no-message share, split evenly across
    variants. Assume ASSUMED_REDEMPTION_RATE of them use the offer, each at the offer's cap plus any
    shipping subsidy. Information-only offers cost nothing.
    """
    per_variant = eligible * (1 - control_share) / len(variants)
    plan = []
    for label, offer_id, offer in variants:
        cost_each = float(offer.discount_cap_inr) + float(offer.shipping_subsidy_inr)
        if cost_each > 0:
            plan.append((label, offer_id, round(per_variant * ASSUMED_REDEMPTION_RATE * cost_each, 2)))
    return plan


def approve(conn, campaign, user: dict, note: str | None, trace_id: str) -> dict:
    """Check everything once more, then freeze the copy, offers and audience and mark the campaign approved."""
    if campaign.status != "PENDING_APPROVAL":
        raise FlowError(409, f"Only a campaign waiting for approval can be approved (it is {campaign.status})")
    approval = conn.execute(text("SELECT approval_id FROM campaign.approvals WHERE campaign_id = :c AND status = 'PENDING'"),
                            {"c": campaign.campaign_id}).first()
    if approval is None:
        raise FlowError(409, "There is no open approval request")

    # Offers, stock and copy are checked again: they may have changed since the request
    variants = load_variants(conn, campaign.campaign_id)
    problems = variant_problems(conn, campaign.campaign_id)
    if problems:
        raise FlowError(422, "An offer or message is no longer allowed", problems)

    # Freeze the audience: everyone in the group, with their eligibility and any exclusion reasons
    members = group_members(conn, campaign)
    answers = eligibility_many(members, campaign.channel, experiment_start(conn), campaign.mode, conn)
    eligible = sum(1 for answer in answers.values() if answer.allowed)
    if eligible == 0:
        raise FlowError(422, "Nobody in the audience can be contacted", ["NO_ELIGIBLE_AUDIENCE"])

    # Set the offer budget aside, within the overall limit
    offer_rows = {o.offer_id: o for o in conn.execute(text("SELECT * FROM source.offer_catalog"))}
    costed = [(v.label, v.offer_id, offer_rows[v.offer_id]) for v in variants]
    commitments = []
    for label, offer_id, amount in estimate_budget(eligible, float(campaign.control_share), costed):
        result = offers.commit_budget(campaign.campaign_id, offer_id, amount, trace_id, campaign.mode, conn)
        if not result.ok:
            raise FlowError(422, "Not enough budget for this campaign", [f"{label}:{code}" for code in result.reasons])
        commitments.append({"variant": label, "commitment_id": result.reference, "amount_inr": amount})

    # Freeze each message exactly as approved
    frozen_variants = []
    for v in variants:
        version = conn.execute(text("SELECT COALESCE(max(version), 0) + 1 FROM campaign.message_snapshots WHERE variant_id = :v"),
                               {"v": f"{campaign.campaign_id}-{v.label}"}).scalar_one()
        content = {"campaign_id": campaign.campaign_id, "label": v.label, "offer_id": v.offer_id,
                   "channel": campaign.channel, "language": v.language, "subject": v.subject, "body": v.body}
        content_hash = hashlib.sha256(json.dumps(content, sort_keys=True).encode("utf-8")).hexdigest()
        snapshot_id = f"SNP-{campaign.campaign_id}-{v.label}-v{version}"
        conn.execute(text(
            "INSERT INTO campaign.message_snapshots (snapshot_id, variant_id, version, offer_id, channel, language, subject, body, content_hash) "
            "VALUES (:s, :v, :ver, :offer, :channel, :lang, :subject, :body, :hash)"),
            {"s": snapshot_id, "v": f"{campaign.campaign_id}-{v.label}", "ver": version, "offer": v.offer_id,
             "channel": campaign.channel, "lang": v.language, "subject": v.subject, "body": v.body, "hash": content_hash})
        frozen_variants.append({"label": v.label, "snapshot_id": snapshot_id, "content_hash": content_hash,
                                "offer_id": v.offer_id, "language": v.language})
    # Freeze the audience
    conn.execute(text("INSERT INTO campaign.audience (campaign_id, customer_id, eligible, reasons) "
                      "VALUES (:c, :cust, :ok, :reasons)"),
                 [{"c": campaign.campaign_id, "cust": cid, "ok": answer.allowed, "reasons": list(answer.reasons)}
                  for cid, answer in answers.items()])

    # Everything that was approved, in one record
    frozen = {"campaign_id": campaign.campaign_id, "cluster_run_id": campaign.cluster_run_id,
              "cluster_id": campaign.cluster_id, "hypothesis": campaign.hypothesis, "channel": campaign.channel,
              "mode": campaign.mode, "control_share": float(campaign.control_share),
              "experiment_start": str(experiment_start(conn)), "variants": frozen_variants,
              "audience": {"members": len(members), "eligible": eligible,
                           "exclusion_reasons": dict(Counter(c for a in answers.values() for c in a.reasons))},
              "budget": {"commitments": commitments, "assumed_redemption_rate": ASSUMED_REDEMPTION_RATE}}
    conn.execute(text(
        "UPDATE campaign.approvals SET status = 'APPROVED', decided_by = :by, decided_at = now(), decision_note = :note, "
        "frozen = CAST(:frozen AS jsonb) WHERE approval_id = :a"),
        {"by": user["user_id"], "note": note, "frozen": json.dumps(frozen), "a": approval.approval_id})
    conn.execute(text("UPDATE campaign.campaigns SET status = 'APPROVED' WHERE campaign_id = :c"), {"c": campaign.campaign_id})
    return {"approval_id": approval.approval_id, "status": "APPROVED", "eligible": eligible,
            "variants": frozen_variants, "budget": commitments}


def recheck(conn, campaign, at, trace_id: str) -> dict:
    """Check the frozen audience again, as it stands at `at`. Customers can drop out but never join."""
    at = business_time(at)
    frozen = list(conn.execute(text("SELECT customer_id FROM campaign.audience WHERE campaign_id = :c AND eligible ORDER BY customer_id"),
                               {"c": campaign.campaign_id}).scalars())
    now = eligibility_many(frozen, campaign.channel, at, campaign.mode, conn)
    dropped = {cid: answer.reasons for cid, answer in now.items() if not answer.allowed}
    if dropped:
        conn.execute(text("INSERT INTO campaign.audience_rechecks (campaign_id, customer_id, reasons, checked_for, trace_id) "
                          "VALUES (:c, :cust, :reasons, :at, :t)"),
                     [{"c": campaign.campaign_id, "cust": cid, "reasons": list(reasons), "at": at, "t": trace_id}
                      for cid, reasons in dropped.items()])
    return {"frozen_eligible": len(frozen), "still_eligible": len(frozen) - len(dropped), "dropped": len(dropped),
            "dropped_reasons": dict(Counter(code for reasons in dropped.values() for code in reasons)),
            "checked_for": str(at)}
