-- Every column of every table in schema `source`.
SELECT c.table_name, c.ordinal_position AS position, c.column_name,
       c.data_type, c.is_nullable
FROM information_schema.columns c
JOIN information_schema.tables t USING (table_schema, table_name)
WHERE c.table_schema = 'source' AND t.table_type = 'BASE TABLE'
ORDER BY c.table_name, c.ordinal_position;