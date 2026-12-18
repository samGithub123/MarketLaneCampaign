-- Phase 3 step 1: two small tables the eligibility rules need.
-- The source data is read-only, so later changes are stored here instead.

-- A consent change made after the data was loaded (for example an opt-out).
-- The newest change that is already in effect wins over the loaded consent.
CREATE TABLE campaign.consent_updates (
    update_id   bigserial PRIMARY KEY,
    customer_id text        NOT NULL REFERENCES source.customers,
    channel     text        NOT NULL CHECK (channel IN ('EMAIL', 'PUSH')),
    status      text        NOT NULL CHECK (status IN ('OPTED_IN', 'OPTED_OUT', 'UNKNOWN')),
    effective_at timestamp  NOT NULL,                  -- business clock (Asia/Kolkata)
    recorded_at timestamptz NOT NULL DEFAULT now(),    -- when we stored it
    trace_id    text        NOT NULL
);
CREATE INDEX ix_consent_updates_customer ON campaign.consent_updates (customer_id, channel);

-- A promised contact. The frequency cap counts these, so two campaigns planning the same
-- customer at the same time cannot both get the last allowance.
CREATE TABLE campaign.contact_reservations (
    reservation_id text PRIMARY KEY,
    customer_id    text        NOT NULL REFERENCES source.customers,
    channel        text        NOT NULL CHECK (channel IN ('EMAIL', 'PUSH')),
    campaign_id    text        NOT NULL,               -- the campaign table comes in a later step
    mode           audit.mode  NOT NULL,               -- simulated and live reservations never mix
    scheduled_for  timestamp   NOT NULL,               -- when the message is due (business clock)
    status         text        NOT NULL DEFAULT 'RESERVED' CHECK (status IN ('RESERVED', 'SENT', 'RELEASED')),
    created_at     timestamptz NOT NULL DEFAULT now(),
    trace_id       text        NOT NULL
);
CREATE INDEX ix_reservations_customer ON campaign.contact_reservations (customer_id, channel, scheduled_for);
