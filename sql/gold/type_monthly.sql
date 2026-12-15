-- gold/type_monthly : one row per month and per detection type
-- Business question: which detections are vegetation fires, and which are other heat sources?
-- Live rows have no type yet: they get the line 'not classified yet'. They are NOT counted as type 0.
SELECT
    s.month,
    s.acq_year,
    coalesce(s.detection_type, 'NA')                                AS type_code,
    coalesce(d.type_label, 'not classified yet (live data)')        AS type_label,
    s.data_quality,
    count(*)                                                        AS detections,
    count(*) FILTER (WHERE s.is_reliable)                           AS reliable_detections,
    round(sum(s.frp_mw), 2)                                         AS frp_total_mw
FROM silver AS s
LEFT JOIN dim_type AS d ON s.detection_type = d.type_code
WHERE s.month IN (SELECT month FROM touched_months)
GROUP BY s.month, s.acq_year, coalesce(s.detection_type, 'NA'), coalesce(d.type_label, 'not classified yet (live data)'), s.data_quality
ORDER BY s.month, type_code, s.data_quality
