-- Primary keys and foreign keys in schema `source`.
-- Which table the rule belongs to
SELECT conrelid::regclass::text AS table_name,
       -- Turn the code letter into a readable key type
       CASE contype WHEN 'p' THEN 'PRIMARY KEY' ELSE 'FOREIGN KEY' END AS key_type,
       -- The rule written out as SQL
       pg_get_constraintdef(oid) AS definition
-- PostgreSQL's catalogue of rules
FROM pg_constraint
-- Only the source schema
WHERE connamespace = 'source'::regnamespace
  -- Only primary keys (p) and foreign keys (f)
  AND contype IN ('p', 'f')
-- Primary keys first within each table
ORDER BY table_name, key_type DESC;