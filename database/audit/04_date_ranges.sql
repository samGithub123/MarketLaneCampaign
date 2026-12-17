-- Earliest and latest value of every date column.
-- Table and column being measured
SELECT table_name, column_name,
       -- The earliest value, taken out of the XML result
       (xpath('/row/earliest/text()', x))[1]::text AS earliest,
       -- The latest value
       (xpath('/row/latest/text()', x))[1]::text AS latest
-- Inner step: build and run one query per date column
FROM (
    -- Keep the names alongside the result
    SELECT table_name, column_name,
           -- Run a query that is built as text
           query_to_xml(format(
               -- Find smallest and largest, treating empty text as no value
               'SELECT min(NULLIF(%1$I, '''')) AS earliest, max(NULLIF(%1$I, '''')) AS latest FROM source.%2$I',
               -- Fill in the column and table names
               column_name, table_name), false, true, '') AS x
    -- Look through the column catalogue
    FROM information_schema.columns
    -- Text columns of the source schema
    WHERE table_schema = 'source' AND data_type = 'text'
      -- Whose names look like dates or times
      AND column_name ~ '(_at|_from|_until|_time|_end)$|^as_of$'
) q
-- Sort the output
ORDER BY table_name, column_name;