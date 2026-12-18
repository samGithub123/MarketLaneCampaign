-- Phase 3 step 3: campaigns, their message variants, approvals and the frozen audience.
-- The database itself refuses illegal status changes and edits to approved work.

-- One row per campaign.
CREATE TABLE campaign.campaigns (
    campaign_id    text PRIMARY KEY,
    name           text        NOT NULL,
    cluster_run_id text        NOT NULL REFERENCES segments.cluster_runs,   -- which grouping run
    cluster_id     integer     NOT NULL,                                    -- which group in that run
    hypothesis     text        NOT NULL,                                    -- the idea being tested
    channel        text        NOT NULL CHECK (channel IN ('EMAIL', 'PUSH')),
    mode           audit.mode  NOT NULL DEFAULT 'SIMULATED',                -- simulated or live, never both
    control_share  numeric(3, 2) NOT NULL DEFAULT 0.20 CHECK (control_share BETWEEN 0 AND 0.5),  -- no-message group
    status         text        NOT NULL DEFAULT 'DRAFT' CHECK (status IN (
        'DRAFT', 'PENDING_APPROVAL', 'APPROVED', 'REJECTED', 'SCHEDULED',
        'RUNNING', 'PAUSED', 'COMPLETED', 'BLOCKED')),
    created_by     text        NOT NULL,
    created_at     timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now(),
    trace_id       text        NOT NULL
);

-- The message versions being compared (A, B, ...). Each uses one approved offer.
CREATE TABLE campaign.variants (
    variant_id  text PRIMARY KEY,
    campaign_id text NOT NULL REFERENCES campaign.campaigns,
    label       text NOT NULL CHECK (label IN ('A', 'B', 'C')),
    offer_id    text NOT NULL REFERENCES source.offer_catalog,
    language    text NOT NULL CHECK (language IN ('English', 'Hindi')),
    subject     text,                                   -- emails only
    body        text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (campaign_id, label)                         -- one variant per label
);

-- A request to approve a campaign, and the decision. The decision is final.
CREATE TABLE campaign.approvals (
    approval_id  text PRIMARY KEY,
    campaign_id  text        NOT NULL REFERENCES campaign.campaigns,
    requested_by text        NOT NULL,
    requested_at timestamptz NOT NULL DEFAULT now(),
    status       text        NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED')),
    decided_by   text,
    decided_at   timestamptz,
    decision_note text,
    frozen       jsonb,                                 -- the approved copy, offers, channel and audience rules
    trace_id     text        NOT NULL,
    CHECK ((status = 'PENDING') = (decided_by IS NULL AND decided_at IS NULL)),   -- decided means who and when
    CHECK (status <> 'APPROVED' OR frozen IS NOT NULL)                           -- approved means frozen
);
-- A campaign can have only one open request at a time.
CREATE UNIQUE INDEX ux_one_pending_approval ON campaign.approvals (campaign_id) WHERE status = 'PENDING';

-- Who was in the audience when it was frozen, and why anyone was left out.
CREATE TABLE campaign.audience (
    campaign_id text        NOT NULL REFERENCES campaign.campaigns,
    customer_id text        NOT NULL REFERENCES source.customers,
    eligible    boolean     NOT NULL,
    reasons     text[]      NOT NULL DEFAULT '{}',      -- exclusion reason codes, empty when eligible
    frozen_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (campaign_id, customer_id)
);

-- Rules for campaign changes: where a status may go, and what is locked once it leaves DRAFT.
CREATE FUNCTION campaign.guard_campaign() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    allowed text[];
BEGIN
    -- A new campaign always starts as a draft.
    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'DRAFT' THEN
            RAISE EXCEPTION 'campaign % must start as DRAFT', NEW.campaign_id;
        END IF;
        RETURN NEW;
    END IF;

    -- Where each status may go next.
    IF NEW.status <> OLD.status THEN
        allowed := CASE OLD.status
            WHEN 'DRAFT'            THEN ARRAY['PENDING_APPROVAL']
            WHEN 'PENDING_APPROVAL' THEN ARRAY['APPROVED', 'REJECTED', 'DRAFT']
            WHEN 'REJECTED'         THEN ARRAY['DRAFT']
            WHEN 'APPROVED'         THEN ARRAY['SCHEDULED', 'BLOCKED']
            WHEN 'SCHEDULED'        THEN ARRAY['RUNNING', 'PAUSED', 'BLOCKED']
            WHEN 'RUNNING'          THEN ARRAY['PAUSED', 'COMPLETED', 'BLOCKED']
            WHEN 'PAUSED'           THEN ARRAY['RUNNING', 'COMPLETED', 'BLOCKED']
            WHEN 'BLOCKED'          THEN ARRAY['PAUSED']
            ELSE ARRAY[]::text[]                       -- COMPLETED is final
        END;
        IF NOT NEW.status = ANY (allowed) THEN
            RAISE EXCEPTION 'campaign % cannot go from % to %', OLD.campaign_id, OLD.status, NEW.status;
        END IF;
    END IF;

    -- Outside DRAFT only the status may change.
    IF OLD.status <> 'DRAFT' AND (NEW.name, NEW.cluster_run_id, NEW.cluster_id, NEW.hypothesis, NEW.channel,
                                  NEW.mode, NEW.control_share, NEW.created_by)
       IS DISTINCT FROM (OLD.name, OLD.cluster_run_id, OLD.cluster_id, OLD.hypothesis, OLD.channel,
                         OLD.mode, OLD.control_share, OLD.created_by) THEN
        RAISE EXCEPTION 'campaign % is frozen: only its status can change', OLD.campaign_id;
    END IF;

    NEW.updated_at := now();
    RETURN NEW;
END $$;

CREATE TRIGGER trg_guard_campaign
BEFORE INSERT OR UPDATE ON campaign.campaigns
FOR EACH ROW EXECUTE FUNCTION campaign.guard_campaign();

-- Variants can only be added, changed or removed while the campaign is a draft.
CREATE FUNCTION campaign.guard_variant() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    current_status text;
BEGIN
    SELECT status INTO current_status FROM campaign.campaigns
    WHERE campaign_id = COALESCE(NEW.campaign_id, OLD.campaign_id);
    IF current_status IS DISTINCT FROM 'DRAFT' THEN
        RAISE EXCEPTION 'variants are frozen: campaign % is %', COALESCE(NEW.campaign_id, OLD.campaign_id), current_status;
    END IF;
    RETURN COALESCE(NEW, OLD);
END $$;

CREATE TRIGGER trg_guard_variant
BEFORE INSERT OR UPDATE OR DELETE ON campaign.variants
FOR EACH ROW EXECUTE FUNCTION campaign.guard_variant();

-- A decided approval cannot change.
CREATE FUNCTION campaign.guard_approval() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status <> 'PENDING' THEN
        RAISE EXCEPTION 'approval % is final: it was %', OLD.approval_id, OLD.status;
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER trg_guard_approval
BEFORE UPDATE ON campaign.approvals
FOR EACH ROW EXECUTE FUNCTION campaign.guard_approval();

-- Campaigns, approvals and the audience are never deleted (public.reject_change comes from migration 008).
CREATE TRIGGER trg_no_delete BEFORE DELETE OR TRUNCATE ON campaign.campaigns
FOR EACH STATEMENT EXECUTE FUNCTION public.reject_change();
CREATE TRIGGER trg_no_delete BEFORE DELETE OR TRUNCATE ON campaign.approvals
FOR EACH STATEMENT EXECUTE FUNCTION public.reject_change();
-- The audience is a record of what was frozen, so it is not edited either.
CREATE TRIGGER trg_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON campaign.audience
FOR EACH STATEMENT EXECUTE FUNCTION public.reject_change();
