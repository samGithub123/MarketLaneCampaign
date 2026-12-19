-- Phase 5: a record of each simulation run, and the extra detail each simulated event carries.

-- One row per run: which experiment, which seed and which rules produced the events.
CREATE TABLE sim.runs (
    run_id             text PRIMARY KEY,                       -- built from experiment, version, seed and policy hash
    experiment_id      text        NOT NULL,
    experiment_version integer     NOT NULL,
    seed               integer     NOT NULL,                   -- the simulator's random seed
    policy_version     text        NOT NULL,                   -- name of the rules used
    policy_hash        text        NOT NULL,                   -- SHA-256 of those rules
    policy             jsonb       NOT NULL,                   -- the rules themselves, so the run can be explained later
    send_at            timestamp   NOT NULL,                   -- business clock time of the send
    suppressed         integer     NOT NULL,                   -- A/B customers not messaged by the check at send time
    events             integer     NOT NULL,                   -- how many events the run produced
    events_fingerprint text        NOT NULL,                   -- SHA-256 over every event: proves a replay is identical
    created_at         timestamptz NOT NULL DEFAULT now(),
    trace_id           text        NOT NULL,
    FOREIGN KEY (experiment_id, experiment_version) REFERENCES experiment.plans (experiment_id, version)
);

-- Which run made an event, and its money breakdown. Older rows (from tests) have neither.
ALTER TABLE sim.events ADD COLUMN run_id  text REFERENCES sim.runs;
ALTER TABLE sim.events ADD COLUMN details jsonb NOT NULL DEFAULT '{}';
CREATE INDEX ix_sim_events_run ON sim.events (run_id, assignment_id);

-- Runs and events are records of what happened: no edits, no deletes (public.reject_change is from migration 008).
CREATE TRIGGER trg_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON sim.runs
FOR EACH STATEMENT EXECUTE FUNCTION public.reject_change();
CREATE TRIGGER trg_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON sim.events
FOR EACH STATEMENT EXECUTE FUNCTION public.reject_change();
