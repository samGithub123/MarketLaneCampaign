"use client";
// The Experiments page, shown at /experiments. It plans, freezes and assigns an experiment for an approved campaign, and shows its health checks.

// React tools for state and for running code when the page opens
import { useCallback, useEffect, useState } from "react";
// The verdicts and their numbers
import Results from "./results";

// Where the backend API runs
const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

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

// The text of an error answer from the API, whatever shape it has
function explain(body: any): string {
  const detail = body?.detail;
  if (typeof detail === "string") return detail;
  if (detail?.message) return detail.message + (detail.reasons?.length ? ` (${detail.reasons.join(", ")})` : "");
  return "Something went wrong";
}

export default function Experiments() {
  // Who is signed in (the same sign-in as the Campaigns page)
  const [token, setToken] = useState<string | null>(null);
  const [role, setRole] = useState<string | null>(null);
  // Data from the API
  const [rows, setRows] = useState<Row[]>([]);
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [versions, setVersions] = useState<Version[]>([]);
  const [manifest, setManifest] = useState<Manifest | null>(null);
  const [checks, setChecks] = useState<Check[]>([]);
  const [proof, setProof] = useState<{ identical: boolean; customers: number; differences: number } | null>(null);
  const [gate, setGate] = useState<{ winner_allowed: boolean; blockers: string[] } | null>(null);
  // A message shown to the user, and whether it is an error
  const [message, setMessage] = useState<{ text: string; error: boolean } | null>(null);

  // Send a request to the API, adding the sign-in token; throws the API's explanation on an error
  const call = useCallback(
    async (path: string, method = "GET", body?: unknown, signedIn = token) => {
      const response = await fetch(`${API}${path}`, {
        method,
        headers: { "Content-Type": "application/json", ...(signedIn ? { Authorization: `Bearer ${signedIn}` } : {}) },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(explain(data));
      return data;
    },
    [token]
  );

  // Run an action and show its outcome
  const run = async (action: () => Promise<unknown>, done: string) => {
    try {
      await action();
      setMessage({ text: done, error: false });
    } catch (error) {
      setMessage({ text: (error as Error).message, error: true });
    }
  };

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

  // Keep the sign-in for this browser tab
  useEffect(() => {
    setToken(sessionStorage.getItem("token"));
    setRole(sessionStorage.getItem("role"));
  }, []);
  // Once signed in, load the lists
  useEffect(() => {
    if (!token) return;
    run(async () => {
      await loadList();
      setCampaigns(await call("/campaigns"));
    }, "Signed in");
  }, [token]); // eslint-disable-line react-hooks/exhaustive-deps

  // Sign in with a username and password
  const signIn = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    run(async () => {
      const result = await call("/auth/login", "POST", { username: form.get("username"), password: form.get("password") }, null);
      sessionStorage.setItem("token", result.access_token);
      sessionStorage.setItem("role", result.role);
      setToken(result.access_token);
      setRole(result.role);
    }, "Signed in");
  };
  // Forget the sign-in
  const signOut = () => {
    sessionStorage.clear();
    setToken(null); setRole(null); setPlan(null); setRows([]);
  };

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

  // Not signed in: show only the sign-in form
  if (!token) {
    return (
      <main style={{ fontFamily: "sans-serif", maxWidth: 400, margin: "0 auto", padding: 16 }}>
        <h1>Experiments</h1>
        <form onSubmit={signIn}>
          <p><input name="username" placeholder="username (viewer, analyst, manager, approver)" style={{ width: "100%" }} /></p>
          <p><input name="password" type="password" placeholder="password" style={{ width: "100%" }} /></p>
          <button type="submit">Sign in</button>
        </form>
        {message && <p style={{ color: message.error ? "crimson" : "green" }}>{message.text}</p>}
      </main>
    );
  }

  return (
    <main style={{ fontFamily: "sans-serif", maxWidth: 1000, margin: "0 auto", padding: 16 }}>
      <h1>Experiments</h1>
      <p>Signed in as <strong>{role}</strong> <button onClick={signOut}>Sign out</button></p>
      {message && <p style={{ color: message.error ? "crimson" : "green" }}>{message.text}</p>}

      {/* The list of experiments */}
      <table border={1} cellPadding={6} style={{ borderCollapse: "collapse", width: "100%" }}>
        <thead><tr><th>Experiment</th><th>Campaign</th><th>Version</th><th>Plan</th><th>Customers assigned</th><th></th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.experiment_id}>
              <td>{r.experiment_id}</td><td>{r.campaign}</td><td>{r.version}</td><td>{r.status}</td><td>{r.assigned ? "yes" : "no"}</td>
              <td><button onClick={() => run(() => open(r.experiment_id), "Opened")}>Open</button></td>
            </tr>
          ))}
        </tbody>
      </table>

      {/* Start a plan (analyst or manager) */}
      {canEdit && (
        <form onSubmit={create} style={{ marginTop: 16 }}>
          <h2>New experiment plan</h2>
          <select name="campaign_id">{plannable.map((c) => <option key={c.campaign_id} value={c.campaign_id}>{c.name} ({c.status})</option>)}</select>{" "}
          <button type="submit" disabled={plannable.length === 0}>Create draft plan</button>
          {plannable.length === 0 && <p>No approved campaign yet. Approve one on the Campaigns page first.</p>}
        </form>
      )}

      {/* Verdicts for all experiments */}
      <Results call={call} role={role} />

      {/* The open plan */}
      {plan && (
        <section style={{ marginTop: 24, borderTop: "2px solid #ccc" }}>
          <h2>{plan.experiment_id} <small>version {plan.version} ({plan.status})</small></h2>
          <p>
            Versions: {versions.map((v) => (
              <button key={v.version} onClick={() => run(() => open(plan.experiment_id, v.version), `Version ${v.version}`)} style={{ marginRight: 4 }}>
                v{v.version} {v.status}
              </button>
            ))}
          </p>

          <h3>Pre-registered plan</h3>
          <ul>
            <li>Customers: {plan.population.eligible} eligible ({plan.population.excluded} excluded). List fingerprint {plan.population.fingerprint.slice(0, 12)}…</li>
            <li>Split: {Object.entries(plan.split).map(([arm, share]) => `${arm} ${Math.round(share * 100)}%`).join(", ")}. Seed {plan.seed}.</li>
            <li>Primary metric: {plan.primary_metric}. Companion: {plan.companion_metric}.</li>
            <li>Practical effect: INR {plan.practical_effect_inr} per customer. Guardrail: no more than INR {plan.guardrail_inr} lost per customer.</li>
            <li>{plan.confidence_level * 100}% confidence. At least {plan.min_n_per_arm} customers per arm. Split-ratio alarm below p = {plan.srm_p_cutoff}.</li>
            <li>Purchases count for {plan.purchase_window_days} days; results mature after {plan.maturity_days} days. Start {plan.starts_at}; one fixed look at {plan.analysis_at}.</li>
            <li>Multiple comparisons: {plan.multiple_testing}. Grouping method: {plan.cluster_model_version}.</li>
            <li>Analysis: {plan.analysis_method}</li>
            <li>Plan fingerprint: {plan.plan_hash ?? "not frozen yet"}</li>
          </ul>

          {/* Actions that depend on the status and on the role */}
          <h3>Actions</h3>
          {canEdit && plan.status === "DRAFT" && (
            <button onClick={() => {
              const value = prompt("Practical effect threshold (INR per customer)", String(plan.practical_effect_inr));
              if (value) act("", { settings: { practical_effect_inr: Number(value) } }, "Draft updated", "PATCH");
            }}>Change effect threshold</button>
          )}{" "}
          {isManager && plan.status === "DRAFT" && <button onClick={() => act("/freeze", undefined, "Plan frozen")}>Freeze plan</button>}
          {isManager && plan.status === "FROZEN" && !assigned && <button onClick={() => act("/assign", undefined, "Customers assigned")}>Assign customers</button>}
          {canCheck && assigned && (
            <>
              <button onClick={() => act("/diagnostics", undefined, "Checks recorded")}>Run health checks</button>{" "}
              <button onClick={() => act("/peek", {}, "Look recorded as interim")}>Log a look at the results (early)</button>
            </>
          )}
          {role === "viewer" && <p>Viewers can read only.</p>}

          {/* Who is in which arm */}
          {manifest && (
            <div>
              <h3>Assignment</h3>
              <table border={1} cellPadding={6} style={{ borderCollapse: "collapse" }}>
                <thead><tr><th>Arm</th><th>Customers</th></tr></thead>
                <tbody>
                  {Object.entries(manifest.arm_counts).map(([arm, n]) => (
                    <tr key={arm}><td>{arm === "CONTROL" ? "CONTROL (no message)" : arm === "POOL" ? "POOL (rollout, untouched)" : `Variant ${arm}`}</td><td>{n}</td></tr>
                  ))}
                </tbody>
              </table>
              <p>{manifest.total} customers, seed {manifest.seed}. Fingerprint {manifest.assignment_fingerprint?.slice(0, 16)}…</p>
              {proof && (
                <p style={{ color: proof.identical ? "green" : "crimson" }}>
                  Re-run proof: {proof.identical ? `redrawing from the plan gives the same arm for all ${proof.customers} customers.` : `${proof.differences} customers differ from a redraw.`}
                </p>
              )}
              {gate && (
                <p style={{ color: gate.winner_allowed ? "green" : "darkorange" }}>
                  Can a winner be called now? {gate.winner_allowed ? "Yes" : `No: ${gate.blockers.join(", ")}`}
                </p>
              )}
            </div>
          )}

          {/* The health-check log */}
          {checks.length > 0 && (
            <div>
              <h3>Health checks</h3>
              <table border={1} cellPadding={6} style={{ borderCollapse: "collapse", width: "100%" }}>
                <thead><tr><th>When</th><th>Check</th><th>Result</th><th>Details</th></tr></thead>
                <tbody>
                  {checks.map((c) => (
                    <tr key={c.diagnostic_id}>
                      <td>{c.created_at}</td><td>{c.kind}</td>
                      <td style={{ color: c.status === "FLAGGED" ? "crimson" : undefined }}>{c.status}</td>
                      <td><details><summary>show</summary><pre style={{ overflow: "auto" }}>{JSON.stringify(c.details, null, 2)}</pre></details></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </main>
  );
}
