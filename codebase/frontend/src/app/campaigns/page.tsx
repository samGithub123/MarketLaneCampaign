"use client";
// The Campaigns page, shown at /campaigns. It lists, creates, checks and approves campaigns.

import { useCallback, useEffect, useState } from "react";
import { Protected, useAuth } from "@/components/auth";
import { Badge, PageHead, Stat, useToast, words } from "@/components/ui";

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

function Workspace() {
  const { role, call } = useAuth();
  // Data from the API
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [groups, setGroups] = useState<Group[]>([]);
  const [offers, setOffers] = useState<Offer[]>([]);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [audience, setAudience] = useState<Audience | null>(null);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  // Whether the new-campaign form is showing
  const [creating, setCreating] = useState(false);
  const { run, toast } = useToast();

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

  // Load the lists when the page opens
  useEffect(() => {
    run(async () => {
      await loadList();
      setOffers(await call("/offers"));
      setGroups((await call("/segments")).groups);
    });
  }, [call, loadList, run]);

  // Create a draft campaign
  const create = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    run(async () => {
      const made = await call("/campaigns", "POST", { name: form.get("name"), cluster_id: Number(form.get("cluster_id")), channel: form.get("channel") });
      await loadList();
      await open(made.campaign_id);
      setCreating(false);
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

  return (
    <>
      <PageHead title="Campaigns" actions={canEdit && <button className="primary" onClick={() => setCreating(!creating)}>{creating ? "Close" : "+ New campaign"}</button>}>
        Draft messages, check who may be contacted, and approve. An approved campaign is frozen.
        {role === "viewer" && " Viewers can read only."}
      </PageHead>

      {/* Create a campaign (analyst or manager) */}
      {canEdit && creating && (
        <form onSubmit={create} className="card">
          <div className="card-head"><h2>New campaign</h2></div>
          <div className="form-row">
            <label>Name<input name="name" required minLength={3} /></label>
            <label>Customer group<select name="cluster_id">{groups.map((g) => <option key={g.cluster_id} value={g.cluster_id}>{g.name} ({g.size})</option>)}</select></label>
            <label>Channel<select name="channel"><option>EMAIL</option><option>PUSH</option></select></label>
            <button type="submit" className="primary">Create draft</button>
          </div>
        </form>
      )}

      {/* The list of campaigns */}
      <section className="card">
        {campaigns.length === 0 ? (
          <div className="empty">No campaigns yet.</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Name</th><th>Group</th><th>Channel</th><th>Status</th><th>Created by</th><th></th></tr></thead>
              <tbody>
                {campaigns.map((c) => (
                  <tr key={c.campaign_id} className={detail?.campaign_id === c.campaign_id ? "selected" : ""}>
                    <td><strong>{c.name}</strong><div className="mono">{c.campaign_id}</div></td>
                    <td>{c.group}</td><td>{c.channel}</td><td><Badge status={c.status} /></td><td>{c.created_by}</td>
                    <td className="num"><button className="small" onClick={() => run(() => open(c.campaign_id))}>Open</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* The open campaign */}
      {detail && (
        <>
          <section className="card">
            <div className="card-head">
              <div className="actions"><h2>{detail.name}</h2><Badge status={detail.status} /></div>
              {/* Actions that depend on the status and on the role */}
              <div className="actions">
                {isManager && detail.status === "DRAFT" && <button className="primary" onClick={() => act("/request-approval", undefined, "Sent for approval")}>Request approval</button>}
                {isApprover && detail.status === "PENDING_APPROVAL" && (
                  <>
                    <button className="primary" onClick={() => act("/approve", { note: "Approved in the workspace" }, "Approved and frozen")}>Approve</button>
                    <button className="danger" onClick={() => { const note = prompt("Why is it rejected?"); if (note) act("/reject", { note }, "Rejected"); }}>Reject</button>
                  </>
                )}
                {canEdit && detail.status === "REJECTED" && <button onClick={() => act("/revise", undefined, "Back to draft")}>Revise</button>}
                {(isManager || isApprover) && ["APPROVED", "SCHEDULED"].includes(detail.status) && <button onClick={() => act("/recheck", {}, "Audience rechecked")}>Recheck audience</button>}
                {isManager && detail.status === "APPROVED" && <button className="primary" onClick={() => act("/schedule", undefined, "Schedule requested")}>Schedule</button>}
              </div>
            </div>
            <dl className="facts">
              <dt>Group</dt><dd>{detail.group} ({detail.group_size.toLocaleString()} customers). {detail.group_profile}</dd>
              <dt>Hypothesis</dt><dd>{detail.hypothesis}</dd>
              <dt>Caution</dt><dd>{detail.group_caution}</dd>
              <dt>No-message share</dt><dd>{Math.round(detail.control_share * 100)}%</dd>
            </dl>
          </section>

          {/* Who can be contacted, and why the others cannot */}
          {audience && (
            <section className="card">
              <div className="card-head"><h2>Audience</h2></div>
              <div className="stats">
                <Stat label="In the group" value={audience.members.toLocaleString()} />
                <Stat label="Can be contacted" value={audience.eligible.toLocaleString()} />
                <Stat label="Excluded" value={audience.excluded.toLocaleString()} />
                <Stat label="Per test arm" value={`~${audience.per_arm}`} />
              </div>
              {audience.small_group_warning && <p className="note warn">Too few customers per arm for a reliable test.</p>}
              {Object.keys(audience.exclusion_reasons).length > 0 && (
                <div className="table-wrap">
                  <table>
                    <thead><tr><th>Why excluded</th><th className="num">Customers</th><th style={{ width: "40%" }}></th></tr></thead>
                    <tbody>
                      {Object.entries(audience.exclusion_reasons).map(([reason, count]) => (
                        <tr key={reason}>
                          <td>{words(reason)}</td><td className="num">{count}</td>
                          <td><div className="bar"><i style={{ width: `${(count / Math.max(audience.excluded, 1)) * 100}%` }} /></div></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}

          {/* The message variants */}
          <section className="card">
            <div className="card-head"><h2>Messages</h2></div>
            {detail.variants.length === 0 && <div className="empty">No variants yet.</div>}
            <div className="grid">
              {detail.variants.map((v) => (
                <article key={v.label} className="card">
                  <div className="card-head">
                    <h2>Variant {v.label}</h2>
                    <span><span className="badge info">{v.offer_id}</span> <span className="badge">{v.language}</span></span>
                  </div>
                  {v.subject && <p><strong>{v.subject}</strong></p>}
                  <p>{v.body}</p>
                  {canEdit && detail.status === "DRAFT" && (
                    <button className="small danger" onClick={() => act(`/variants/${v.label}`, undefined, `Variant ${v.label} removed`, "DELETE")}>Remove</button>
                  )}
                </article>
              ))}
            </div>
            {canEdit && detail.status === "DRAFT" && (
              <form onSubmit={addVariant}>
                <h3>Add a variant</h3>
                <div className="form-row">
                  <label>Label<select name="label"><option>A</option><option>B</option><option>C</option></select></label>
                  <label>Offer<select name="offer_id">
                    {offers.map((o) => <option key={o.offer_id} value={o.offer_id}>{o.offer_id}: {o.category}, {o.discount_pct * 100}% up to INR {o.discount_cap_inr}</option>)}
                  </select></label>
                  <label>Language<select name="language"><option>English</option><option>Hindi</option></select></label>
                </div>
                <div className="stack">
                  <label>Subject (email)<input name="subject" /></label>
                  <label>Message<textarea name="body" required rows={3} /></label>
                  <div><button type="submit" className="primary">Add variant</button></div>
                </div>
              </form>
            )}
          </section>

          {/* The approval history, including the frozen record */}
          {approvals.length > 0 && (
            <section className="card">
              <div className="card-head"><h2>Approval record</h2></div>
              {approvals.map((a) => (
                <details key={a.approval_id}>
                  <summary>{a.approval_id}: {a.status}{a.decided_by ? ` by ${a.decided_by}` : ""} {a.decision_note ? `(${a.decision_note})` : ""}</summary>
                  <pre>{a.frozen ? JSON.stringify(a.frozen, null, 2) : "Nothing frozen yet."}</pre>
                </details>
              ))}
            </section>
          )}
        </>
      )}
      {toast}
    </>
  );
}

export default function Campaigns() {
  return <Protected title="Campaigns"><Workspace /></Protected>;
}
