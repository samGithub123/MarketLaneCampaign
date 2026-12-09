-- Application schemas. Tables are added by later migrations, one numbered file per change.
CREATE SCHEMA IF NOT EXISTS features;    -- Phase 1: customer feature tables
CREATE SCHEMA IF NOT EXISTS segments;    -- Phase 2: clusters and profiles
CREATE SCHEMA IF NOT EXISTS campaign;    -- Phase 3: campaigns, offers, approvals, eligibility
CREATE SCHEMA IF NOT EXISTS experiment;  -- Phases 4 and 6: plans, assignments, results, decisions
CREATE SCHEMA IF NOT EXISTS sim;         -- Phase 5: simulated events
CREATE SCHEMA IF NOT EXISTS delivery;    -- Phase 7: sends, attempts, callbacks, recipients
CREATE SCHEMA IF NOT EXISTS audit;       -- Phases 1-9: trace, auth denials, cost and model ledgers
