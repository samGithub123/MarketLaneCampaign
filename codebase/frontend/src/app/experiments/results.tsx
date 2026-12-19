"use client";
// The results section of the Experiments page: one verdict per group, the numbers behind it and, after a SCALE verdict, who a rollout could reach.

import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth";
import { Badge, useToast, words } from "@/components/ui";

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

// The interval of one difference, drawn on a scale shared by the card. The vertical mark is zero.
function Interval({ c, scale }: { c: Comparison; scale: number }) {
  // Turns an amount into a position from 0% to 100%, with zero in the middle
  const at = (value: number) => `${50 + (value / scale) * 50}%`;
  const width = `${((c.interval_high_inr - c.interval_low_inr) / scale) * 50}%`;
  return (
    <div className="interval" aria-hidden="true">
      <span className="zero" />
      <span className="range" style={{ left: at(c.interval_low_inr), width }} />
      <span className="dot" style={{ left: at(c.difference_inr) }} />
    </div>
  );
}

// The money and counts of every arm: one row per measure, one column per arm
function Economics({ arms }: { arms: Decision["arms"] }) {
  const names = Object.keys(arms);
  const measures = Array.from(new Set(names.flatMap((arm) => Object.keys(arms[arm]))));
  return (
    <div className="table-wrap" style={{ marginTop: 8 }}>
      <table>
        <thead><tr><th>Measure</th>{names.map((arm) => <th key={arm} className="num">{arm}</th>)}</tr></thead>
        <tbody>
          {measures.map((measure) => (
            <tr key={measure}>
              <td>{words(measure.replace(/_inr$/, " (INR)"))}</td>
              {names.map((arm) => <td key={arm} className="num">{arms[arm][measure]?.toLocaleString() ?? "-"}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Results() {
  const { role, call } = useAuth();
  const [decisions, setDecisions] = useState<Decision[]>([]);
  const [note, setNote] = useState<string | null>(null);
  const { run, toast } = useToast();
  // Who may evaluate (the server checks again)
  const canEvaluate = role === "analyst" || role === "manager" || role === "approver";

  // Load the saved verdicts
  useEffect(() => {
    run(async () => setDecisions(await call("/experiments/decisions")));
  }, [call, run]);

  // Evaluate at maturity, or take an early (interim) look
  const evaluate = (at?: string) =>
    run(async () => {
      setNote("Evaluating…");
      const result = await call("/experiments/evaluate", "POST", at ? { at } : {}).finally(() => setNote(null));
      setDecisions(result.decisions);
      setNote(at ? "Interim look recorded. A final verdict, once it exists, stays on screen." : "Evaluation saved.");
    });
  // Ask who a rollout could reach
  const rollout = (id: string) =>
    run(async () => {
      const found = await call(`/experiments/${id}/rollout`);
      setNote(`Rollout of variant ${found.variant}: ${found.eligible} of ${found.pool} pool customers are eligible. Nothing has been sent.`);
    });

  return (
    <>
      <div className="head" style={{ marginTop: 28 }}>
        <div>
          <h1>Results</h1>
          <p><span className="badge info">SIMULATED</span> outcomes; not real customer responses.</p>
        </div>
        {canEvaluate && (
          <div className="actions">
            <button className="primary" onClick={() => evaluate()}>Evaluate at maturity</button>
            <button onClick={() => evaluate("2026-01-08T10:00:00")}>Early look (day 3, interim)</button>
          </div>
        )}
      </div>
      {note && <p className="note">{note}</p>}
      {decisions.length === 0 && <div className="empty">No evaluation yet.</div>}

      {decisions.map((d) => {
        // The widest interval sets the scale, so variants can be compared by eye
        const scale = Math.max(1, ...d.comparisons.flatMap((c) => [Math.abs(c.interval_low_inr), Math.abs(c.interval_high_inr)]));
        return (
          <section key={d.decision_id} className="card">
            <div className="card-head">
              <div className="actions"><h2>{d.campaign}</h2><Badge status={d.status} /></div>
              <span className="muted">{d.mature ? "Mature results" : "Interim look"} as of {d.as_of} · corrected across {d.family_size} comparisons</span>
            </div>
            <p>{d.rationale}</p>
            <p>
              Numerical leader: <strong>variant {d.numerical_leader}</strong> · Supported winner: <strong>{d.supported_winner ? `variant ${d.supported_winner}` : "none"}</strong>
            </p>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Variant</th><th className="num">Customers (control)</th><th className="num">INR per customer</th><th className="num">Control</th>
                    <th className="num">Difference (95% interval)</th><th>Against zero</th><th className="num">Corrected p</th><th className="num">Kept purchases</th>
                    <th className="num">Opens / clicks / unsubs</th><th>Verdict</th>
                  </tr>
                </thead>
                <tbody>
                  {d.comparisons.map((c) => (
                    <tr key={c.arm}>
                      <td><strong>{c.arm}</strong></td>
                      <td className="num">{c.customers} ({c.control_customers})</td>
                      <td className="num">{c.contribution_per_customer_inr}</td>
                      <td className="num">{c.control_contribution_per_customer_inr}</td>
                      <td className="num">{c.difference_inr} ({c.interval_low_inr} to {c.interval_high_inr})</td>
                      <td><Interval c={c} scale={scale} /></td>
                      <td className="num">{c.p_holm}</td>
                      <td className="num">{(c.retained_rate * 100).toFixed(1)}% vs {(c.control_retained_rate * 100).toFixed(1)}%</td>
                      <td className="num">{c.opened} / {c.clicked} / {c.unsubscribed}</td>
                      <td title={c.rationale}><Badge status={c.verdict} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <details>
              <summary>Economics per arm</summary>
              <Economics arms={d.arms} />
            </details>
            {d.status === "SCALE" && canEvaluate && <button style={{ marginTop: 10 }} onClick={() => rollout(d.experiment_id)}>Who can receive the rollout?</button>}
          </section>
        );
      })}
      {toast}
    </>
  );
}
