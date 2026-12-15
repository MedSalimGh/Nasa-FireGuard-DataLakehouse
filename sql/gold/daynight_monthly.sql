-- gold/daynight_monthly : one row per month, day or night, and confidence level
-- Business question: how strong are the fires, by day and by night?
-- frp_mw is NULL when NASA could not compute the power, so avg() and median() skip these rows.
SELECT
    s.month,
    s.acq_year,
    s.daynight,                                               -- 'D' day, 'N' night
    s.confidence_level,                                       -- low, nominal, high
    s.data_quality,
    count(*)                                   AS detections,
    count(s.frp_mw)                            AS detections_with_power,
    round(sum(s.frp_mw), 2)                    AS frp_total_mw,
    round(avg(s.frp_mw), 3)                    AS frp_mean_mw,
    round(median(s.frp_mw), 3)                 AS frp_median_mw,
    round(quantile_cont(s.frp_mw, 0.9), 3)     AS frp_p90_mw,
    count(*) FILTER (WHERE s.is_saturated)     AS saturated_detections
FROM silver AS s
WHERE s.month IN (SELECT month FROM touched_months)
GROUP BY s.month, s.acq_year, s.daynight, s.confidence_level, s.data_quality
ORDER BY s.month, s.daynight, s.confidence_level, s.data_quality
