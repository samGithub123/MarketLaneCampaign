"""Statistics and verdicts: does a message beat no message, by enough, safely, and with enough evidence?

The method and thresholds were frozen in each experiment's plan before any outcome existed. Each variant is
compared with CONTROL (never only with the other variant): difference in contribution per customer, a 95%
bootstrap interval, a permutation p-value, and a Holm correction across every variant and group together.
"""
# Stable number from a label, to seed the random resampling
import hashlib

# Arrays and random resampling
import numpy as np
# Exact test for two proportions
from scipy.stats import fisher_exact
# text() marks a string as SQL
from sqlalchemy import text

# The refusal type
from app.modules.campaign_flow import FlowError
# Outcomes, gate and plan readers
from app.modules.experiment import diagnostics, metrics
from app.modules.experiment.plans import get_plan

# How many resamples are used (written into the plan's analysis method)
RESAMPLES = 10_000


def rng_for(seed: int, label: str) -> np.random.Generator:
    # The same experiment and comparison always resample the same way, so results can be re-run exactly
    digest = hashlib.sha256(f"{seed}|{label}".encode()).digest()
    return np.random.default_rng(int.from_bytes(digest[:8], "big"))


def bootstrap_interval(treated, control, confidence: float, rng) -> tuple[float, float]:
    """Interval for mean(treated) - mean(control): resample each arm with replacement many times."""
    treated, control = np.asarray(treated, dtype=float), np.asarray(control, dtype=float)
    differences = np.empty(RESAMPLES)
    for i in range(0, RESAMPLES, 1000):
        # In blocks of 1,000 to keep memory small
        t = treated[rng.integers(0, len(treated), (1000, len(treated)))].mean(axis=1)
        c = control[rng.integers(0, len(control), (1000, len(control)))].mean(axis=1)
        differences[i:i + 1000] = t - c
    tail = (1 - confidence) / 2
    low, high = np.quantile(differences, [tail, 1 - tail])
    return float(low), float(high)


def permutation_p(treated, control, rng) -> float:
    """How often a difference at least this big appears when the arm labels are shuffled (two-sided)."""
    treated, control = np.asarray(treated, dtype=float), np.asarray(control, dtype=float)
    observed = abs(treated.mean() - control.mean())
    pooled, n = np.concatenate([treated, control]), len(treated)
    extreme = 0
    for _ in range(RESAMPLES):
        shuffled = rng.permutation(pooled)
        # A tiny allowance so equal values are not lost to rounding
        extreme += abs(shuffled[:n].mean() - shuffled[n:].mean()) >= observed - 1e-9
    # Add one to both, so a p-value is never exactly zero
    return (extreme + 1) / (RESAMPLES + 1)


def holm(p_values: list) -> list:
    """Holm's step-down correction: controls the chance of even one false winner across all comparisons."""
    order = sorted(range(len(p_values)), key=lambda i: p_values[i])
    adjusted, running = [0.0] * len(p_values), 0.0
    for rank, i in enumerate(order):
        # The smallest is multiplied by the number of tests, the next by one fewer, and so on; never decreasing
        running = max(running, min(1.0, (len(p_values) - rank) * p_values[i]))
        adjusted[i] = running
    return adjusted


def compare(table, arm: str, confidence: float, seed: int, label: str) -> dict:
    """One variant against control, from the customer outcome table."""
    treated, control = table[table.arm == arm], table[table.arm == "CONTROL"]
    if len(treated) == 0 or len(control) == 0:
        raise FlowError(409, "An arm has no customers to compare", ["EMPTY_ARM"])
    rng = rng_for(seed, f"{label}|{arm}")
    money_t, money_c = treated.contribution_inr.to_numpy(), control.contribution_inr.to_numpy()
    low, high = bootstrap_interval(money_t, money_c, confidence, rng)
    kept_t, kept_c = int(treated.retained_purchase.sum()), int(control.retained_purchase.sum())
    return {
        "arm": arm, "customers": len(treated), "control_customers": len(control),
        "contribution_per_customer_inr": round(float(money_t.mean()), 2),
        "control_contribution_per_customer_inr": round(float(money_c.mean()), 2),
        "difference_inr": round(float(money_t.mean() - money_c.mean()), 2),
        "interval_low_inr": round(low, 2), "interval_high_inr": round(high, 2),
        "p_value": round(permutation_p(money_t, money_c, rng), 4),
        "retained_rate": round(kept_t / len(treated), 4), "control_retained_rate": round(kept_c / len(control), 4),
        "retained_rate_p_value": round(float(fisher_exact([[kept_t, len(treated) - kept_t], [kept_c, len(control) - kept_c]])[1]), 4),
        "opened": int(treated.opened.sum()), "clicked": int(treated.clicked.sum()), "unsubscribed": int(treated.unsubscribed.sum()),
    }


def variant_verdict(result: dict, plan: dict) -> tuple[str, str]:
    """The verdict for one variant, and why. `result` needs p_holm."""
    diff, low, high = result["difference_inr"], result["interval_low_inr"], result["interval_high_inr"]
    effect, guard = float(plan["practical_effect_inr"]), float(plan["guardrail_inr"])
    alpha = 1 - float(plan["confidence_level"])
    money = f"contribution per customer {diff:+.2f} INR against control (interval {low:+.2f} to {high:+.2f}, corrected p {result['p_holm']:.3f})"
    # The whole interval below zero: the message loses money, whatever its clicks
    if high < 0:
        return "PAUSE/HARM", f"Loses money: {money}. {result['clicked']} clicks do not change that."
    if diff >= effect and low > 0 and result["p_holm"] < alpha:
        return "SCALE", f"Supported gain of at least {effect:.0f} INR: {money}."
    if diff < -guard:
        return "INCONCLUSIVE", f"Guardrail failed (more than {guard:.0f} INR below control), not scalable; {money}."
    if diff >= effect:
        return "INCONCLUSIVE", f"Ahead on the numbers but it could be chance: {money}."
    return "INCONCLUSIVE", f"No supported gain of {effect:.0f} INR: {money}."


def group_verdict(results: list, blockers: list) -> tuple[str, str]:
    """One verdict for the group, from the gate's blockers and each variant's verdict."""
    # Broken comparisons come first: nothing else can be trusted
    if {"SAMPLE_RATIO_MISMATCH", "IDENTICAL_VARIANTS"} & set(blockers):
        return "BLOCKED", "The experiment is not valid: " + ", ".join(sorted(blockers)) + "."
    if "NOT_MATURE" in blockers:
        return "CONTINUE TESTING", "Interim: purchases and refunds have not matured, so no winner may be called."
    if "INSUFFICIENT_EVIDENCE" in blockers:
        return "INCONCLUSIVE", "Insufficient evidence: fewer customers per arm than the plan requires."
    winners = [r for r in results if r["verdict"] == "SCALE"]
    if winners:
        best = max(winners, key=lambda r: r["difference_inr"])
        return "SCALE", f"Variant {best['arm']} is a supported winner over no message."
    if any(r["verdict"] == "PAUSE/HARM" for r in results):
        return "PAUSE/HARM", "A variant loses money and none is supported; pause and revise."
    return "INCONCLUSIVE", "No variant is supported over sending nothing."


def decide(plan: dict, results: list, blockers: list) -> dict:
    """Add verdicts to comparisons that already carry p_holm, and give the group verdict."""
    for result in results:
        result["verdict"], result["rationale"] = variant_verdict(result, plan)
        # Before maturity, or on an invalid or too-small test, no variant may carry a winning label
        if blockers and result["verdict"] == "SCALE":
            result["verdict"], result["rationale"] = "INCONCLUSIVE", "Not allowed yet: " + ", ".join(blockers) + "."
    status, reason = group_verdict(results, blockers)
    leader = max(results, key=lambda r: r["difference_inr"])
    return {"status": status, "rationale": reason, "numerical_leader": leader["arm"],
            "supported_winner": max((r for r in results if r["verdict"] == "SCALE"), key=lambda r: r["difference_inr"])["arm"]
            if status == "SCALE" else None, "comparisons": results}


def experiments_with_outcomes(conn) -> list:
    # The newest assigned version of each experiment that has simulated events
    return conn.execute(text(
        "SELECT r.experiment_id, max(r.experiment_version) AS version FROM sim.runs r GROUP BY r.experiment_id ORDER BY r.experiment_id")).all()


def evaluate_all(conn, at=None, only=None) -> list:
    """Evaluate every experiment with outcomes, correcting across all comparisons together.

    `at` is the business time of the look; by default each experiment's planned analysis time.
    `only` limits the evaluation to these experiment IDs (the ones that are ready); None means all.
    """
    found = []
    for experiment_id, version in experiments_with_outcomes(conn):
        if only is not None and experiment_id not in only:
            continue
        plan = get_plan(conn, experiment_id, version)
        when = at or plan["analysis_at"]
        table, run_id = metrics.load_outcomes(conn, experiment_id, version, when)
        results = [compare(table, arm, float(plan["confidence_level"]), plan["seed"], experiment_id) for arm in ("A", "B")]
        gate = diagnostics.decision_gate(conn, experiment_id, version, when)
        found.append({"plan": plan, "run_id": run_id, "as_of": when, "blockers": gate["blockers"], "results": results,
                      "arms": metrics.arm_summary(table)})
    # One correction over every variant of every group, as agreed
    everything = [r for item in found for r in item["results"]]
    for result, adjusted in zip(everything, holm([r["p_value"] for r in everything])):
        result["p_holm"] = round(adjusted, 4)
    evaluations = []
    for item in found:
        plan = item["plan"]
        evaluations.append({
            "experiment_id": plan["experiment_id"], "version": plan["version"], "cluster_id": plan["cluster_id"], "run_id": item["run_id"],
            "as_of": item["as_of"], "mature": item["as_of"] >= plan["analysis_at"], "mode": "SIMULATED", "blockers": item["blockers"],
            "family_size": len(everything), "arms": item["arms"], **decide(plan, item["results"], item["blockers"])})
    return evaluations
