-- Logbook tables. trace_id links the records that belong to one action.

-- What was done, by whom, and whether it was allowed.
CREATE TABLE audit.trace_log (
    id            bigserial PRIMARY KEY,
    trace_id      text        NOT NULL,
    occurred_at   timestamptz NOT NULL DEFAULT now(),
    actor_id      text,
    actor_role    text,
    action        text        NOT NULL,
    mode          audit.mode,
    entity_type   text,
    entity_id     text,
    outcome       text        NOT NULL CHECK (outcome IN ('ALLOWED', 'BLOCKED', 'FAILED', 'RETRIED')),
    reason_code   text,
    detail        jsonb       NOT NULL DEFAULT '{}'
);
CREATE INDEX ix_trace_log_trace ON audit.trace_log (trace_id);

-- One row per AI model call (same fields as reference/templates/model_usage.csv).
CREATE TABLE audit.model_usage (
    id            bigserial PRIMARY KEY,
    run_id        text,
    purpose       text        NOT NULL,
    occurred_at   timestamptz NOT NULL DEFAULT now(),
    mode          audit.mode,
    provider      text        NOT NULL,
    model         text        NOT NULL,
    input_tokens  integer,
    output_tokens integer,
    cached_tokens integer,
    calls         integer     NOT NULL DEFAULT 1,
    latency_ms    integer,
    status        text        NOT NULL,
    currency      text,
    gross_cost    numeric(14, 6),   -- empty until a dated price is applied
    cash_cost     numeric(14, 6),
    trace_id      text        NOT NULL
);

-- One row per external service request; summarised into the cost report in Phase 9.
CREATE TABLE audit.tool_cost_ledger (
    id            bigserial PRIMARY KEY,
    occurred_at   timestamptz NOT NULL DEFAULT now(),
    service       text        NOT NULL,
    capability    text,
    mode          audit.mode,
    request_count integer     NOT NULL DEFAULT 1,
    retries       integer     NOT NULL DEFAULT 0,
    size_bytes    bigint,
    latency_ms    integer,
    status        text        NOT NULL,
    currency      text,
    gross_cost    numeric(14, 6),
    cash_cost     numeric(14, 6),
    trace_id      text        NOT NULL
);
