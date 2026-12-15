-- gold/daily_activity : one row per day (UTC) and per data quality
-- Business questions: when is the fire season? how does this week compare with past years?
-- Inputs: silver (detections), touched_months (the months to recompute)
SELECT
    s.month,
    s.acq_date,
    s.acq_year,
    s.data_quality,                                                    -- 'NRT' (live) or 'standard' (checked)
    count(*)                                                     AS detections,
    count(*) FILTER (WHERE s.is_reliable)                        AS reliable_detections,
    count(*) FILTER (WHERE s.detection_type = '0')               AS vegetation_fire_detections,
    count(*) FILTER (WHERE s.detection_type IN ('1', '2', '3'))  AS other_source_detections,
    count(*) FILTER (WHERE s.detection_type IS NULL)             AS not_classified_detections,
    count(*) FILTER (WHERE s.daynight = 'D')                     AS day_detections,
    count(*) FILTER (WHERE s.daynight = 'N')                     AS night_detections,
    count(*) FILTER (WHERE s.is_tropics)                         AS tropics_detections,
    count(*) FILTER (WHERE s.is_saturated)                       AS saturated_detections,
    count(s.frp_mw)                                              AS detections_with_power,
    round(sum(s.frp_mw), 2)                                      AS frp_total_mw,
    round(avg(s.frp_mw), 3)                                      AS frp_mean_mw
FROM silver AS s
WHERE s.month IN (SELECT month FROM touched_months)
GROUP BY s.month, s.acq_date, s.acq_year, s.data_quality
ORDER BY s.acq_date, s.data_quality
