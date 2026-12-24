"use client";
// The Experiments page, shown at /experiments. It plans, freezes and assigns an experiment for an approved campaign, and shows its health checks.

import { useCallback, useEffect, useState } from "react";
import { Protected, useAuth } from "@/components/auth";
import { Badge, PageHead, Stat, useToast, words } from "@/components/ui";
// The verdicts and their numbers
import Results from "./results";

// The shapes of the data the API sends
type Row = { experiment_id: string; version: number; status: string; campaign: string; campaign_id: string; created_by: string; assigned: boolean };
type Campaign = { campaign_id: string; name: string; status: string };
type Plan = {
  experiment_id: string; version: number; status: string; seed: number; split: Record<string, number>;
  practical_effect_inr: number; guardrail_inr: number; confidence_level: number; min_n_per_arm: number; srm_p_cutoff: number;
  purchase_window_days: number; maturity_days: number; starts_at: string; analysis_at: string; analysis_method: string;
  multiple_testing: string; population: { eligible: number; excluded: number; fingerprint: string }; plan_hash: string | null;
  cluster_model_version: string; primary_metric: string; companion_metric: string;
};
type Version = { version: number; status: string; frozen_by: string | null };
type Manifest = { total: number; arm_counts: Record<string, number>; assignment_fingerprint: string | null; seed: number };
type Check = { diagnostic_id: number; kind: string; status: string; details: any; created_at: string };

// The name shown for each arm
const armName = (arm: string) => (arm === "CONTROL" ? "Control (no message)" : arm === "POOL" ? "Rollout pool (untouched)" : `Variant ${arm}`);

function Lab() {
  const { role, call } = useAuth();
  // Data from the API
  const [rows, setRows] = useState<Row[]>([]);
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [versions, setVersions] = useState<Version[]>([]);
  const [manifest, setManifest] = useState<Manifest | null>(null);
  const [checks, setChecks] = useState<Check[]>([]);
  const [proof, setProof] = useState<{ identical: boolean; customers: number; differences: number } | null>(null);
  const [gate, setGate] = useState<{ winner_allowed: boolean; blockers: string[] } | null>(null);
  const { run, toast } = useToast();

  // Reload the experiment list
  const loadList = useCallback(async () => setRows(await call("/experiments")), [call]);
  // Open one experiment version: plan, history, and (if assigned) manifest, checks and the winner gate
  const open = useCallback(
    async (id: string, version?: number) => {
      const found = await call(`/experiments/${id}${version ? `?version=${version}` : ""}`);
      setPlan(found.plan);
      setVersions(found.versions);
      setManifest(null); setChecks([]); setProof(null); setGate(null);
      const base = `/experiments/${id}/versions/${found.plan.version}`;
      const assigned = (await call("/experiments")).find((r: Row) => r.experiment_id === id)?.assigned && found.plan.status === "FROZEN";
      if (assigned) {
        setManifest(await call(`${base}/manifest`));
        setProof(await call(`${base}/reproducibility`));
        setGate(await call(`${base}/gate`));
      }
      setChecks(await call(`${base}/diagnostics`));
    },
    [call]
  );

  // Load the lists when the page opens
  useEffect(() => {
    run(async () => {
      await loadList();
      setCampaigns(await call("/campaigns"));
    });
  }, [call, loadList, run]);

  // Start a plan for an approved campaign
  const create = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    run(async () => {
      const made = await call("/experiments", "POST", { campaign_id: form.get("campaign_id") });
      await loadList();
      await open(made.experiment_id, made.version);
    }, "Draft plan created");
  };
  // Any action on the open plan version: send it, then reload everything
  const act = (path: string, body: unknown, done: string, method = "POST") =>
    run(async () => {
      await call(`/experiments/${plan!.experiment_id}/versions/${plan!.version}${path}`, method, body);
      await loadList();
      await open(plan!.experiment_id, plan!.version);
    }, done);

  // Which actions this role may use (the server checks again, so this only hides buttons)
  const canEdit = role === "analyst" || role === "manager";
  const isManager = role === "manager";
  const canCheck = role === "analyst" || role === "manager" || role === "approver";
  const assigned = manifest !== null;
  // Only approved campaigns can be planned
  const plannable = campaigns.filter((c) => ["APPROVED", "SCHEDULED"].includes(c.status));

  return (
    <>
      <PageHead title="Experiments">
        Plans are frozen before any outcome exists. Each group is split into two messages, a no-message control and an untouched pool.
        {role === "viewer" && " Viewers can read only."}
      </PageHead>

      {/* The list of experiments */}
      <section className="card">
        <div className="card-head">
          <h2>Plans</h2>
          {/* Start a plan (analyst or manager) */}
          {canEdit && plannable.length > 0 && (
            <form onSubmit={create} className="actions">
              <select name="campaign_id" aria-label="Approved campaign" style={{ width: "auto" }}>
                {plannable.map((c) => <option key={c.campaign_id} value={c.campaign_id}>{c.name} ({c.status})</option>)}
              </select>
              <button type="submit" className="primary">Create draft plan</button>
            </form>
          )}
        </div>
        {canEdit && plannable.length === 0 && <p className="note">No approved campaign yet. Approve one on the Campaigns page first.</p>}
        {rows.length === 0 ? (
          <div className="empty">No experiments yet.</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Campaign</th><th>Version</th><th>Plan</th><th>Customers assigned</th><th></th></tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.experiment_id} className={plan?.experiment_id === r.experiment_id ? "selected" : ""}>
                    <td><strong>{r.campaign}</strong><div className="mono">{r.experiment_id}</div></td>
                    <td>v{r.version}</td><td><Badge status={r.status} /></td><td>{r.assigned ? "Yes" : "No"}</td>
                    <td className="num"><button className="small" onClick={() => run(() => open(r.experiment_id))}>Open</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* The open plan */}
      {plan && (
        <>
          <section className="card">
            <div className="card-head">
              <div className="actions"><h2>{plan.experiment_id}</h2><Badge status={plan.status} /></div>
              {/* Actions that depend on the status and on the role */}
              <div className="actions">
                {canEdit && plan.status === "DRAFT" && (
                  <button onClick={() => {
                    const value = prompt("Practical effect threshold (INR per customer)", String(plan.practical_effect_inr));
                    if (value) act("", { settings: { practical_effect_inr: Number(value) } }, "Draft updated", "PATCH");
                  }}>Change effect threshold</button>
                )}
                {isManager && plan.status === "DRAFT" && <button className="primary" onClick={() => act("/freeze", undefined, "Plan frozen")}>Freeze plan</button>}
                {isManager && plan.status === "FROZEN" && !assigned && <button className="primary" onClick={() => act("/assign", undefined, "Customers assigned")}>Assign customers</button>}
                {canCheck && assigned && (
                  <>
                    <button onClick={() => act("/diagnostics", undefined, "Checks recorded")}>Run health checks</button>
                    <button onClick={() => act("/peek", {}, "Look recorded as interim")}>Log an early look</button>
                  </>
                )}
              </div>
            </div>
            <div className="actions">
              <span className="muted">Versions:</span>
              {versions.map((v) => (
                <button key={v.version} className={`small ${v.version === plan.version ? "primary" : ""}`} onClick={() => run(() => open(plan.experiment_id, v.version))}>
                  v{v.version} {v.status}
                </button>
              ))}
            </div>

            <h3>Pre-registered plan</h3>
            <dl className="facts">
              <dt>Customers</dt><dd>{plan.population.eligible} eligible ({plan.population.excluded} excluded). List fingerprint {plan.population.fingerprint.slice(0, 12)}…</dd>
              <dt>Split and seed</dt><dd>{Object.entries(plan.split).map(([arm, share]) => `${arm} ${Math.round(share * 100)}%`).join(", ")}. Seed {plan.seed}.</dd>
              <dt>Metrics</dt><dd>Primary: {plan.primary_metric}. Companion: {plan.companion_metric}.</dd>
              <dt>Thresholds</dt><dd>Practical effect INR {plan.practical_effect_inr} per customer. Guardrail: no more than INR {plan.guardrail_inr} lost per customer.</dd>
              <dt>Evidence needed</dt><dd>{plan.confidence_level * 100}% confidence, at least {plan.min_n_per_arm} customers per arm, split-ratio alarm below p = {plan.srm_p_cutoff}.</dd>
              <dt>Timing</dt><dd>Start {plan.starts_at.replace("T", " ")}; purchases count for {plan.purchase_window_days} days; mature after {plan.maturity_days} days; one fixed look at {plan.analysis_at.replace("T", " ")}.</dd>
              <dt>Analysis</dt><dd>{plan.analysis_method}</dd>
              <dt>Multiple comparisons</dt><dd>{plan.multiple_testing}. Grouping method: {plan.cluster_model_version}.</dd>
              <dt>Plan fingerprint</dt><dd className="mono">{plan.plan_hash ?? "not frozen yet"}</dd>
            </dl>
          </section>

          {/* Who is in which arm */}
          {manifest && (
            <section className="card">
              <div className="card-head"><h2>Assignment</h2><span className="mono">seed {manifest.seed} · {manifest.assignment_fingerprint?.slice(0, 16)}…</span></div>
              <div className="stats">
                {Object.entries(manifest.arm_counts).map(([arm, n]) => (
                  <Stat key={arm} label={armName(arm)} value={n} hint={`${Math.round((n / manifest.total) * 100)}% of ${manifest.total}`} />
                ))}
              </div>
              {proof && (
                <p className={`note ${proof.identical ? "good" : "bad"}`}>
                  Re-run proof: {proof.identical ? `redrawing from the plan gives the same arm for all ${proof.customers} customers.` : `${proof.differences} customers differ from a redraw.`}
                </p>
              )}
              {gate && (
                <p className={`note ${gate.winner_allowed ? "good" : "warn"}`}>
                  Can a winner be called now? {gate.winner_allowed ? "Yes" : `No: ${gate.blockers.map(words).join(", ")}`}
                </p>
              )}
            </section>
          )}

          {/* The health-check log */}
          {checks.length > 0 && (
            <section className="card">
              <div className="card-head"><h2>Health checks</h2></div>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>When</th><th>Check</th><th>Result</th><th>Details</th></tr></thead>
                  <tbody>
                    {checks.map((c) => (
                      <tr key={c.diagnostic_id}>
                        <td>{new Date(c.created_at).toLocaleString()}</td><td>{words(c.kind)}</td><td><Badge status={c.status} /></td>
                        <td><details style={{ margin: 0 }}><summary>show</summary><pre>{JSON.stringify(c.details, null, 2)}</pre></details></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </>
      )}

      {/* Verdicts for all experiments */}
      <Results refresh={rows} />
      {toast}
    </>
  );
}

export default function Experiments() {
  return <Protected title="Experiments"><Lab /></Protected>;
}
