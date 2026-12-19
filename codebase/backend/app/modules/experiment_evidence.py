"""Write the Phase 4 evidence files from the real data and the real API.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.experiment_evidence

It writes four files in evidence/. The whole walkthrough runs inside a transaction that is rolled back at the
end, so no campaign, plan or assignment is saved. Refusals are logged on their own connection, so those audit
rows are copied into the evidence and then removed.
"""
# Finds trace IDs inside error text
import re
# Turns the API answers into readable text
import json
# Path handles file locations
from pathlib import Path

# A fake browser that calls the app without starting a server
from fastapi.testclient import TestClient
# text() marks a string as SQL
from sqlalchemy import text

# Role names and tokens, to sign in as each role
from app.core.security import Role, create_token
# The two connection dependencies the routes use
from app.db.deps import get_conn, get_tx
# The shared database connection
from app.db.session import engine
# The real application
from app.main import app
# The group names from Phase 2, and the Markdown table helper
from app.modules.analytics.choose_k import markdown
from app.modules.analytics.profiling import PROFILES
# The experiment engine
from app.modules.experiment import assign, diagnostics, plans

import pandas as pd

# The project's evidence folder (overridable so a trial run can write elsewhere)
EVIDENCE = Path(__file__).resolve().parents[4] / "evidence"
# Campaign and experiment IDs made during the run, and trace IDs of refusals, so their audit rows can be removed
MADE_IDS, TRACES = [], []


def show(value) -> str:
    # A JSON block for the Markdown file
    return "```json\n" + json.dumps(value, indent=2, default=str) + "\n```"


def headers(role: Role) -> dict:
    # A signed-in user of the given role
    return {"Authorization": f"Bearer {create_token(role.value, role)}"}


def api(client, method, path, role, body=None, **kwargs):
    """Call the API as `role`; remember any trace ID in a refusal so its audit row can be removed later."""
    response = getattr(client, method)(path, headers=headers(role), **({"json": body} if body is not None else {}), **kwargs)
    TRACES.extend(re.findall(r"trc_[0-9a-f]+", response.text))
    return response


def approved_campaign(client, name: str, cluster_id: int) -> str:
    """Create a campaign with two variants for a group and get it approved, through the API."""
    campaign_id = api(client, "post", "/campaigns", Role.MANAGER, {"name": name, "cluster_id": cluster_id, "channel": "EMAIL"}).json()["campaign_id"]
    MADE_IDS.extend([campaign_id, f"EXP-{campaign_id}"])
    for label, offer, body in [("A", "OF05-D10", "Get 10% off Home Essentials."), ("B", "OF05-I", "New Home Essentials have arrived.")]:
        api(client, "post", f"/campaigns/{campaign_id}/variants", Role.MANAGER,
            {"label": label, "offer_id": offer, "language": "English", "subject": "Hello", "body": body})
    assert api(client, "post", f"/campaigns/{campaign_id}/request-approval", Role.MANAGER).status_code == 200
    approved = api(client, "post", f"/campaigns/{campaign_id}/approve", Role.APPROVER, {"note": "Phase 4 evidence"})
    assert approved.status_code == 200, approved.text
    return campaign_id


def run_experiment(client, campaign_id: str) -> str:
    # Plan, freeze and assign an experiment for an approved campaign; returns its ID
    made = api(client, "post", "/experiments", Role.MANAGER, {"campaign_id": campaign_id})
    assert made.status_code == 201, made.text
    experiment_id = made.json()["experiment_id"]
    assert api(client, "post", f"/experiments/{experiment_id}/versions/1/freeze", Role.MANAGER).status_code == 200
    assigned = api(client, "post", f"/experiments/{experiment_id}/versions/1/assign", Role.MANAGER)
    assert assigned.status_code == 200, assigned.text
    return experiment_id


def frozen_plan_file(client, conn, campaign_id: str) -> tuple[str, str]:
    """The plan, the refusals when someone tries to change it or assign early, and the new version."""
    made = api(client, "post", "/experiments", Role.MANAGER, {"campaign_id": campaign_id})
    experiment_id = made.json()["experiment_id"]
    steps = [("1. Manager writes a draft plan (defaults)", "POST /experiments", made.status_code, made.json())]

    def step(title, method, path, role, body=None):
        response = api(client, method, path, role, body)
        steps.append((title, f"{method.upper()} {path} as {role.value}", response.status_code, response.json()))
        return response

    step("2. Assigning customers before the plan is frozen: refused", "post", f"/experiments/{experiment_id}/versions/1/assign", Role.MANAGER)
    step("3. Analyst tries to freeze: refused (manager only)", "post", f"/experiments/{experiment_id}/versions/1/freeze", Role.ANALYST)
    step("4. Manager freezes the plan", "post", f"/experiments/{experiment_id}/versions/1/freeze", Role.MANAGER)
    step("5. Analyst tries to change the frozen plan: refused", "patch", f"/experiments/{experiment_id}/versions/1", Role.ANALYST,
         {"settings": {"practical_effect_inr": 1}})
    try:
        with conn.begin_nested():
            conn.execute(text("UPDATE experiment.plans SET practical_effect_inr = 1 WHERE experiment_id = :e"), {"e": experiment_id})
        database_answer = "NOT REFUSED (a problem)"
    except Exception as error:
        database_answer = str(error.orig).splitlines()[0]
    step("6. A change is made as a new version instead (version 2, a draft)", "post", "/experiments", Role.MANAGER,
         {"campaign_id": campaign_id, "settings": {"practical_effect_inr": 40}})
    plan = api(client, "get", f"/experiments/{experiment_id}", Role.VIEWER, params={"version": 1}).json()
    versions = api(client, "get", f"/experiments/{experiment_id}", Role.VIEWER).json()["versions"]

    out = ["# Frozen experiment plan", "",
           "A plan was written, frozen and then attacked through the real API. It ran inside a transaction that was rolled back afterwards. "
           "Every field the brief requires is in the frozen record below: cluster and feature version, the eligible-population snapshot "
           "(count and fingerprint), the approved messages and offers (the bundle), the primary metric, practical effect threshold, guardrail, "
           "sample-size rule, seed, windows, uncertainty method and multiple-testing plan.", "",
           "## Frozen plan, version 1", "", show(plan["plan"]), "",
           "## Version history", "", markdown(pd.DataFrame(versions)), "",
           "## Attempts around the freeze", ""]
    for title, request, status, body in steps:
        out += [f"### {title}", "", f"`{request}` answered **{status}**", "", show(body), ""]
    out += ["## The database refuses the edit too", "", "Even a direct SQL `UPDATE` of the frozen plan fails:", "",
            f"```\n{database_answer}\n```", ""]
    return "\n".join(out), experiment_id


def manifest_and_proof(client, conn, big: str, small: str) -> tuple[str, str]:
    """The assignment manifest for two groups, and the re-run proof."""
    rows, parts = [], []
    for label, campaign_id in (("Engaged regulars", big), ("Browsers yet to buy", small)):
        experiment_id = run_experiment(client, campaign_id)
        found = api(client, "get", f"/experiments/{experiment_id}/versions/1/manifest", Role.VIEWER).json()
        rows.append({"group": label, "experiment": experiment_id, "customers": found["total"], **{f"arm {k}": v for k, v in found["arm_counts"].items()},
                     "seed": found["seed"], "assignment fingerprint": found["assignment_fingerprint"][:16] + "..."})
        parts.append((label, experiment_id, found))
    manifest = ["# Assignment manifest", "",
                "Customers were assigned inside their own group only (one campaign per group), using the frozen plan's seed. "
                "Arms are disjoint: each customer has exactly one row per experiment version (a database rule). CONTROL receives no message; "
                "POOL is untouched and excluded from test analysis. Rounding rule: every arm gets the whole part of its share; "
                "leftover customers go to the largest fractions, ties in the order A, B, CONTROL, POOL.", "",
                markdown(pd.DataFrame(rows)), ""]
    for label, experiment_id, found in parts:
        manifest += [f"## {label}: full manifest", "", show(found), ""]

    # Re-run proof for the big group
    label, experiment_id, found = parts[0]
    plan = plans.get_plan(conn, experiment_id, 1)
    customers = assign.stored_assignments(conn, experiment_id, 1)
    proof = api(client, "get", f"/experiments/{experiment_id}/versions/1/reproducibility", Role.VIEWER).json()
    shuffled = sorted(customers, key=lambda c: assign.draw_key(7, "shuffle", c))
    again = assign.assign_arms(shuffled, plan["split"], plan["seed"], experiment_id)
    other_seed = assign.assign_arms(list(customers), plan["split"], plan["seed"] + 1, experiment_id)
    moved = sum(1 for c in customers if other_seed[c] != customers[c])
    reproduce = ["# Re-run proof: same seed and configuration give identical assignments", "",
                 f"Experiment `{experiment_id}` ({label}, {len(customers)} customers, seed {plan['seed']}).", "",
                 "## 1. Redraw from the frozen plan alone (customers fed in reverse order)", "", show(proof), "",
                 "## 2. Redraw again with the customers in a different, scrambled order", "",
                 f"Identical for every customer: **{again == customers}** "
                 f"(fingerprint {assign.assignment_fingerprint(again)[:16]}... against saved {assign.assignment_fingerprint(customers)[:16]}...).", "",
                 "## 3. Control: change only the seed", "",
                 f"With seed {plan['seed'] + 1} instead, {moved} of {len(customers)} customers ({moved / len(customers):.0%}) land in a different arm. "
                 "So the match above is the seed doing its job, not an accident.", ""]
    return "\n".join(manifest), "\n".join(reproduce)


def srm_file(client, conn, big: str, small: str) -> str:
    """Split-ratio checks, small-group handling, peeking, and identical messages (SC22, SC08, SC09)."""
    big_id, small_id = f"EXP-{big}", f"EXP-{small}"
    out = ["# Experiment diagnostics: SRM, small groups, peeking and identical messages", "",
           "All results come from the real API and engine on the real groups, inside a rolled-back transaction.", ""]

    # SC22: sample ratio
    fresh = api(client, "post", f"/experiments/{big_id}/versions/1/diagnostics", Role.ANALYST).json()
    plan = plans.get_plan(conn, big_id, 1)
    lopsided = diagnostics.srm_check({"A": 300, "B": 150, "CONTROL": 222, "POOL": 441}, plan["split"], float(plan["srm_p_cutoff"]))
    noisy = diagnostics.srm_check({"A": 235, "B": 212, "CONTROL": 230, "POOL": 436}, plan["split"], float(plan["srm_p_cutoff"]))
    out += ["## SC22 uneven allocation: sample-ratio mismatch (SRM)", "",
            f"A chi-square test compares observed arm counts with the planned split. A p-value below {float(plan['srm_p_cutoff'])} is flagged "
            "(the split would happen by chance less than 1 time in 1,000), and the decision gate then refuses to call a winner.", "",
            "### The real assignment (Engaged regulars)", "", show(fresh["results"]["SRM"]), "",
            "### A made-up lopsided split (300 / 150 / 222 / 441), to show the alarm", "", show(lopsided), "",
            "### A made-up split with ordinary random noise (235 / 212 / 230 / 436): not flagged", "", show(noisy), ""]
    gate_bad = diagnostics.decision_gate(conn, big_id, 1, plan["analysis_at"], observed={"A": 300, "B": 150, "CONTROL": 222, "POOL": 441})
    out += ["### The gate on the lopsided counts, at the planned analysis time", "", show(gate_bad), ""]

    # SC22: peeking
    early = api(client, "post", f"/experiments/{big_id}/versions/1/peek", Role.ANALYST, {"at": "2026-01-08T10:00:00"}).json()
    final = api(client, "post", f"/experiments/{big_id}/versions/1/peek", Role.ANALYST, {"at": str(plan["analysis_at"])}).json()
    gate_early = api(client, "get", f"/experiments/{big_id}/versions/1/gate", Role.VIEWER, params={"at": "2026-01-08T10:00:00"}).json()
    gate_final = api(client, "get", f"/experiments/{big_id}/versions/1/gate", Role.VIEWER, params={"at": str(plan["analysis_at"])}).json()
    out += ["## SC22 peeking: one fixed look at maturity", "",
            f"The plan fixes the analysis at {plan['analysis_at']} (start {plan['starts_at']} plus {plan['maturity_days']} days). "
            "Any earlier look is logged as INTERIM and cannot call a winner.", "",
            "### A look on day 3", "", show(early), "", "### The gate on day 3", "", show(gate_early), "",
            "### The look at maturity", "", show(final), "", "### The gate at maturity", "", show(gate_final), ""]
    log = api(client, "get", f"/experiments/{big_id}/versions/1/diagnostics", Role.VIEWER).json()
    out += ["### The permanent log of all checks and looks", "",
            markdown(pd.DataFrame([{k: v for k, v in row.items() if k != "details"} for row in log])), ""]

    # SC08: tiny group
    tiny = api(client, "post", f"/experiments/{small_id}/versions/1/diagnostics", Role.ANALYST).json()
    gate_tiny = api(client, "get", f"/experiments/{small_id}/versions/1/gate", Role.VIEWER, params={"at": str(plan["analysis_at"])}).json()
    out += ["## SC08 tiny group: no forced winner", "",
            f"{PROFILES[2]['name']} has only a handful of eligible customers by email, so each arm is far below the "
            f"planned minimum of {plan['min_n_per_arm']}. The engine records INSUFFICIENT_EVIDENCE and blocks any winner, even at maturity.", "",
            "### Power check for that group", "", show(tiny["results"]["POWER"]), "",
            "### The gate for that group at the planned analysis time", "", show(gate_tiny), ""]

    # SC09: identical messages (done on the second group's twin messages in-transaction)
    shots = {v["label"]: v["snapshot_id"] for v in plan["bundle"]["variants"]}
    conn.execute(text("ALTER TABLE campaign.message_snapshots DISABLE TRIGGER USER"))
    conn.execute(text("UPDATE campaign.message_snapshots b SET offer_id = a.offer_id, language = a.language, subject = a.subject, body = a.body "
                      "FROM campaign.message_snapshots a WHERE a.snapshot_id = :a AND b.snapshot_id = :b"), {"a": shots["A"], "b": shots["B"]})
    same = diagnostics.identical_check(conn, plan)
    gate_same = diagnostics.decision_gate(conn, big_id, 1, plan["analysis_at"])
    conn.execute(text("ALTER TABLE campaign.message_snapshots ENABLE TRIGGER USER"))
    out += ["## SC09 identical A and B: no copy is called the winner", "",
            "Messages A and B were made word-for-word identical inside this rolled-back transaction (frozen snapshots are normally permanent). "
            "The engine detects it and the gate refuses a winner, so a chance difference between the two cannot crown a copy. "
            "(The simulated outcomes for this case are Phase 5; the analysis side is Phase 6.)", "",
            "### The identical-message check", "", show(same), "", "### The gate at maturity", "", show(gate_same), ""]
    return "\n".join(out)


def main() -> None:
    client = TestClient(app)
    with engine.connect() as conn:
        transaction = conn.begin()
        app.dependency_overrides[get_tx] = lambda: conn
        app.dependency_overrides[get_conn] = lambda: conn
        try:
            # One approved campaign for a testable group, one for the tiny group
            plan_campaign = approved_campaign(client, "Evidence: plan", 1)
            plan_text, _ = frozen_plan_file(client, conn, plan_campaign)
            (EVIDENCE / "frozen_experiment_plan.md").write_text(plan_text, encoding="utf-8")
            big = approved_campaign(client, "Evidence: Engaged regulars", 1)
            small = approved_campaign(client, "Evidence: Browsers yet to buy", 2)
            manifest, proof = manifest_and_proof(client, conn, big, small)
            (EVIDENCE / "assignment_manifest.md").write_text(manifest, encoding="utf-8")
            (EVIDENCE / "reproducibility_proof.md").write_text(proof, encoding="utf-8")
            (EVIDENCE / "experiment_diagnostics.md").write_text(srm_file(client, conn, big, small), encoding="utf-8")
        finally:
            app.dependency_overrides.clear()
            transaction.rollback()
    # Refusals were logged on their own connection: remove the rows this run caused
    with engine.begin() as own:
        gone = own.execute(text("DELETE FROM audit.trace_log WHERE entity_id = ANY(:ids) OR trace_id = ANY(:t)"), {"ids": MADE_IDS, "t": TRACES}).rowcount
    print(f"written 4 files in {EVIDENCE}; removed {gone} audit rows made by this run")


if __name__ == "__main__":
    main()
