-- The only three labels an event may carry.
CREATE TYPE audit.mode AS ENUM ('SIMULATED', 'LIVE_TEST', 'OFFLINE_SYNTHETIC');

-- Start of the simulated business clock. LIVE_TEST uses the real time, now().
CREATE FUNCTION audit.experiment_start() RETURNS timestamp
LANGUAGE sql STABLE AS
$$ SELECT value::timestamp FROM source.metadata WHERE key = 'experiment_start' $$;