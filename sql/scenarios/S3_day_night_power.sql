-- S3 - How strong are the fires, by day and by night?
-- Business question Q3. Reads: gold/daynight_monthly (checked years).
-- The mean is exact: total power / number of detections that have a power value.
SELECT
    month,
    acq_year                                                         AS year,
    daynight,                                                        -- D = day pass (early afternoon), N = night pass
    sum(detections)                                                  AS detections,
    sum(detections_with_power)                                       AS detections_with_power,
    round(sum(frp_total_mw) / sum(detections_with_power), 2)         AS frp_mean_mw,
    round(100.0 * sum(saturated_detections) / sum(detections), 2)    AS saturated_pct,
    round(100.0 * sum(detections) / sum(sum(detections)) OVER (PARTITION BY month), 1) AS share_of_month_pct
FROM daynight_monthly
WHERE data_quality = 'standard'
GROUP BY month, acq_year, daynight
ORDER BY month, daynight
