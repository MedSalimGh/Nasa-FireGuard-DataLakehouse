-- gold/cell_monthly : one row per month and per map square of 1 degree
-- Business question: where are the most active places?
-- A square is named by its south-west corner: cell_lat = floor(latitude), cell_lon = floor(longitude)
SELECT
    s.month,
    s.acq_year,
    s.cell_lat,
    s.cell_lon,
    s.data_quality,
    count(*)                               AS detections,
    count(*) FILTER (WHERE s.is_reliable)  AS reliable_detections,
    count(DISTINCT s.acq_date)             AS active_days,
    round(sum(s.frp_mw), 2)                AS frp_total_mw,
    max(s.frp_mw)                          AS frp_max_mw
FROM silver AS s
WHERE s.month IN (SELECT month FROM touched_months)
GROUP BY s.month, s.acq_year, s.cell_lat, s.cell_lon, s.data_quality
ORDER BY s.month, s.cell_lat, s.cell_lon, s.data_quality
