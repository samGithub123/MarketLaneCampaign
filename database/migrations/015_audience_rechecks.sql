-- Phase 3 step 6: customers who dropped out of the frozen audience when it was checked again before sending.
-- The frozen audience itself never changes; this table records who must be skipped, and why.
CREATE TABLE campaign.audience_rechecks (
    recheck_id  bigserial PRIMARY KEY,
    campaign_id text        NOT NULL REFERENCES campaign.campaigns,
    customer_id text        NOT NULL REFERENCES source.customers,
    reasons     text[]      NOT NULL,                  -- why the customer can no longer be contacted
    checked_for timestamp   NOT NULL,                  -- the business-clock time the check was made for
    created_at  timestamptz NOT NULL DEFAULT now(),
    trace_id    text        NOT NULL
);
CREATE INDEX ix_audience_rechecks_campaign ON campaign.audience_rechecks (campaign_id, customer_id);

-- A record of what was found, so it is not edited.
CREATE TRIGGER trg_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON campaign.audience_rechecks
FOR EACH STATEMENT EXECUTE FUNCTION public.reject_change();
