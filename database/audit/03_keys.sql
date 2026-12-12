-- Primary keys and foreign keys in schema `source`.
SELECT conrelid::regclass::text AS table_name,
       CASE contype WHEN 'p' THEN 'PRIMARY KEY' ELSE 'FOREIGN KEY' END AS key_type,
       pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE connamespace = 'source'::regnamespace
  AND contype IN ('p', 'f')
ORDER BY table_name, key_type DESC;