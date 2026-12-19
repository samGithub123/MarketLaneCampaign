"use client";
// The results section of the Experiments page: one verdict per group, the numbers behind it and, after a SCALE verdict, who a rollout could reach.

// React tools for state and for running code when the section appears
import { useEffect, useState } from "react";

// The shapes of the data the API sends
type Comparison = {
  arm: string; customers: number; control_customers: number; contribution_per_customer_inr: number; control_contribution_per_customer_inr: number;
  difference_inr: number; interval_low_inr: number; interval_high_inr: number; p_value: number; p_holm: number;
  retained_rate: number; control_retained_rate: number; opened: number; clicked: number; unsubscribed: number; verdict: string; rationale: string;
};
type Decision = {
  decision_id: string; experiment_id: string; campaign: string; status: string; rationale: string; numerical_leader: string;
  supported_winner: string | null; mature: boolean; mode: string; as_of: string; family_size: number; blockers: string[];
  arms: Record<string, Record<string, number>>; comparisons: Comparison[];
};
type Call = (path: string, method?: string, body?: unknown) => Promise<any>;

// A colour for each verdict
const COLOUR: Record<string, string> = { SCALE: "green", "PAUSE/HARM": "crimson", BLOCKED: "crimson", INCONCLUSIVE: "darkorange", "CONTINUE TESTING": "#555" };

export default function Results({ call, role }: { call: Call; role: string | null }) {
  const [decisions, setDecisions] = useState<Decision[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  // Who may evaluate (the server checks again)
  const canEvaluate = role === "analyst" || role === "manager" || role === "approver";

  // Load the saved verdicts
  useEffect(() => {
    call("/experiments/decisions").then(setDecisions).catch((e) => setMessage(e.message));
  }, [call]);

  // Evaluate at maturity, or take an early (interim) look
  const evaluate = async (at?: string) => {
    try {
      setMessage("Evaluating…");
      const result = await call("/experiments/evaluate", "POST", at ? { at } : {});
      setDecisions(result.decisions);
      setMessage(at ? "Interim look recorded. A final verdict, once it exists, stays on screen." : "Evaluation saved");
    } catch (e) {
      setMessage((e as Error).message);
    }
  };
  // Ask who a rollout could reach
  const rollout = async (id: string) => {
    try {
      const found = await call(`/experiments/${id}/rollout`);
      setMessage(`Rollout of variant ${found.variant}: ${found.eligible} of ${found.pool} pool customers are eligible. Nothing has been sent.`);
    } catch (e) {
      setMessage((e as Error).message);
    }
  };

  return (
    <section style={{ marginTop: 24, borderTop: "2px solid #ccc" }}>
      <h2>Results <small>(SIMULATED outcomes; not real customer responses)</small></h2>
      {canEvaluate && (
        <p>
          <button onClick={() => evaluate()}>Evaluate at maturity</button>{" "}
          <button onClick={() => evaluate("2026-01-08T10:00:00")}>Early look (day 3, interim)</button>
        </p>
      )}
      {message && <p>{message}</p>}
      {decisions.length === 0 && <p>No evaluation yet.</p>}
      {decisions.map((d) => (
        <div key={d.decision_id} style={{ border: "1px solid #ccc", padding: 8, marginBottom: 12 }}>
          <h3 style={{ margin: 0 }}>{d.campaign}: <span style={{ color: COLOUR[d.status] }}>{d.status}</span></h3>
          <p>{d.rationale}</p>
          <p>
            Numerical leader: <strong>variant {d.numerical_leader}</strong>. Supported winner: <strong>{d.supported_winner ? `variant ${d.supported_winner}` : "none"}</strong>.{" "}
            {d.mature ? "Mature results" : "Interim look"} as of {d.as_of}. Corrected across {d.family_size} comparisons.
          </p>
          <table border={1} cellPadding={4} style={{ borderCollapse: "collapse", width: "100%" }}>
            <thead><tr><th>Variant</th><th>Customers (vs control)</th><th>INR per customer</th><th>Control</th><th>Difference (95% interval)</th><th>Corrected p</th><th>Kept purchases</th><th>Opens / clicks / unsubscribes</th><th>Verdict</th></tr></thead>
            <tbody>
              {d.comparisons.map((c) => (
                <tr key={c.arm}>
                  <td>{c.arm}</td><td>{c.customers} ({c.control_customers})</td><td>{c.contribution_per_customer_inr}</td><td>{c.control_contribution_per_customer_inr}</td>
                  <td>{c.difference_inr} ({c.interval_low_inr} to {c.interval_high_inr})</td><td>{c.p_holm}</td>
                  <td>{(c.retained_rate * 100).toFixed(1)}% vs {(c.control_retained_rate * 100).toFixed(1)}%</td>
                  <td>{c.opened} / {c.clicked} / {c.unsubscribed}</td><td style={{ color: COLOUR[c.verdict] }} title={c.rationale}>{c.verdict}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <details>
            <summary>Economics per arm</summary>
            <pre style={{ overflow: "auto" }}>{JSON.stringify(d.arms, null, 2)}</pre>
          </details>
          {d.status === "SCALE" && canEvaluate && <button onClick={() => rollout(d.experiment_id)}>Who can receive the rollout?</button>}
        </div>
      ))}
    </section>
  );
}
