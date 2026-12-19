-- Phase 6: saved verdicts and the numbers behind them. A verdict is a record: it is never edited, only replaced by a newer one.

-- One row per experiment per evaluation.
CREATE TABLE experiment.decisions (
    decision_id        text PRIMARY KEY,                       -- built from the evaluation and the experiment
    evaluation_id      text        NOT NULL,                   -- all decisions made together share the multiple-testing correction
    experiment_id      text        NOT NULL,
    experiment_version integer     NOT NULL,
    cluster_id         integer     NOT NULL,                   -- which customer group
    status             text        NOT NULL CHECK (status IN ('SCALE', 'CONTINUE TESTING', 'INCONCLUSIVE', 'PAUSE/HARM', 'BLOCKED')),
    rationale          text        NOT NULL,                   -- why, in words
    numerical_leader   text        NOT NULL,                   -- the arm ahead on the numbers (not the same as a winner)
    supported_winner   text,                                   -- only filled for SCALE
    mature             boolean     NOT NULL,                   -- false = an interim look
    mode               audit.mode  NOT NULL,                   -- simulated results are never mixed with live ones
    as_of              timestamp   NOT NULL,                   -- business time of the look
    run_id             text        NOT NULL REFERENCES sim.runs,   -- which simulated outcomes were used
    family_size        integer     NOT NULL,                   -- how many comparisons were corrected together
    blockers           text[]      NOT NULL DEFAULT '{}',      -- reasons no winner could be called
    arms               jsonb       NOT NULL,                   -- totals and economics per arm
    decided_by         text        NOT NULL,
    created_at         timestamptz NOT NULL DEFAULT now(),
    trace_id           text        NOT NULL,
    FOREIGN KEY (experiment_id, experiment_version) REFERENCES experiment.plans (experiment_id, version),
    CHECK ((status = 'SCALE') = (supported_winner IS NOT NULL)),   -- a winner exists exactly when the verdict is SCALE
    CHECK (status <> 'SCALE' OR mature)                            -- an interim look can never scale
);
CREATE INDEX ix_decisions_experiment ON experiment.decisions (experiment_id, created_at);

-- One row per variant compared with control inside a decision.
CREATE TABLE experiment.results (
    decision_id text    NOT NULL REFERENCES experiment.decisions,
    arm         text    NOT NULL CHECK (arm IN ('A', 'B')),
    verdict     text    NOT NULL CHECK (verdict IN ('SCALE', 'INCONCLUSIVE', 'PAUSE/HARM')),
    comparison  jsonb   NOT NULL,                              -- sizes, difference, interval, p-values, engagement, rationale
    PRIMARY KEY (decision_id, arm)
);

-- Records: no edits, no deletes (public.reject_change is from migration 008).
CREATE TRIGGER trg_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON experiment.decisions
FOR EACH STATEMENT EXECUTE FUNCTION public.reject_change();
CREATE TRIGGER trg_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON experiment.results
FOR EACH STATEMENT EXECUTE FUNCTION public.reject_change();
