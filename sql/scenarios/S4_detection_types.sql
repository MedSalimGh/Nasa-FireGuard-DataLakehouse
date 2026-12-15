-- S4 - Which detections are vegetation fires, and which are other heat sources?
-- Business question Q4. Reads: gold/type_monthly.
-- LAKEHOUSE FEATURE: schema evolution. The column 'type' arrived with the checked files.
-- The live rows have no type: they are counted as 'not classified yet', never as type 0.
SELECT
    CASE WHEN data_quality = 'standard' THEN CAST(acq_year AS VARCHAR) || ' checked'
         ELSE CAST(acq_year AS VARCHAR) || ' live' END                                      AS period,
    type_code,
    type_label,
    sum(detections)                                                                         AS detections,
    round(100.0 * sum(detections) / sum(sum(detections)) OVER (PARTITION BY acq_year, data_quality), 2) AS share_pct
FROM type_monthly
GROUP BY acq_year, data_quality, type_code, type_label
ORDER BY period, type_code
