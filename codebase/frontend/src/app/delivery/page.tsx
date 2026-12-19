"use client";
// The Delivery page, shown at /delivery: the state of every live email. It only reads.

import { useCallback, useEffect, useState } from "react";
import { Protected, useAuth } from "@/components/auth";
import { Badge, PageHead, Stat, useToast, words } from "@/components/ui";

// The shapes of the data the API sends
type Send = {
  send_id: string; campaign: string | null; recipient_id: string; variant_label: string; routing: string; mode: string; state: string;
  hold_reason: string | null; attempts: number; queued_at: string; accepted_at: string | null; trace_id: string; actions: string[];
};
type Status = { states: Record<string, number>; recipients: Record<string, number>; sends: Send[] };

// Total of a set of counts
const total = (counts: Record<string, number>) => Object.values(counts).reduce((sum, n) => sum + n, 0);
// "Accepted 1, Blocked 2", or "none"
const summary = (counts: Record<string, number>) => Object.entries(counts).map(([k, v]) => `${words(k)} ${v}`).join(", ") || "none";

function DeliveryStatus() {
  const { call } = useAuth();
  const [data, setData] = useState<Status | null>(null);
  const { run, toast } = useToast();

  // Read the latest status
  const load = useCallback(async () => setData(await call("/delivery/status")), [call]);
  useEffect(() => { run(load); }, [load, run]);

  return (
    <>
      <PageHead title="Delivery status" actions={<button onClick={() => run(load, "Refreshed")}>Refresh</button>}>
        <span className="badge info">LIVE_TEST</span> email. “Accepted” means the mail provider took the message; delivery and opening are not reported.
      </PageHead>

      {data && (
        <>
          <div className="stats">
            <Stat label="Sends" value={total(data.states)} hint={summary(data.states)} />
            <Stat label="Recipients" value={total(data.recipients)} hint={summary(data.recipients)} />
          </div>
          <section className="card">
            {data.sends.length === 0 ? (
              <div className="empty">No live email has been queued.</div>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>{["Send", "Campaign", "Recipient", "Message", "State", "Attempts", "Queued", "Recipient did", "Trace"].map((h) => <th key={h}>{h}</th>)}</tr>
                  </thead>
                  <tbody>
                    {data.sends.map((s) => (
                      <tr key={s.send_id}>
                        <td className="mono">{s.send_id}</td>
                        <td>{s.campaign ?? "-"}</td>
                        <td className="mono">{s.recipient_id}</td>
                        <td>{s.variant_label} <span className="badge">{s.routing}</span></td>
                        <td><Badge status={s.state} />{s.hold_reason && <div className="muted">{words(s.hold_reason)}</div>}</td>
                        <td className="num">{s.attempts}</td>
                        <td>{new Date(s.queued_at).toLocaleString()}</td>
                        <td>
                          {s.actions.length
                            ? s.actions.map((a) => <span key={a} className="badge good" style={{ marginRight: 4 }}>{words(a)}</span>)
                            : <span className="muted">nothing yet</span>}
                        </td>
                        <td className="mono" title={s.trace_id}>{s.trace_id.slice(0, 12)}…</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
      {toast}
    </>
  );
}

export default function Delivery() {
  return <Protected title="Delivery status"><DeliveryStatus /></Protected>;
}
