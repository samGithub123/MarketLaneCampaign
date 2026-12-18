-- Phase 3 step 2: money promised to offers, so total spend cannot pass the limit (policy P05).

-- One row per amount set aside for a campaign. Released rows no longer count.
CREATE TABLE campaign.budget_commitments (
    commitment_id text PRIMARY KEY,
    campaign_id   text          NOT NULL,                    -- the campaign table comes in a later step
    offer_id      text          NOT NULL REFERENCES source.offer_catalog,
    amount_inr    numeric(12, 2) NOT NULL CHECK (amount_inr > 0),   -- discount plus shipping subsidy
    mode          audit.mode    NOT NULL,                    -- simulated and live budgets never mix
    status        text          NOT NULL DEFAULT 'RESERVED' CHECK (status IN ('RESERVED', 'SPENT', 'RELEASED')),
    created_at    timestamptz   NOT NULL DEFAULT now(),
    trace_id      text          NOT NULL
);
CREATE INDEX ix_budget_commitments_offer ON campaign.budget_commitments (offer_id, mode);
