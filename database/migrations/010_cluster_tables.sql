-- Phase 2: saved customer groups. Rows are added, never edited: a new result is a new run.

-- One row per grouping run: what was used to produce it.
CREATE TABLE segments.cluster_runs (
    cluster_run_id        text PRIMARY KEY,               -- built from the inputs and settings
    cluster_model_version text        NOT NULL,           -- version of the grouping method
    feature_version       text        NOT NULL,           -- version of the feature table
    k                     integer     NOT NULL,           -- number of groups
    seed                  integer     NOT NULL,           -- random starting point
    parameters            jsonb       NOT NULL,           -- columns, filling and scaling rules
    customers             integer     NOT NULL,           -- how many were grouped
    created_at            timestamptz NOT NULL DEFAULT now()
);

-- One row per customer per run: which group they are in.
CREATE TABLE segments.assignments (
    cluster_run_id     text    NOT NULL REFERENCES segments.cluster_runs,  -- which run
    customer_id        text    NOT NULL REFERENCES source.customers,       -- which customer
    cluster_id         integer NOT NULL,                                   -- which group
    distance_to_centre numeric(10, 4) NOT NULL,           -- smaller = more typical of the group
    confidence         numeric(5, 4)  NOT NULL CHECK (confidence BETWEEN 0 AND 1),  -- 0 = on a border
    assigned_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (cluster_run_id, customer_id)             -- one group per customer per run
);

-- Refuse edits and deletes (public.reject_change was created in migration 008).
CREATE TRIGGER trg_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE ON segments.cluster_runs
FOR EACH STATEMENT EXECUTE FUNCTION public.reject_change();

CREATE TRIGGER trg_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE ON segments.assignments
FOR EACH STATEMENT EXECUTE FUNCTION public.reject_change();
