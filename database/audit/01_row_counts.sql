-- Exact row count of every table in schema `source`.
SELECT table_name,
       (xpath('/row/c/text()',
              query_to_xml(format('SELECT count(*) AS c FROM source.%I', table_name),
                           false, true, '')))[1]::text::int AS row_count
FROM information_schema.tables
WHERE table_schema = 'source' AND table_type = 'BASE TABLE'
ORDER BY table_name;