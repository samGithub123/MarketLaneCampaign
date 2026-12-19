"use client";
// The Marketing AI page, shown at /marketing-ai. Ask a question; the answer comes with the records behind it.
// It only reads: there is no button here that changes a campaign.

// React tools for state and for running code when the page opens
import { useEffect, useState } from "react";

// Where the backend API runs
const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// The shapes of the data the API sends
type Value = string | number | boolean | null;
type Evidence = {
  tool: string; mode: string; summary: string; facts: Record<string, unknown>; rows: Record<string, Value>[];
  total_rows: number; sources: string[]; caveats: string[];
};
type Answer = {
  status: string; reason: string | null; answer: string; evidence: Evidence | null; worded_by_model: boolean; trace_id: string;
};
type Turn = Answer & { question: string };

// Questions to start with
const EXAMPLES = [
  "What was sent on 2026-01-05?",
  "How did the quiet-app regulars respond to the two messages?",
  "Who never responded among the lapsed buyers?",
  "Which message should we scale?",
  "Why was CU000008 excluded?",
  "Which sends are pending or failed?",
  "Did anyone click the real email?",
];

// The records behind one answer, as a table
function Records({ rows }: { rows: Record<string, Value>[] }) {
  if (!rows.length) return null;
  // Every column that appears in any row
  const columns = Array.from(new Set(rows.flatMap((row) => Object.keys(row))));
  return (
    <div style={{ overflowX: "auto" }}>
      <table style={{ borderCollapse: "collapse", fontSize: 14 }}>
        <thead>
          <tr>{columns.map((c) => <th key={c} style={cell}>{c.replace(/_/g, " ")}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>{columns.map((c) => <td key={c} style={cell}>{row[c] === null || row[c] === undefined ? "-" : String(row[c])}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// The border and spacing of a table cell
const cell = { border: "1px solid #ccc", padding: "4px 8px", textAlign: "left" as const, verticalAlign: "top" as const };

export default function MarketingAI() {
  // The sign-in, shared with the other pages
  const [token, setToken] = useState<string | null>(null);
  const [role, setRole] = useState<string | null>(null);
  // The question being typed, earlier answers (newest first), and progress
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Keep the sign-in for this browser tab
  useEffect(() => {
    setToken(sessionStorage.getItem("token"));
    setRole(sessionStorage.getItem("role"));
  }, []);

  // Forget the sign-in
  const signOut = () => {
    sessionStorage.clear();
    setToken(null); setRole(null); setTurns([]);
  };

  // Sign in with a username and password
  const signIn = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setError(null);
    try {
      const response = await fetch(`${API}/auth/login`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: form.get("username"), password: form.get("password") }),
      });
      if (!response.ok) throw new Error("Sign-in failed");
      const result = await response.json();
      sessionStorage.setItem("token", result.access_token);
      sessionStorage.setItem("role", result.role);
      setToken(result.access_token);
      setRole(result.role);
    } catch (problem) {
      setError((problem as Error).message);
    }
  };

  // Send one question and add the answer to the top of the list
  const ask = async (text: string) => {
    if (!text.trim() || busy) return;
    setBusy(true);
    setError(null);
    try {
      const response = await fetch(`${API}/assistant/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({ question: text }),
      });
      // An expired sign-in goes back to the form
      if (response.status === 401) {
        signOut();
        throw new Error("Please sign in again");
      }
      if (!response.ok) throw new Error("The question could not be answered");
      const result: Answer = await response.json();
      setTurns((earlier) => [{ ...result, question: text }, ...earlier]);
      setQuestion("");
    } catch (problem) {
      setError((problem as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const page = { fontFamily: "sans-serif", maxWidth: 900, margin: "0 auto", padding: 16 };

  // Not signed in: show only the sign-in form
  if (!token) {
    return (
      <main style={{ ...page, maxWidth: 400 }}>
        <h1>Marketing AI</h1>
        <form onSubmit={signIn}>
          <p><input name="username" placeholder="username (viewer, analyst, manager, approver)" style={{ width: "100%" }} /></p>
          <p><input name="password" type="password" placeholder="password" style={{ width: "100%" }} /></p>
          <button type="submit">Sign in</button>
        </form>
        {error && <p style={{ color: "crimson" }}>{error}</p>}
      </main>
    );
  }

  return (
    <main style={page}>
      <h1>Marketing AI</h1>
      <p>Signed in as {role}. <button onClick={signOut}>Sign out</button></p>
      <p>Ask about campaigns, results and sends. This page only reads; it cannot approve, launch or change anything.</p>

      <form onSubmit={(event) => { event.preventDefault(); ask(question); }} style={{ display: "flex", gap: 8 }}>
        <input value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={500} placeholder="Type a question" style={{ flex: 1, padding: 6 }} />
        <button type="submit" disabled={busy || !question.trim()}>{busy ? "Looking..." : "Ask"}</button>
      </form>
      <p>
        {EXAMPLES.map((example) => (
          <button key={example} onClick={() => ask(example)} disabled={busy} style={{ marginRight: 6, marginBottom: 6, fontSize: 13 }}>{example}</button>
        ))}
      </p>
      {error && <p style={{ color: "crimson" }}>{error}</p>}

      {turns.map((turn) => (
        <section key={turn.trace_id} style={{ border: "1px solid #ccc", borderRadius: 6, padding: 12, marginBottom: 12 }}>
          <p style={{ marginTop: 0 }}><strong>{turn.question}</strong></p>
          <p style={{ color: turn.status === "REFUSED" || turn.status === "FORBIDDEN" ? "crimson" : "black" }}>{turn.answer}</p>
          <p style={{ fontSize: 13, color: "#555" }}>
            Status: {turn.status}{turn.reason ? ` (${turn.reason})` : ""}
            {turn.evidence && turn.evidence.mode !== "NONE" && <> | Data: <strong>{turn.evidence.mode}</strong></>}
            {" | "}{turn.worded_by_model ? "Worded by AI" : "Written by code"}
          </p>
          {turn.evidence && (
            <details>
              <summary>Records behind this answer ({turn.evidence.total_rows} rows)</summary>
              <p><em>From the records:</em> {turn.evidence.summary}</p>
              <Records rows={turn.evidence.rows} />
              {turn.evidence.total_rows > turn.evidence.rows.length && <p>Showing {turn.evidence.rows.length} of {turn.evidence.total_rows} rows.</p>}
              {turn.evidence.caveats.length > 0 && <ul>{turn.evidence.caveats.map((c) => <li key={c}>{c}</li>)}</ul>}
              <p style={{ fontSize: 13, color: "#555" }}>Query: {turn.evidence.tool} | Sources: {turn.evidence.sources.join(", ") || "none"}</p>
            </details>
          )}
          <p style={{ fontSize: 12, color: "#777", marginBottom: 0 }}>Trace: {turn.trace_id}</p>
        </section>
      ))}
    </main>
  );
}
