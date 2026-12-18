"use client";
// The Campaigns page, shown at /campaigns. It signs in, then lists, creates, checks and approves campaigns.

// React tools for state and for running code when the page opens
import { useCallback, useEffect, useState } from "react";

// Where the backend API runs
const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// The shapes of the data the API sends
type Campaign = { campaign_id: string; name: string; status: string; group: string; channel: string; created_by: string };
type Variant = { label: string; offer_id: string; language: string; subject: string | null; body: string };
type Detail = Campaign & {
  hypothesis: string; control_share: number; group_profile: string; group_caution: string; group_size: number; variants: Variant[];
};
type Audience = {
  members: number; eligible: number; excluded: number; exclusion_reasons: Record<string, number>; per_arm: number; small_group_warning: boolean;
};
type Group = { cluster_id: number; name: string; size: number };
type Offer = { offer_id: string; category: string; offer_type: string; discount_pct: number; discount_cap_inr: number; valid_until: string };
type Approval = { approval_id: string; status: string; decided_by: string | null; decision_note: string | null; frozen: unknown };

// The text of an error answer from the API, whatever shape it has
function explain(body: any): string {
  const detail = body?.detail;
  if (typeof detail === "string") return detail;
  if (detail?.message) return detail.message + (detail.reasons?.length ? ` (${detail.reasons.join(", ")})` : "");
  return "Something went wrong";
}

export default function Campaigns() {
  // Who is signed in
  const [token, setToken] = useState<string | null>(null);
  const [role, setRole] = useState<string | null>(null);
  // Data from the API
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [groups, setGroups] = useState<Group[]>([]);
  const [offers, setOffers] = useState<Offer[]>([]);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [audience, setAudience] = useState<Audience | null>(null);
  const [approvals, setApprovals] = useState<Approval[]>([]);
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

  // Reload the campaign list
  const loadList = useCallback(async () => setCampaigns(await call("/campaigns")), [call]);
  // Open one campaign: its detail, audience and approval record
  const open = useCallback(
    async (id: string) => {
      setDetail(await call(`/campaigns/${id}`));
      setAudience(await call(`/campaigns/${id}/audience`));
      setApprovals(await call(`/campaigns/${id}/approval`));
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
      setOffers(await call("/offers"));
      setGroups((await call("/segments")).groups);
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
    setToken(null); setRole(null); setDetail(null); setCampaigns([]);
  };

  // Create a draft campaign
  const create = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    run(async () => {
      const made = await call("/campaigns", "POST", { name: form.get("name"), cluster_id: Number(form.get("cluster_id")), channel: form.get("channel") });
      await loadList();
      await open(made.campaign_id);
    }, "Draft created");
  };
  // Add a message variant
  const addVariant = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    run(async () => {
      await call(`/campaigns/${detail!.campaign_id}/variants`, "POST", {
        label: form.get("label"), offer_id: form.get("offer_id"), language: form.get("language"),
        subject: form.get("subject") || null, body: form.get("body"),
      });
      await open(detail!.campaign_id);
    }, "Variant added");
  };
  // Any action on the open campaign: send it, then reload everything
  const act = (path: string, body: unknown, done: string, method = "POST") =>
    run(async () => {
      await call(`/campaigns/${detail!.campaign_id}${path}`, method, body);
      await loadList();
      await open(detail!.campaign_id);
    }, done);

  // Which actions this role may use (the server checks again, so this only hides buttons)
  const canEdit = role === "analyst" || role === "manager";
  const isManager = role === "manager";
  const isApprover = role === "approver";

  // Not signed in: show only the sign-in form
  if (!token) {
    return (
      <main style={{ fontFamily: "sans-serif", maxWidth: 400, margin: "0 auto", padding: 16 }}>
        <h1>Campaigns</h1>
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
      <h1>Campaigns</h1>
      <p>Signed in as <strong>{role}</strong> <button onClick={signOut}>Sign out</button></p>
      {message && <p style={{ color: message.error ? "crimson" : "green" }}>{message.text}</p>}

      {/* The list of campaigns */}
      <table border={1} cellPadding={6} style={{ borderCollapse: "collapse", width: "100%" }}>
        <thead><tr><th>Name</th><th>Group</th><th>Channel</th><th>Status</th><th>Created by</th><th></th></tr></thead>
        <tbody>
          {campaigns.map((c) => (
            <tr key={c.campaign_id}>
              <td>{c.name}</td><td>{c.group}</td><td>{c.channel}</td><td>{c.status}</td><td>{c.created_by}</td>
              <td><button onClick={() => run(() => open(c.campaign_id), "Opened")}>Open</button></td>
            </tr>
          ))}
        </tbody>
      </table>

      {/* Create a campaign (analyst or manager) */}
      {canEdit && (
        <form onSubmit={create} style={{ marginTop: 16 }}>
          <h2>New campaign</h2>
          <input name="name" placeholder="Name" required minLength={3} />{" "}
          <select name="cluster_id">{groups.map((g) => <option key={g.cluster_id} value={g.cluster_id}>{g.name} ({g.size})</option>)}</select>{" "}
          <select name="channel"><option>EMAIL</option><option>PUSH</option></select>{" "}
          <button type="submit">Create draft</button>
        </form>
      )}

      {/* The open campaign */}
      {detail && (
        <section style={{ marginTop: 24, borderTop: "2px solid #ccc" }}>
          <h2>{detail.name} <small>({detail.status})</small></h2>
          <p><strong>Group:</strong> {detail.group} ({detail.group_size} customers). {detail.group_profile}</p>
          <p><strong>Hypothesis:</strong> {detail.hypothesis}</p>
          <p><strong>Caution:</strong> {detail.group_caution}</p>
          <p><strong>No-message share:</strong> {Math.round(detail.control_share * 100)}%</p>

          {/* Who can be contacted, and why the others cannot */}
          {audience && (
            <div>
              <h3>Audience</h3>
              <p>{audience.eligible} of {audience.members} can be contacted ({audience.excluded} excluded). About {audience.per_arm} per test arm.</p>
              {audience.small_group_warning && <p style={{ color: "darkorange" }}>Too few customers per arm for a reliable test.</p>}
              <ul>{Object.entries(audience.exclusion_reasons).map(([reason, count]) => <li key={reason}>{reason}: {count}</li>)}</ul>
            </div>
          )}

          {/* The message variants */}
          <h3>Messages</h3>
          {detail.variants.length === 0 && <p>No variants yet.</p>}
          {detail.variants.map((v) => (
            <div key={v.label} style={{ border: "1px solid #ccc", padding: 8, marginBottom: 8 }}>
              <strong>Variant {v.label}</strong> ({v.offer_id}, {v.language}) {v.subject && <em>{v.subject}</em>}
              <p>{v.body}</p>
              {canEdit && detail.status === "DRAFT" && (
                <button onClick={() => act(`/variants/${v.label}`, undefined, `Variant ${v.label} removed`, "DELETE")}>Remove</button>
              )}
            </div>
          ))}
          {canEdit && detail.status === "DRAFT" && (
            <form onSubmit={addVariant}>
              <select name="label"><option>A</option><option>B</option><option>C</option></select>{" "}
              <select name="offer_id">
                {offers.map((o) => <option key={o.offer_id} value={o.offer_id}>{o.offer_id}: {o.category}, {o.discount_pct * 100}% up to INR {o.discount_cap_inr}</option>)}
              </select>{" "}
              <select name="language"><option>English</option><option>Hindi</option></select>
              <p><input name="subject" placeholder="Subject (email)" style={{ width: "100%" }} /></p>
              <p><textarea name="body" placeholder="Message" required rows={3} style={{ width: "100%" }} /></p>
              <button type="submit">Add variant</button>
            </form>
          )}

          {/* Actions that depend on the status and on the role */}
          <h3>Actions</h3>
          {isManager && detail.status === "DRAFT" && <button onClick={() => act("/request-approval", undefined, "Sent for approval")}>Request approval</button>}
          {isApprover && detail.status === "PENDING_APPROVAL" && (
            <>
              <button onClick={() => act("/approve", { note: "Approved in the workspace" }, "Approved and frozen")}>Approve</button>{" "}
              <button onClick={() => { const note = prompt("Why is it rejected?"); if (note) act("/reject", { note }, "Rejected"); }}>Reject</button>
            </>
          )}
          {canEdit && detail.status === "REJECTED" && <button onClick={() => act("/revise", undefined, "Back to draft")}>Revise</button>}
          {(isManager || isApprover) && ["APPROVED", "SCHEDULED"].includes(detail.status) && <button onClick={() => act("/recheck", {}, "Audience rechecked")}>Recheck audience</button>}{" "}
          {isManager && detail.status === "APPROVED" && <button onClick={() => act("/schedule", undefined, "Schedule requested")}>Schedule</button>}
          {!["DRAFT", "PENDING_APPROVAL", "REJECTED", "APPROVED", "SCHEDULED"].includes(detail.status) && <p>No actions for this status.</p>}
          {role === "viewer" && <p>Viewers can read only.</p>}

          {/* The approval history, including the frozen record */}
          {approvals.length > 0 && (
            <div>
              <h3>Approval record</h3>
              {approvals.map((a) => (
                <details key={a.approval_id}>
                  <summary>{a.approval_id}: {a.status}{a.decided_by ? ` by ${a.decided_by}` : ""} {a.decision_note ? `(${a.decision_note})` : ""}</summary>
                  <pre style={{ overflow: "auto" }}>{a.frozen ? JSON.stringify(a.frozen, null, 2) : "Nothing frozen yet."}</pre>
                </details>
              ))}
            </div>
          )}
        </section>
      )}
    </main>
  );
}
