-- Earliest and latest value of every date column.
SELECT table_name, column_name,
       (xpath('/row/earliest/text()', x))[1]::text AS earliest,
       (xpath('/row/latest/text()', x))[1]::text AS latest
FROM (
    SELECT table_name, column_name,
           query_to_xml(format(
               'SELECT min(NULLIF(%1$I, '''')) AS earliest, max(NULLIF(%1$I, '''')) AS latest FROM source.%2$I',
               column_name, table_name), false, true, '') AS x
    FROM information_schema.columns
    WHERE table_schema = 'source' AND data_type = 'text'
      AND column_name ~ '(_at|_from|_until|_time|_end)$|^as_of$'
) q
ORDER BY table_name, column_name;