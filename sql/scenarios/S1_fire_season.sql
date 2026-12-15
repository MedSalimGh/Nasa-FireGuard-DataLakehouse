-- S1 - When is the fire season, and how does the activity change from year to year?
-- Business question Q1. Reads: gold/daily_activity (checked years only, so the years are comparable).
SELECT
    acq_year                                                                              AS year,
    CAST(substr(month, 6, 2) AS INTEGER)                                                  AS month_number,
    month,
    sum(detections)                                                                       AS detections,
    sum(reliable_detections)                                                              AS reliable_detections,
    sum(tropics_detections)                                                               AS tropics_detections,
    round(sum(frp_total_mw) / 1000, 1)                                                    AS fire_power_gw,
    round(100.0 * sum(detections) / sum(sum(detections)) OVER (PARTITION BY acq_year), 1) AS share_of_year_pct
FROM daily_activity
WHERE data_quality = 'standard'
GROUP BY acq_year, month
ORDER BY acq_year, month
