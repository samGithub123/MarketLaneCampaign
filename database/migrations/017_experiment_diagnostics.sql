-- Phase 4 step 3: a permanent log of the experiment's health checks.
-- Each row says what was checked, what was found, and when. Rows are added, never edited.
CREATE TABLE experiment.diagnostics (
    diagnostic_id      bigserial PRIMARY KEY,
    experiment_id      text        NOT NULL,
    experiment_version integer     NOT NULL,
    kind               text        NOT NULL CHECK (kind IN ('SRM', 'POWER', 'IDENTICAL_VARIANTS', 'PEEK')),
    -- OK = nothing wrong; FLAGGED = a warning that blocks calling a winner; INTERIM / FINAL = labels for a look at results
    status             text        NOT NULL CHECK (status IN ('OK', 'FLAGGED', 'INTERIM', 'FINAL')),
    details            jsonb       NOT NULL,                  -- the numbers behind the status
    checked_by         text,                                  -- who asked (null when the system did)
    created_at         timestamptz NOT NULL DEFAULT now(),
    trace_id           text        NOT NULL,
    FOREIGN KEY (experiment_id, experiment_version) REFERENCES experiment.plans (experiment_id, version)
);
CREATE INDEX ix_diagnostics_experiment ON experiment.diagnostics (experiment_id, experiment_version, kind);

-- A log: no edits, no deletes (public.reject_change was created in migration 008).
CREATE TRIGGER trg_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON experiment.diagnostics
FOR EACH STATEMENT EXECUTE FUNCTION public.reject_change();
