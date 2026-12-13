-- Core event tables. Later phases add columns and tables with new migrations.

-- Approved copy and offer, frozen: rows can be added but never changed.
CREATE TABLE campaign.message_snapshots (
    snapshot_id  text PRIMARY KEY,
    variant_id   text      NOT NULL,
    version      integer   NOT NULL,
    offer_id     text      NOT NULL REFERENCES source.offer_catalog,
    channel      text      NOT NULL CHECK (channel IN ('EMAIL', 'PUSH')),
    language     text      NOT NULL,
    subject      text,
    body         text      NOT NULL,
    content_hash text      NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (variant_id, version)
);

CREATE FUNCTION public.reject_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '%.% is immutable: % is not allowed', TG_TABLE_SCHEMA, TG_TABLE_NAME, TG_OP;
END $$;

CREATE TRIGGER trg_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE ON campaign.message_snapshots
FOR EACH STATEMENT EXECUTE FUNCTION public.reject_change();

-- Which arm each customer is in. One arm per customer per experiment version.
CREATE TABLE experiment.assignments (
    assignment_id      text PRIMARY KEY,
    experiment_id      text      NOT NULL,
    experiment_version integer   NOT NULL,
    customer_id        text      NOT NULL REFERENCES source.customers,
    cluster_id         text      NOT NULL,
    arm                text      NOT NULL CHECK (arm IN ('A', 'B', 'CONTROL', 'POOL')),
    seed               integer   NOT NULL,
    assigned_at        timestamp NOT NULL,          -- simulated business clock
    trace_id           text      NOT NULL,
    UNIQUE (experiment_id, experiment_version, customer_id)
);

-- Simulated outcomes. Linked to the assignment, so control customers can have purchases.
CREATE TABLE sim.events (
    event_id       text PRIMARY KEY,                -- stable id: a replay cannot add it twice
    assignment_id  text       NOT NULL REFERENCES experiment.assignments,
    mode           audit.mode NOT NULL DEFAULT 'SIMULATED' CHECK (mode = 'SIMULATED'),
    event_type     text       NOT NULL CHECK (event_type IN
        ('SENT', 'DELIVERY_FAILED', 'DELIVERED', 'OPENED', 'CLICKED', 'REPLIED',
         'UNSUBSCRIBED', 'PURCHASED', 'REFUNDED')),
    event_time     timestamp  NOT NULL,             -- simulated business clock
    amount_inr     numeric(12, 2),
    policy_version text       NOT NULL,
    trace_id       text       NOT NULL
);

-- One row per logical live send. Retries do not create new rows.
CREATE TABLE delivery.sends (
    send_id         text PRIMARY KEY,
    idempotency_key text        NOT NULL UNIQUE,
    campaign_id     text        NOT NULL,
    recipient_id    text        NOT NULL,           -- registered LIVE_TEST person, not a source customer
    snapshot_id     text        NOT NULL REFERENCES campaign.message_snapshots,
    mode            audit.mode  NOT NULL DEFAULT 'LIVE_TEST' CHECK (mode = 'LIVE_TEST'),
    state           text        NOT NULL DEFAULT 'QUEUED' CHECK (state IN
        ('QUEUED', 'ATTEMPTED', 'ACCEPTED', 'DELIVERED', 'BOUNCED', 'FAILED', 'BLOCKED')),
    created_at      timestamptz NOT NULL DEFAULT now(),
    trace_id        text        NOT NULL
);

-- What the provider or the recipient reported. The provider's event id removes duplicates.
CREATE TABLE delivery.events (
    event_id    text PRIMARY KEY,
    send_id     text        NOT NULL REFERENCES delivery.sends,
    mode        audit.mode  NOT NULL DEFAULT 'LIVE_TEST' CHECK (mode = 'LIVE_TEST'),
    event_type  text        NOT NULL CHECK (event_type IN
        ('DELIVERED', 'BOUNCED', 'OPENED', 'CLICKED', 'REPLIED', 'OPTED_OUT', 'MOCK_CHECKOUT')),
    occurred_at timestamptz NOT NULL,               -- real provider/server time
    payload     jsonb       NOT NULL DEFAULT '{}'
);
