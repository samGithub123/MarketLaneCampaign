"use client";
// The Marketing AI page, shown at /marketing-ai. Ask a question; the answer comes with the records behind it.
// It only reads: there is no button here that changes a campaign.

import { useState } from "react";
import { Protected, useAuth } from "@/components/auth";
import { Badge, PageHead, useToast } from "@/components/ui";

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
    <div className="table-wrap">
      <table>
        <thead>
          <tr>{columns.map((c) => <th key={c}>{c.replace(/_/g, " ")}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>{columns.map((c) => <td key={c}>{row[c] === null || row[c] === undefined ? "-" : String(row[c])}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Assistant() {
  const { call } = useAuth();
  // The question being typed, earlier answers (newest first), and progress
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const { run, toast } = useToast();

  // Send one question and add the answer to the top of the list
  const ask = async (text: string) => {
    if (!text.trim() || busy) return;
    setBusy(true);
    await run(async () => {
      const result: Answer = await call("/assistant/ask", "POST", { question: text });
      setTurns((earlier) => [{ ...result, question: text }, ...earlier]);
      setQuestion("");
    });
    setBusy(false);
  };

  return (
    <>
      <PageHead title="Marketing AI">
        Ask about campaigns, results and sends. This page only reads; it cannot approve, launch or change anything.
      </PageHead>

      <section className="card">
        <form className="ask" onSubmit={(event) => { event.preventDefault(); ask(question); }}>
          <input value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={500} placeholder="Type a question" aria-label="Question" />
          <button type="submit" className="primary" disabled={busy || !question.trim()}>{busy ? "Looking…" : "Ask"}</button>
        </form>
        <div className="chips">
          {EXAMPLES.map((example) => <button key={example} onClick={() => ask(example)} disabled={busy}>{example}</button>)}
        </div>
      </section>

      {turns.length === 0 && <div className="empty">Ask a question or choose an example above.</div>}

      {turns.map((turn) => (
        <section key={turn.trace_id} className="card">
          <p className="question">{turn.question}</p>
          <p className="answer">{turn.answer}</p>
          <div className="actions">
            <Badge status={turn.status} />
            {turn.reason && <span className="badge">{turn.reason}</span>}
            {turn.evidence && turn.evidence.mode !== "NONE" && <span className="badge info">Data: {turn.evidence.mode}</span>}
            <span className="badge">{turn.worded_by_model ? "Worded by AI" : "Written by code"}</span>
            <span className="mono">{turn.trace_id}</span>
          </div>
          {turn.evidence && (
            <details>
              <summary>Records behind this answer ({turn.evidence.total_rows} rows)</summary>
              <p style={{ marginTop: 8 }}><em>From the records:</em> {turn.evidence.summary}</p>
              <Records rows={turn.evidence.rows} />
              {turn.evidence.total_rows > turn.evidence.rows.length && <p className="muted">Showing {turn.evidence.rows.length} of {turn.evidence.total_rows} rows.</p>}
              {turn.evidence.caveats.length > 0 && <ul>{turn.evidence.caveats.map((c) => <li key={c}>{c}</li>)}</ul>}
              <p className="muted">Query: {turn.evidence.tool} · Sources: {turn.evidence.sources.join(", ") || "none"}</p>
            </details>
          )}
        </section>
      ))}
      {toast}
    </>
  );
}

export default function MarketingAI() {
  return <Protected title="Marketing AI"><Assistant /></Protected>;
}
