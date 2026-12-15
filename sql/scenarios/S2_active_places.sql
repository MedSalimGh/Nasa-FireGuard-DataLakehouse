-- S2 - Where are the most active places?
-- Business question Q2. Reads: gold/cell_monthly (checked years). One row per map square of 1 degree.
-- A square is named by its south-west corner: cell_lat = floor(latitude), cell_lon = floor(longitude).
SELECT
    rank() OVER (ORDER BY sum(detections) DESC)                        AS rank,
    cell_lat,
    cell_lon,
    sum(detections)                                                    AS detections,
    sum(reliable_detections)                                           AS reliable_detections,
    count(DISTINCT month)                                              AS active_months,
    round(sum(frp_total_mw) / 1000, 1)                                 AS fire_power_gw,
    round(100.0 * sum(detections) / sum(sum(detections)) OVER (), 2)   AS share_pct,
    round(100.0 * sum(sum(detections)) OVER (ORDER BY sum(detections) DESC, cell_lat, cell_lon)
          / sum(sum(detections)) OVER (), 1)                           AS cumulated_share_pct
FROM cell_monthly
WHERE data_quality = 'standard'
GROUP BY cell_lat, cell_lon
ORDER BY detections DESC, cell_lat, cell_lon
