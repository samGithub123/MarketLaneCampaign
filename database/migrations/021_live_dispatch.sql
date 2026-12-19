-- Phase 7 step 2: what the dispatcher needs on each send, and a permanent log of every provider attempt.

ALTER TABLE delivery.sends ADD COLUMN variant_label       text        NOT NULL DEFAULT 'A';   -- which message (A, B)
ALTER TABLE delivery.sends ADD COLUMN routing             text        NOT NULL DEFAULT 'FIXTURE'
    CHECK (routing IN ('FIXTURE', 'SUPPORTED_WINNER'));       -- FIXTURE = a test route, never to be called a winner
ALTER TABLE delivery.sends ADD COLUMN queued_at           timestamptz NOT NULL DEFAULT now(); -- real time it was queued
ALTER TABLE delivery.sends ADD COLUMN next_attempt_at     timestamptz NOT NULL DEFAULT now(); -- not before this
ALTER TABLE delivery.sends ADD COLUMN attempts            integer     NOT NULL DEFAULT 0;     -- provider calls made
ALTER TABLE delivery.sends ADD COLUMN hold_reason         text;                               -- why it is waiting or blocked
ALTER TABLE delivery.sends ADD COLUMN provider_message_id text;                               -- the provider's receipt
ALTER TABLE delivery.sends ADD COLUMN accepted_at         timestamptz;                        -- accepted is NOT delivered or read

-- One row per call to a provider, whatever happened.
CREATE TABLE delivery.attempts (
    attempt_id          bigserial PRIMARY KEY,
    send_id             text        NOT NULL REFERENCES delivery.sends,
    attempt_number      integer     NOT NULL,
    provider            text        NOT NULL,                 -- 'fixture' or 'gmail'
    outcome             text        NOT NULL CHECK (outcome IN ('ACCEPTED', 'RETRY', 'REJECTED', 'UNKNOWN')),
    provider_message_id text,
    error               text,                                 -- short, without addresses or secrets
    latency_ms          integer     NOT NULL,
    cost_inr            numeric(10, 4) NOT NULL,
    attempted_at        timestamptz NOT NULL,
    trace_id            text        NOT NULL,
    UNIQUE (send_id, attempt_number)                          -- the same attempt cannot be logged twice
);
CREATE TRIGGER trg_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON delivery.attempts
FOR EACH STATEMENT EXECUTE FUNCTION public.reject_change();
