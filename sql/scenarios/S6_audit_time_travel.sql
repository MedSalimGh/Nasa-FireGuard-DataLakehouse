-- S6 - Audit: what did we publish BEFORE the correction batch, and what do we publish AFTER it?
-- Reads: gold/type_monthly at TWO versions. The runner finds the two versions in the lineage log.
-- LAKEHOUSE FEATURE: time travel. type_monthly_before = the version just before the correction batch,
--                                 type_monthly_after  = the version just after it.
SELECT
    month,
    type_code,
    any_value(type_label)                                     AS type_label,
    sum(detections) FILTER (WHERE moment = 'before')          AS detections_before,
    sum(detections) FILTER (WHERE moment = 'after')           AS detections_after,
    coalesce(sum(detections) FILTER (WHERE moment = 'after'), 0)
      - coalesce(sum(detections) FILTER (WHERE moment = 'before'), 0) AS change
FROM (
    SELECT 'before' AS moment, month, type_code, type_label, detections FROM type_monthly_before WHERE acq_year = 2025
    UNION ALL
    SELECT 'after'  AS moment, month, type_code, type_label, detections FROM type_monthly_after  WHERE acq_year = 2025
)
GROUP BY month, type_code
ORDER BY month, type_code
