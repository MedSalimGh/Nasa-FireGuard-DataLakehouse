-- S5 - How does the current week compare with the same days of past years?
-- Business question Q5. Reads: gold/daily_activity.
-- The live days are found in the data (data_quality = 'NRT'), then the same days of each checked year.
-- The live file is cut at the hour of the download: its most recent day can be incomplete.
-- So the comparison stops one day before the most recent live day (complete days only).
WITH live_days AS (
    SELECT DISTINCT acq_date, strftime(acq_date, '%m-%d') AS month_day
    FROM daily_activity
    WHERE data_quality = 'NRT'
),
complete_days AS (
    SELECT month_day FROM live_days WHERE acq_date < (SELECT max(acq_date) FROM live_days)
)
SELECT
    strftime(d.acq_date, '%m-%d')        AS month_day,
    d.acq_year                           AS year,
    d.data_quality,
    sum(d.detections)                    AS detections,
    sum(d.reliable_detections)           AS reliable_detections,
    round(sum(d.frp_total_mw), 0)        AS fire_power_mw
FROM daily_activity AS d
WHERE strftime(d.acq_date, '%m-%d') IN (SELECT month_day FROM complete_days)
GROUP BY ALL
ORDER BY month_day, year
