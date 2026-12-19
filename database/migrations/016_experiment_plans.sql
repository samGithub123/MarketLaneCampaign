-- Phase 4 step 1: the pre-registered experiment plan, and rules that stop assignment before the plan is frozen.
-- A plan is written down and frozen BEFORE anyone is assigned or any outcome exists. A change means a new version.

-- One row per version of an experiment's plan.
CREATE TABLE experiment.plans (
    experiment_id        text        NOT NULL,                       -- one experiment per campaign, e.g. EXP-CMP-1234
    version              integer     NOT NULL CHECK (version >= 1),  -- 1, 2, 3 ... a change makes a new version
    campaign_id          text        NOT NULL REFERENCES campaign.campaigns,   -- the approved campaign being tested
    status               text        NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT', 'FROZEN')),
    cluster_run_id       text        NOT NULL REFERENCES segments.cluster_runs, -- which grouping run the customers come from
    cluster_id           integer     NOT NULL,                       -- which group inside that run
    cluster_model_version text       NOT NULL,                       -- version of the grouping method (from the run)
    seed                 integer     NOT NULL,                       -- makes the random split repeatable
    split                jsonb       NOT NULL,                       -- share per arm, e.g. {"A":0.2,"B":0.2,"CONTROL":0.2,"POOL":0.4}
    primary_metric       text        NOT NULL REFERENCES experiment.metric_registry (metric_id),  -- judged on this
    companion_metric     text        NOT NULL REFERENCES experiment.metric_registry (metric_id),  -- read alongside it
    practical_effect_inr numeric(10, 2) NOT NULL CHECK (practical_effect_inr > 0),   -- smallest gain worth acting on, per customer
    guardrail_inr        numeric(10, 2) NOT NULL,                    -- a variant must not lose more than this per customer
    confidence_level     numeric(4, 3)  NOT NULL CHECK (confidence_level BETWEEN 0.5 AND 0.999),
    min_n_per_arm        integer     NOT NULL CHECK (min_n_per_arm >= 1),  -- fewer customers per arm than this = not testable
    srm_p_cutoff         numeric(6, 5)  NOT NULL CHECK (srm_p_cutoff BETWEEN 0 AND 1),  -- below this p-value the split is suspect
    purchase_window_days integer     NOT NULL CHECK (purchase_window_days >= 1),
    maturity_days        integer     NOT NULL CHECK (maturity_days >= purchase_window_days),  -- refunds and returns settle by then
    starts_at            timestamp   NOT NULL,                       -- business clock: first message time
    analysis_at          timestamp   NOT NULL CHECK (analysis_at > starts_at),  -- the one fixed look at the results
    analysis_method      text        NOT NULL,                       -- how the metric is analysed, written before outcomes
    multiple_testing     text        NOT NULL CHECK (multiple_testing IN ('HOLM', 'BH')),
    interim_looks        text        NOT NULL DEFAULT 'LABELLED_NO_WINNER',   -- early looks may not call a winner
    population           jsonb       NOT NULL,                       -- eligible-customer snapshot: counts and a fingerprint
    bundle               jsonb       NOT NULL,                       -- the approved messages, offers, channel and language
    plan_hash            text,                                       -- SHA-256 of the plan, set at the freeze
    created_by           text        NOT NULL,
    created_at           timestamptz NOT NULL DEFAULT now(),
    frozen_by            text,
    frozen_at            timestamptz,
    trace_id             text        NOT NULL,
    PRIMARY KEY (experiment_id, version),
    CHECK ((status = 'FROZEN') = (frozen_at IS NOT NULL AND frozen_by IS NOT NULL AND plan_hash IS NOT NULL))  -- frozen means who, when, hash
);
-- One live plan version per campaign at a time is not forced; the versions are listed in order instead.
CREATE INDEX ix_plans_campaign ON experiment.plans (campaign_id);

-- Rules for plan changes: a draft may be edited and then frozen; a frozen plan never changes.
CREATE FUNCTION experiment.guard_plan() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    -- A plan is always written as a draft first
    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'DRAFT' THEN
            RAISE EXCEPTION 'plan %/% must start as DRAFT', NEW.experiment_id, NEW.version;
        END IF;
        RETURN NEW;
    END IF;
    -- Frozen plans cannot be edited or removed
    IF OLD.status = 'FROZEN' THEN
        RAISE EXCEPTION 'plan %/% is frozen: write a new version instead', OLD.experiment_id, OLD.version;
    END IF;
    -- A draft may be deleted
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    -- The plan's identity never changes
    IF NEW.experiment_id <> OLD.experiment_id OR NEW.version <> OLD.version OR NEW.campaign_id <> OLD.campaign_id THEN
        RAISE EXCEPTION 'plan identity cannot change';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER trg_guard_plan BEFORE INSERT OR UPDATE OR DELETE ON experiment.plans
FOR EACH ROW EXECUTE FUNCTION experiment.guard_plan();

-- Nobody can be assigned to an arm unless the plan for that version is frozen.
CREATE FUNCTION experiment.require_frozen_plan() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM experiment.plans
                   WHERE experiment_id = NEW.experiment_id AND version = NEW.experiment_version AND status = 'FROZEN') THEN
        RAISE EXCEPTION 'experiment %/% has no frozen plan: freeze it before assigning customers',
                        NEW.experiment_id, NEW.experiment_version;
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER trg_require_frozen_plan BEFORE INSERT ON experiment.assignments
FOR EACH ROW EXECUTE FUNCTION experiment.require_frozen_plan();

-- An assignment is never edited or removed (public.reject_change was created in migration 008).
CREATE TRIGGER trg_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON experiment.assignments
FOR EACH STATEMENT EXECUTE FUNCTION public.reject_change();
