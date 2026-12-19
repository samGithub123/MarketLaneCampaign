"use client";
// Small parts used by several pages: page heading, status label, number tile and the message after an action.

import { useCallback, useEffect, useState, type ReactNode } from "react";

// The heading of a page, with a short explanation and optional buttons on the right
export function PageHead({ title, children, actions }: { title: string; children?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="head">
      <div>
        <h1>{title}</h1>
        {children && <p>{children}</p>}
      </div>
      {actions && <div className="actions">{actions}</div>}
    </header>
  );
}

// Which colour each status gets
const TONES: Record<string, string> = {
  APPROVED: "good", ACCEPTED: "good", OPTED_IN: "good", FROZEN: "good", SCALE: "good", PASS: "good", OK: "good", ANSWERED: "good",
  PENDING_APPROVAL: "warn", PENDING: "warn", QUEUED: "warn", ATTEMPTED: "warn", INCONCLUSIVE: "warn",
  DRAFT: "info", SCHEDULED: "info", RUNNING: "info", "CONTINUE TESTING": "info", INTERIM: "info",
  REJECTED: "bad", BLOCKED: "bad", FAILED: "bad", FLAGGED: "bad", "PAUSE/HARM": "bad", OPTED_OUT: "bad", REFUSED: "bad", FORBIDDEN: "bad",
};

export function Badge({ status }: { status: string }) {
  return <span className={`badge ${TONES[status] ?? ""}`}>{status.replace(/_/g, " ")}</span>;
}

// One headline number
export function Stat({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) {
  return (
    <div className="stat">
      <span>{label}</span>
      <strong>{value}</strong>
      {hint && <small>{hint}</small>}
    </div>
  );
}

// A reason code such as CONSENT_OPTED_OUT written as words
export const words = (code: string) => code.charAt(0).toUpperCase() + code.slice(1).toLowerCase().replace(/_/g, " ");

type Note = { text: string; error: boolean };

// Runs an action and shows its outcome in a corner of the screen
export function useToast() {
  const [note, setNote] = useState<Note | null>(null);

  // Success messages go away by themselves; errors stay until closed
  useEffect(() => {
    if (!note || note.error) return;
    const timer = setTimeout(() => setNote(null), 3500);
    return () => clearTimeout(timer);
  }, [note]);

  const run = useCallback(async (action: () => Promise<unknown>, done?: string) => {
    try {
      await action();
      setNote(done ? { text: done, error: false } : null);
    } catch (problem) {
      setNote({ text: (problem as Error).message, error: true });
    }
  }, []);

  const toast = note && (
    <div className={`toast ${note.error ? "bad" : ""}`} role="status">
      <span>{note.text}</span>
      <button onClick={() => setNote(null)} aria-label="Close message">✕</button>
    </div>
  );
  return { run, toast };
}
