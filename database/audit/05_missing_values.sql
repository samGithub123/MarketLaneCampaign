-- Columns that have empty values, and how many.
SELECT table_name, column_name, missing
FROM (
    SELECT c.table_name, c.column_name,
           (xpath('/row/n/text()', query_to_xml(format(
               'SELECT count(*) AS n FROM source.%I WHERE %I IS NULL OR %I::text = ''''',
               c.table_name, c.column_name, c.column_name), false, true, '')))[1]::text::int AS missing
    FROM information_schema.columns c
    JOIN information_schema.tables t USING (table_schema, table_name)
    WHERE c.table_schema = 'source' AND t.table_type = 'BASE TABLE'
) q
WHERE missing > 0
ORDER BY missing DESC, table_name, column_name;