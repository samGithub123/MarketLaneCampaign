"use client";
// The Delivery page, shown at /delivery: the state of every live email. It only reads.

// React tools for state and for running code when the page opens
import { useCallback, useEffect, useState } from "react";

// Where the backend API runs
const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// The shapes of the data the API sends
type Send = {
  send_id: string; campaign: string | null; recipient_id: string; variant_label: string; routing: string; mode: string; state: string;
  hold_reason: string | null; attempts: number; queued_at: string; accepted_at: string | null; trace_id: string; actions: string[];
};
type Status = { states: Record<string, number>; recipients: Record<string, number>; sends: Send[] };

// The border and spacing of a table cell
const cell = { border: "1px solid #ccc", padding: "4px 8px", textAlign: "left" as const, verticalAlign: "top" as const };

// "ACCEPTED 1, BLOCKED 2", or "none"
const summary = (counts: Record<string, number>) => Object.entries(counts).map(([k, v]) => `${k} ${v}`).join(", ") || "none";

export default function Delivery() {
  // The sign-in, shared with the other pages
  const [token, setToken] = useState<string | null>(null);
  const [data, setData] = useState<Status | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Read the latest status
  const load = useCallback(async () => {
    if (!token) return;
    setError(null);
    const response = await fetch(`${API}/delivery/status`, { headers: { Authorization: `Bearer ${token}` } });
    if (response.ok) setData(await response.json());
    else setError(response.status === 401 ? "Please sign in again on the Campaigns page" : "Could not read the delivery status");
  }, [token]);

  useEffect(() => setToken(sessionStorage.getItem("token")), []);
  useEffect(() => { load().catch(() => setError("The API is not running")); }, [load]);

  return (
    <main style={{ fontFamily: "sans-serif", maxWidth: 1000, margin: "0 auto", padding: 16 }}>
      <h1>Delivery status</h1>
      {!token && <p>Sign in on the <a href="/campaigns">Campaigns page</a> first, then come back here.</p>}
      {error && <p style={{ color: "crimson" }}>{error}</p>}
      {data && (
        <>
          <p><strong>LIVE_TEST</strong> email. "Accepted" means the mail provider took the message; delivery and opening are not reported.</p>
          <p>Sends: {summary(data.states)} | Recipients: {summary(data.recipients)} <button onClick={() => load()}>Refresh</button></p>
          <div style={{ overflowX: "auto" }}>
            <table style={{ borderCollapse: "collapse", fontSize: 14 }}>
              <thead>
                <tr>{["send", "campaign", "recipient", "message", "route", "state", "reason", "attempts", "queued", "recipient did", "trace"].map((h) => <th key={h} style={cell}>{h}</th>)}</tr>
              </thead>
              <tbody>
                {data.sends.map((s) => (
                  <tr key={s.send_id}>
                    <td style={cell}>{s.send_id}</td><td style={cell}>{s.campaign ?? "-"}</td><td style={cell}>{s.recipient_id}</td>
                    <td style={cell}>{s.variant_label}</td><td style={cell}>{s.routing}</td><td style={cell}>{s.state}</td>
                    <td style={cell}>{s.hold_reason ?? "-"}</td><td style={cell}>{s.attempts}</td>
                    <td style={cell}>{new Date(s.queued_at).toLocaleString()}</td><td style={cell}>{s.actions.join(", ") || "nothing yet"}</td>
                    <td style={{ ...cell, fontSize: 11 }}>{s.trace_id}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {data.sends.length === 0 && <p>No live email has been queued.</p>}
        </>
      )}
    </main>
  );
}
