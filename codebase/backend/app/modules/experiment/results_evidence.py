"""Write the Phase 6 evidence: the results table, the decision report and the validity checks.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.experiment.results_evidence

It reads the saved experiments and simulated outcomes and saves nothing in the database.
"""
# Writes the CSV file
import csv
# Path handles file locations
from pathlib import Path

# Tables of customers
import pandas as pd
# text() marks a string as SQL
from sqlalchemy import text

# The shared database connection
from app.db.session import engine
# The Markdown table helper and group names
from app.modules.analytics.choose_k import markdown
from app.modules.analytics.profiling import PROFILES
# Verdicts, outcomes and rollout rules
from app.modules.experiment import diagnostics, evaluation, metrics
# The simulator, for the sensitivity check
from app.modules.simulation import runner
from marketlane_sim.policy import load_policy

# The project's evidence folder
EVIDENCE = Path(__file__).resolve().parents[5] / "evidence"
# The columns of the course template, in its order
COLUMNS = ["experiment_id", "mode", "cluster_id", "variant_version", "assigned", "delivered", "clicked_customers", "retained_buyers",
           "mature", "contribution_per_assigned_inr", "effect_vs_control", "uncertainty", "multiplicity_method", "decision", "reason",
           "evidence_reference"]


def result_rows(evaluations: list) -> list:
    """One row per arm per group, in the template's columns."""
    rows = []
    for e in evaluations:
        versions = {v["label"]: v["snapshot_id"] for v in e["variants"]}
        comparisons = {c["arm"]: c for c in e["comparisons"]}
        for arm in ("A", "B", "CONTROL"):
            totals, c = e["arms"][arm], comparisons.get(arm)
            rows.append({
                "experiment_id": e["experiment_id"], "mode": e["mode"], "cluster_id": e["cluster_id"],
                "variant_version": versions.get(arm, "CONTROL (no message)"), "assigned": totals["customers"], "delivered": totals["delivered"],
                "clicked_customers": totals["clicked"], "retained_buyers": totals["retained_purchasers"], "mature": e["mature"],
                "contribution_per_assigned_inr": totals["contribution_per_customer_inr"],
                "effect_vs_control": c["difference_inr"] if c else "",
                "uncertainty": f"95% bootstrap {c['interval_low_inr']} to {c['interval_high_inr']}; p {c['p_value']}; Holm p {c['p_holm']}" if c else "",
                "multiplicity_method": f"HOLM over {e['family_size']} comparisons",
                "decision": c["verdict"] if c else e["status"], "reason": c["rationale"] if c else e["rationale"],
                "evidence_reference": f"evidence/decision_report.md; run {e['run_id']}"})
    return rows


def power_rows(conn, evaluations: list) -> list:
    """How small a gain each test could have found, and how many customers the planned effect would need."""
    rows = []
    for e in evaluations:
        table, _ = metrics.load_outcomes(conn, e["experiment_id"], e["version"], e["as_of"])
        spread = float(table.contribution_inr.std())
        per_arm = min(e["arms"][arm]["customers"] for arm in ("A", "B", "CONTROL"))
        effect = float(e["plan"]["practical_effect_inr"])
        # 2.8 = 1.96 (95% confidence) + 0.84 (80% power); one comparison, so the real need is higher still after correction
        rows.append({"group": e["name"], "customers per arm": per_arm, "spread of contribution (INR)": round(spread),
                     "smallest gain usually detectable (INR)": round(2.8 * spread * (2 / per_arm) ** 0.5),
                     f"customers per arm needed for INR {effect:.0f}": round(2 * (2.8 * spread / effect) ** 2, -1)})
    return rows


def sensitivity_rows(conn, evaluations: list) -> list:
    """Re-run every verdict with a changed seed or assumption (in memory only)."""
    settings = [("standard", None, None), ("seed changed", 7, None), ("uplift halved", None, "uplift_half"),
                ("uplift doubled", None, "uplift_double"), ("strong fatigue", None, "strong_fatigue")]
    rows = []
    for label, seed, variant in settings:
        results, per_group = [], []
        for e in evaluations:
            plan = e["plan"]
            _, events, _ = runner.build_events(conn, e["experiment_id"], e["version"], plan["seed"] if seed is None else seed, load_policy(variant))
            assignments = conn.execute(text("SELECT assignment_id, customer_id, arm FROM experiment.assignments "
                                            "WHERE experiment_id = :i AND experiment_version = :v"),
                                       {"i": e["experiment_id"], "v": e["version"]}).all()
            as_maps = [{"assignment_id": x.assignment_id, "event_type": x.event_type, "event_time": x.event_time,
                        "amount_inr": x.amount_inr, "details": x.details} for x in events]
            table = metrics.customer_outcomes(assignments, as_maps, plan["starts_at"], plan["analysis_at"],
                                              plan["purchase_window_days"], plan["maturity_days"])
            compared = [evaluation.compare(table, arm, float(plan["confidence_level"]), plan["seed"], e["experiment_id"]) for arm in ("A", "B")]
            results += compared
            per_group.append((e, compared))
        # The same correction over all comparisons as the real evaluation
        for result, adjusted in zip(results, evaluation.holm([r["p_value"] for r in results])):
            result["p_holm"] = round(adjusted, 4)
        row = {"setting": label}
        for e, compared in per_group:
            found = evaluation.decide(e["plan"], compared, [])
            row[e["name"]] = f"{found['status']} (A {compared[0]['difference_inr']:+.0f}, B {compared[1]['difference_inr']:+.0f})"
        rows.append(row)
    return rows


def sensitivity_note(rows: list) -> str:
    """Say plainly which verdicts changed under another setting."""
    standard = rows[0]
    # Compare only the verdict word, not the differences in brackets
    changed = [f"{group} under '{row['setting']}' ({row[group].split(' (')[0]} instead of {standard[group].split(' (')[0]})"
               for row in rows[1:] for group in standard if group != "setting" and row[group].split(" (")[0] != standard[group].split(" (")[0]]
    if not changed:
        return "No verdict changed under any setting."
    return ("Not all of them. Changed: " + "; ".join(changed) + ". A verdict that depends on the random seed is a sign of too little data, "
            "so it should not be acted on. No setting produced a SCALE." * all("SCALE" not in row[g] for row in rows for g in row if g != "setting"))


def sc10_example() -> str:
    """A made-up case, clearly labelled: the message with more clicks loses money."""
    rows = []
    for arm, buyers, value, clicks in (("A", 20, -300.0, 200), ("B", 60, 400.0, 20), ("CONTROL", 60, 400.0, 0)):
        for i in range(300):
            rows.append({"arm": arm, "contribution_inr": value if i < buyers else 0.0, "retained_purchase": int(i < buyers and value > 0),
                         "opened": int(i < clicks), "clicked": int(i < clicks), "unsubscribed": 0})
    table = pd.DataFrame(rows)
    compared = [evaluation.compare(table, arm, 0.95, 1, "SC10") for arm in ("A", "B")]
    for result, adjusted in zip(compared, evaluation.holm([r["p_value"] for r in compared])):
        result["p_holm"] = round(adjusted, 4)
    found = evaluation.decide({"practical_effect_inr": 25, "guardrail_inr": 5, "confidence_level": 0.95}, compared, [])
    shown = [{k: c[k] for k in ("arm", "clicked", "difference_inr", "interval_low_inr", "interval_high_inr", "verdict")} for c in compared]
    return "\n".join(["## SC10 clicks win, margin loses (made-up data, not from an experiment)", "",
                      "300 customers per arm. Variant A gets ten times the clicks of B, and its buyers lose money.", "",
                      markdown(pd.DataFrame(shown)), "", f"Group verdict: **{found['status']}**. {found['rationale']}", ""])


def report(conn, evaluations: list) -> str:
    sensitivity = sensitivity_rows(conn, evaluations)
    out = ["# Decision report", "",
           "All outcomes are **SIMULATED**. They show how the decision process behaves; they say nothing about real customers. "
           "Thresholds and method were frozen in each plan before any outcome existed and were not changed afterwards.", "",
           "## Verdicts", "",
           markdown(pd.DataFrame([{"group": e["name"], "verdict": e["status"], "numerical leader": e["numerical_leader"],
                                   "supported winner": e["supported_winner"] or "none", "mature": e["mature"]} for e in evaluations])), "",
           "A numerical leader is only ahead on the numbers; it is not a winner.", ""]
    for e in evaluations:
        out += [f"## {e['name']} (`{e['experiment_id']}`)", "", f"**{e['status']}**: {e['rationale']}", "",
                f"As of {e['as_of']} (business time), {'mature' if e['mature'] else 'interim'}. Blockers: {', '.join(e['blockers']) or 'none'}.", "",
                "### Against control", "",
                markdown(pd.DataFrame([{k: c[k] for k in ("arm", "customers", "control_customers", "difference_inr", "interval_low_inr",
                                                          "interval_high_inr", "p_value", "p_holm", "retained_rate", "control_retained_rate",
                                                          "clicked", "unsubscribed", "verdict")} for c in e["comparisons"]])), "",
                "### Economics per arm (INR, everyone assigned)", "",
                markdown(pd.DataFrame([{"arm": arm, **{k: t[k] for k in ("customers", "delivery_failed", "purchased", "retained_purchasers",
                                                                           "gross_inr", "discount_inr", "refund_inr", "cogs_inr",
                                                                           "cogs_recovered_inr", "fulfilment_inr", "return_handling_inr",
                                                                           "contact_cost_inr", "contribution_per_customer_inr")}}
                                       for arm, t in e["arms"].items()])), ""]
    control = sum(e["arms"]["CONTROL"]["purchased"] for e in evaluations)
    total = sum(e["arms"]["CONTROL"]["customers"] for e in evaluations)
    out += ["## SC11 organic purchases in control", "",
            f"{control} of {total} control customers bought without any message. These purchases are kept, and every difference above is "
            "variant minus control, so they are not credited to a message.", "",
            "## Rollout", ""]
    winners = [e for e in evaluations if e["status"] == "SCALE"]
    out += ([f"- {e['name']}: variant {e['supported_winner']} may be rolled out to the untouched pool." for e in winners] or
            ["No group reached SCALE, so there is no rollout and every pool customer stays untouched. That is the intended outcome when the evidence is not enough."])
    out += ["", "## How much could these tests detect?", "", markdown(pd.DataFrame(power_rows(conn, evaluations))), "",
            "The tests are too small for the planned effect: the spread of contribution per customer is large. The planning rule from Phase 2 "
            "(100 per arm, based on purchase rate) is not enough for a money measure. A larger test or a higher practical effect would be needed, "
            "decided before a new experiment.", "",
            "## Do the verdicts survive other assumptions?", "", markdown(pd.DataFrame(sensitivity)), "", sensitivity_note(sensitivity), "",
            sc10_example(),
            "## Limitations", "",
            "- Message effects are assumptions in the simulation policy.",
            "- One look at one maturity date; no sequential testing.",
            "- The pool is untouched; live delivery and live responses are Phase 7.", ""]
    return "\n".join(out)


def checks(conn, evaluations: list) -> str:
    """Split ratio, maturity and peeking for every experiment (SC12, SC22)."""
    out = ["# Validity checks: split ratio, maturity and peeking", ""]
    rows = []
    for e in evaluations:
        plan = e["plan"]
        counts = diagnostics.arm_counts(conn, plan)
        srm = diagnostics.srm_check(counts, plan["split"], float(plan["srm_p_cutoff"]))
        early = diagnostics.decision_gate(conn, e["experiment_id"], e["version"], plan["starts_at"].replace(day=8))
        final = diagnostics.decision_gate(conn, e["experiment_id"], e["version"], plan["analysis_at"])
        rows.append({"group": e["name"], "split check": srm["status"], "split p-value": srm["p_value"],
                     "gate on day 3": ", ".join(early["blockers"]) or "clear", "gate at maturity": ", ".join(final["blockers"]) or "clear",
                     "interim looks logged": diagnostics.peek_count(conn, e["experiment_id"], e["version"])})
    out += [markdown(pd.DataFrame(rows)), "",
            "Before maturity the verdict is CONTINUE TESTING whatever the numbers say. Refunds arrive after the order "
            "(see simulation_behaviour.md), which is why the look waits.", ""]
    return "\n".join(out)


def evaluate(conn) -> list:
    """The final evaluation at maturity, with each plan and group name attached."""
    found = evaluation.evaluate_all(conn)
    for e in found:
        e["plan"] = evaluation.get_plan(conn, e["experiment_id"], e["version"])
        e["variants"] = e["plan"]["bundle"]["variants"]
        e["name"] = PROFILES[e["cluster_id"]]["name"]
    return found


def main() -> None:
    with engine.connect() as conn:
        transaction = conn.begin()
        try:
            evaluations = evaluate(conn)
            if not evaluations:
                raise SystemExit("no simulated outcomes: run setup_experiments and runner first")
            with open(EVIDENCE / "experiment_results.csv", "w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=COLUMNS)
                writer.writeheader()
                writer.writerows(result_rows(evaluations))
            (EVIDENCE / "decision_report.md").write_text(report(conn, evaluations), encoding="utf-8")
            (EVIDENCE / "validity_checks.md").write_text(checks(conn, evaluations), encoding="utf-8")
        finally:
            transaction.rollback()
    print("written evidence/experiment_results.csv, decision_report.md, validity_checks.md")


if __name__ == "__main__":
    main()
