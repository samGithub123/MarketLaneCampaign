-- Columns that have empty values, and how many.
-- Show table, column and number of empty values
SELECT table_name, column_name, missing
-- Inner step: count the empty values of every column
FROM (
    -- The column being checked
    SELECT c.table_name, c.column_name,
           -- Run a counting query built as text
           (xpath('/row/n/text()', query_to_xml(format(
               -- Count rows that are NULL or empty text
               'SELECT count(*) AS n FROM source.%I WHERE %I IS NULL OR %I::text = ''''',
               -- Fill in the table and column names
               c.table_name, c.column_name, c.column_name), false, true, '')))[1]::text::int AS missing
    -- From the column catalogue
    FROM information_schema.columns c
    -- Joined to the table catalogue
    JOIN information_schema.tables t USING (table_schema, table_name)
    -- Only real tables in the source schema
    WHERE c.table_schema = 'source' AND t.table_type = 'BASE TABLE'
) q
-- Keep only columns that have something missing
WHERE missing > 0
-- Biggest gaps first
ORDER BY missing DESC, table_name, column_name;