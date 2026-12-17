-- Exact row count of every table in schema `source`.
-- Show each table's name
SELECT table_name,
       -- and its exact number of rows:
       (xpath('/row/c/text()',
              -- build a "count all rows" query for this table,
              query_to_xml(format('SELECT count(*) AS c FROM source.%I', table_name),
                           -- run it, and take the number out of the XML result
                           false, true, '')))[1]::text::int AS row_count
-- The list of tables comes from the database catalogue
FROM information_schema.tables
-- Only real tables in the source schema
WHERE table_schema = 'source' AND table_type = 'BASE TABLE'
-- Sort by table name
ORDER BY table_name;