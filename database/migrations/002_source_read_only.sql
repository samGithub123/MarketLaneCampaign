-- Block every write to the original data in schema `source`.
CREATE OR REPLACE FUNCTION public.reject_source_write() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'source.% is read-only: % is not allowed', TG_TABLE_NAME, TG_OP;
END $$;

-- Attach the trigger to every table in `source`.
DO $$
DECLARE
    t record;
BEGIN
    FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'source' LOOP
        EXECUTE format(
            'CREATE TRIGGER trg_read_only
             BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON source.%I
             FOR EACH STATEMENT EXECUTE FUNCTION public.reject_source_write()',
            t.tablename);
    END LOOP;
END $$;