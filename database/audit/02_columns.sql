-- Every column of every table in schema `source`.
-- Table, position and name of each column
SELECT c.table_name, c.ordinal_position AS position, c.column_name,
       -- Its data type and whether it may be empty
       c.data_type, c.is_nullable
-- From the catalogue of columns
FROM information_schema.columns c
-- Joined to the catalogue of tables, matched on schema and table name
JOIN information_schema.tables t USING (table_schema, table_name)
-- Only real tables in the source schema
WHERE c.table_schema = 'source' AND t.table_type = 'BASE TABLE'
-- Keep the columns in their table order
ORDER BY c.table_name, c.ordinal_position;