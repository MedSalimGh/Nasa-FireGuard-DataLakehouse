# Catalog of the lakehouse

Generated on 2026-12-14 06:34 UTC by `python scripts/07_build_catalog.py`. Do not edit by hand: run the script again.

Data: NASA FIRMS, VIIRS 375 m active fire detections, satellite NOAA-20, Australia. A detection is one hot pixel seen by the satellite. It is not one fire.

## All tables

| Layer | Table | Rows | Files | Size (MB) | Version | Partition | Last write (UTC) |
|---|---|---:|---:|---:|---:|---|---|
| bronze | `bronze/fire_detections` | 4,137,272 | 5 | 95.75 | 7 | _batch_id | 2026-12-14 06:33 |
| silver | `silver/detections` | 4,136,216 | 17 | 257.03 | 12 | acq_year | 2026-12-14 06:34 |
| silver | `silver/detections_quarantine` | 472 | 4 | 0.06 | 3 | _batch_id | 2026-12-14 06:31 |
| silver | `silver/dim_satellite` | 3 | 1 | 0.00 | 0 | - | 2026-12-14 06:29 |
| silver | `silver/dim_detection_type` | 4 | 1 | 0.00 | 0 | - | 2026-12-14 06:29 |
| gold | `gold/daily_activity` | 1,097 | 37 | 0.26 | 51 | month | 2026-12-14 06:33 |
| gold | `gold/cell_monthly` | 15,713 | 37 | 0.44 | 51 | month | 2026-12-14 06:33 |
| gold | `gold/type_monthly` | 109 | 37 | 0.09 | 51 | month | 2026-12-14 06:33 |
| gold | `gold/daynight_monthly` | 185 | 37 | 0.14 | 51 | month | 2026-12-14 06:33 |
| meta | `meta/batch_tracking` | 17 | 2 | 0.01 | 17 | - | 2026-12-14 06:33 |
| meta | `meta/quality_log` | 35 | 1 | 0.00 | 5 | - | 2026-12-14 06:33 |
| meta | `meta/lineage_log` | 226 | 2 | 0.01 | 7 | - | 2026-12-14 06:33 |
| meta | `meta/erasure_register` | 1 | 1 | 0.01 | 0 | - | 2026-12-14 06:34 |
| meta | `meta/catalog` | 184 | 1 | 0.01 | 0 | - | 2026-12-14 06:34 |

Total: 14 tables, 8,291,534 rows, 353.8 MB in 183 data files (current versions only).

## Layer bronze

### `bronze/fire_detections`

Fire detections as NASA wrote them, plus 3 technical columns.

| Fact | Value |
|---|---|
| Rows | 4,137,272 |
| Version | 7 (8 entries in the transaction log; last operation: VACUUM END) |
| Data files | 5 files, 95.75 MB |
| Partition columns | _batch_id |
| Created (UTC) | 2026-12-14 06:29 |
| Last write (UTC) | 2026-12-14 06:33 |
| Fed by | raw files in data/landing, erasure requests |
| Refresh | one append per new file |
| Owner (role) | data engineer (ingestion) |
| Sensitivity | public open data (NASA). Coordinates can point to private land |
| Retention | kept as long as the project lives; erased rows are removed for good by VACUUM |
| Delta protocol | reader 1, writer 2 |

| # | Column | Type | NULL allowed | Meaning |
|---:|---|---|---|---|
| 1 | `latitude` | double | yes | Latitude of the centre of the pixel, in degrees. Negative = south |
| 2 | `longitude` | double | yes | Longitude of the centre of the pixel, in degrees. Positive = east |
| 3 | `bright_ti4` | double | yes | Brightness temperature of channel I-4 (3.74 micrometres), in kelvin. The channel that sees fires |
| 4 | `scan` | double | yes | Real width of the pixel across the satellite track, in km. Pixels are larger at the edge of the image |
| 5 | `track` | double | yes | Real height of the pixel along the satellite track, in km |
| 6 | `acq_date` | date | yes | Date of the satellite pass, in UTC |
| 7 | `acq_time` | text | yes | Time of the satellite pass, in UTC, as text HHMM. Text keeps the zeros in front |
| 8 | `satellite` | text | yes | Satellite code of NASA. N20 = NOAA-20 (called JPSS-1 before launch) |
| 9 | `confidence` | text | yes | Confidence of the detection as NASA wrote it: low, nominal, high in the live file; l, n, h in yearly files |
| 10 | `version` | text | yes | Processing version of NASA. 2.0NRT = live (near real time). 2 = checked (standard) |
| 11 | `bright_ti5` | double | yes | Brightness temperature of channel I-5 (11.45 micrometres), in kelvin. The background temperature |
| 12 | `frp` | double | yes | Fire Radiative Power in megawatts (MW): the heat power that the pixel sends out |
| 13 | `daynight` | text | yes | D = day pass, N = night pass |
| 14 | `_source_file` | text | yes | TECHNICAL. Name of the raw file that brought the row |
| 15 | `_ingested_at` | timestamp (UTC) | yes | TECHNICAL. Moment when the row entered bronze, in UTC |
| 16 | `_batch_id` (partition) | text | yes | TECHNICAL. Name of the batch that brought the row. One batch = one raw file |
| 17 | `instrument` | text | yes | Name of the instrument: VIIRS. The live file has no such column |
| 18 | `type` | text | yes | Kind of heat source, by NASA: 0 vegetation fire, 1 volcano, 2 other static land source, 3 offshore. Only in checked files |

## Layer silver

### `silver/detections`

Valid, unique detections with derived columns.

| Fact | Value |
|---|---|
| Rows | 4,136,216 |
| Version | 12 (13 entries in the transaction log; last operation: VACUUM END) |
| Data files | 17 files, 257.03 MB |
| Partition columns | acq_year |
| Created (UTC) | 2026-12-14 06:29 |
| Last write (UTC) | 2026-12-14 06:34 |
| Fed by | `bronze/fire_detections`, erasure requests |
| Refresh | after each bronze batch: APPEND, or MERGE when rows overlap |
| Owner (role) | data engineer (quality) |
| Sensitivity | public open data (NASA). Coordinates can point to private land |
| Retention | old versions are removed by VACUUM after an erasure request |
| Delta protocol | reader 1, writer 3 |
| CHECK constraint `confidence_known` | `confidence_level = 'low' OR confidence_level = 'nominal' OR confidence_level = 'high'` |
| CHECK constraint `frp_not_negative` | `frp_mw IS NULL OR frp_mw >= 0` |

| # | Column | Type | NULL allowed | Meaning |
|---:|---|---|---|---|
| 1 | `detection_id` | text | yes | TECHNICAL KEY. md5 of satellite | date | time | latitude | longitude (5 decimals). One detection = one ID |
| 2 | `satellite` | text | yes | Satellite code of NASA. N20 = NOAA-20 (called JPSS-1 before launch) |
| 3 | `instrument` | text | yes | Name of the instrument: VIIRS. The live file has no such column |
| 4 | `acq_date` | date | yes | Date of the satellite pass, in UTC |
| 5 | `acq_time` | text | yes | Time of the satellite pass, in UTC, always 4 digits HHMM |
| 6 | `acq_ts_utc` | timestamp (UTC) | yes | DERIVED. Date and time of the pass as one timestamp, in UTC |
| 7 | `latitude` | double | yes | Latitude of the centre of the pixel, in degrees. Negative = south |
| 8 | `longitude` | double | yes | Longitude of the centre of the pixel, in degrees. Positive = east |
| 9 | `cell_lat` | integer (32 bits) | yes | DERIVED. Map square of 1 degree: floor(latitude). The south edge of the square |
| 10 | `cell_lon` | integer (32 bits) | yes | DERIVED. Map square of 1 degree: floor(longitude). The west edge of the square |
| 11 | `is_tropics` | boolean | yes | DERIVED. TRUE when the detection is north of the Tropic of Capricorn (23.44 S) |
| 12 | `bright_ti4` | double | yes | Brightness temperature of channel I-4 (3.74 micrometres), in kelvin. The channel that sees fires |
| 13 | `bright_ti5` | double | yes | Brightness temperature of channel I-5 (11.45 micrometres), in kelvin. The background temperature |
| 14 | `scan` | double | yes | Real width of the pixel across the satellite track, in km. Pixels are larger at the edge of the image |
| 15 | `track` | double | yes | Real height of the pixel along the satellite track, in km |
| 16 | `frp_mw` | double | yes | DERIVED. Fire power in MW. A raw value of 0 means 'not computed' and becomes NULL |
| 17 | `is_saturated` | boolean | yes | DERIVED. TRUE when the sensor was saturated (I-4 at 367 K or folded under 208 K): power is less sure |
| 18 | `daynight` | text | yes | D = day pass, N = night pass |
| 19 | `confidence_level` | text | yes | DERIVED. Confidence with one coding for all files: low, nominal or high |
| 20 | `is_reliable` | boolean | yes | DERIVED. TRUE when confidence is nominal or high |
| 21 | `detection_type` | text | yes | Type code of NASA as text. NULL for live rows: not classified yet. Never replaced by 0 |
| 22 | `version` | text | yes | Processing version of NASA. 2.0NRT = live (near real time). 2 = checked (standard) |
| 23 | `data_quality` | text | yes | DERIVED. NRT = live row, not checked by NASA yet. standard = checked row |
| 24 | `row_hash` | text | yes | TECHNICAL. md5 of the values that can change. MERGE updates a row only when this hash changes |
| 25 | `acq_year` (partition) | integer (32 bits) | yes | DERIVED. Year of the pass. Partition column of silver |
| 26 | `month` | text | yes | DERIVED. Month of the pass as text YYYY-MM |
| 27 | `_batch_id` | text | yes | TECHNICAL. Name of the batch that brought the row. One batch = one raw file |
| 28 | `_source_file` | text | yes | TECHNICAL. Name of the raw file that brought the row |
| 29 | `_ingested_at` | timestamp (UTC) | yes | TECHNICAL. Moment when the row entered bronze, in UTC |
| 30 | `_silver_at` | timestamp (UTC) | yes | TECHNICAL. Moment when the row was written in silver, in UTC |

### `silver/detections_quarantine`

Rejected rows and the quality rules they broke.

| Fact | Value |
|---|---|
| Rows | 472 |
| Version | 3 (4 entries in the transaction log; last operation: WRITE) |
| Data files | 4 files, 0.06 MB |
| Partition columns | _batch_id |
| Created (UTC) | 2026-12-14 06:29 |
| Last write (UTC) | 2026-12-14 06:31 |
| Fed by | `bronze/fire_detections` |
| Refresh | after each bronze batch: the rejected rows are appended |
| Owner (role) | data engineer (quality) |
| Sensitivity | public open data (NASA). Coordinates can point to private land |
| Retention | old versions are removed by VACUUM after an erasure request |
| Delta protocol | reader 1, writer 2 |

| # | Column | Type | NULL allowed | Meaning |
|---:|---|---|---|---|
| 1 | `latitude` | double | yes | Latitude of the centre of the pixel, in degrees. Negative = south |
| 2 | `longitude` | double | yes | Longitude of the centre of the pixel, in degrees. Positive = east |
| 3 | `bright_ti4` | double | yes | Brightness temperature of channel I-4 (3.74 micrometres), in kelvin. The channel that sees fires |
| 4 | `scan` | double | yes | Real width of the pixel across the satellite track, in km. Pixels are larger at the edge of the image |
| 5 | `track` | double | yes | Real height of the pixel along the satellite track, in km |
| 6 | `acq_date` | date | yes | Date of the satellite pass, in UTC |
| 7 | `acq_time` | text | yes | Time of the satellite pass, in UTC, always 4 digits HHMM |
| 8 | `satellite` | text | yes | Satellite code of NASA. N20 = NOAA-20 (called JPSS-1 before launch) |
| 9 | `instrument` | text | yes | Name of the instrument: VIIRS. The live file has no such column |
| 10 | `confidence` | text | yes | Confidence of the detection as NASA wrote it: low, nominal, high in the live file; l, n, h in yearly files |
| 11 | `version` | text | yes | Processing version of NASA. 2.0NRT = live (near real time). 2 = checked (standard) |
| 12 | `bright_ti5` | double | yes | Brightness temperature of channel I-5 (11.45 micrometres), in kelvin. The background temperature |
| 13 | `frp` | double | yes | Fire Radiative Power in megawatts (MW): the heat power that the pixel sends out |
| 14 | `daynight` | text | yes | D = day pass, N = night pass |
| 15 | `type` | text | yes | Kind of heat source, by NASA: 0 vegetation fire, 1 volcano, 2 other static land source, 3 offshore. Only in checked files |
| 16 | `_source_file` | text | yes | TECHNICAL. Name of the raw file that brought the row |
| 17 | `_ingested_at` | timestamp (UTC) | yes | TECHNICAL. Moment when the row entered bronze, in UTC |
| 18 | `_batch_id` (partition) | text | yes | TECHNICAL. Name of the batch that brought the row. One batch = one raw file |
| 19 | `detection_id` | text | yes | TECHNICAL KEY. md5 of satellite | date | time | latitude | longitude (5 decimals). One detection = one ID |
| 20 | `failed_rules` | text | yes | List of the quality rules that the row broke, for example R2 or R1,R7 |
| 21 | `_quarantined_at` | timestamp (UTC) | yes | TECHNICAL. Moment when the row was put in quarantine, in UTC |

### `silver/dim_satellite`

Reference: satellite codes of NASA FIRMS.

| Fact | Value |
|---|---|
| Rows | 3 |
| Version | 0 (1 entries in the transaction log; last operation: WRITE) |
| Data files | 1 files, 0.00 MB |
| Partition columns | none |
| Created (UTC) | 2026-12-14 06:29 |
| Last write (UTC) | 2026-12-14 06:29 |
| Fed by | reference: NASA code list (typed by us) |
| Refresh | written once; rewritten only if we change the code list in the program |
| Owner (role) | data engineer (quality) |
| Sensitivity | reference list. No coordinate, no personal data |
| Retention | kept: never vacuumed |
| Delta protocol | reader 1, writer 2 |

| # | Column | Type | NULL allowed | Meaning |
|---:|---|---|---|---|
| 1 | `satellite_code` | text | yes | Code written by NASA in the column satellite |
| 2 | `satellite_name` | text | yes | Usual name of the satellite |
| 3 | `name_before_launch` | text | yes | Name of the satellite before its launch |
| 4 | `used_in_this_project` | boolean | yes | TRUE for the satellite that this project loads |
| 5 | `source` | text | yes | Where the reference values come from |

### `silver/dim_detection_type`

Reference: the four detection type codes of NASA FIRMS.

| Fact | Value |
|---|---|
| Rows | 4 |
| Version | 0 (1 entries in the transaction log; last operation: WRITE) |
| Data files | 1 files, 0.00 MB |
| Partition columns | none |
| Created (UTC) | 2026-12-14 06:29 |
| Last write (UTC) | 2026-12-14 06:29 |
| Fed by | reference: NASA code list (typed by us) |
| Refresh | written once; rewritten only if we change the code list in the program |
| Owner (role) | data engineer (quality) |
| Sensitivity | reference list. No coordinate, no personal data |
| Retention | kept: never vacuumed |
| Delta protocol | reader 1, writer 2 |

| # | Column | Type | NULL allowed | Meaning |
|---:|---|---|---|---|
| 1 | `type_code` | text | yes | Code written by NASA in the column type |
| 2 | `type_label` | text | yes | Meaning of the code |
| 3 | `is_vegetation_fire` | boolean | yes | TRUE only for type 0 |
| 4 | `source` | text | yes | Where the reference values come from |

## Layer gold

### `gold/daily_activity`

Per day: detections, reliable detections, vegetation fires, fire power.

| Fact | Value |
|---|---|
| Rows | 1,097 |
| Version | 51 (52 entries in the transaction log; last operation: WRITE) |
| Data files | 37 files, 0.26 MB |
| Partition columns | month |
| Created (UTC) | 2026-12-14 06:29 |
| Last write (UTC) | 2026-12-14 06:33 |
| Fed by | `silver/detections` |
| Refresh | after each silver batch: only the months touched are rewritten |
| Owner (role) | data analyst |
| Sensitivity | aggregates only: counts per day, per month, per map square of 1 degree |
| Retention | old versions are kept: they are the audit trail (time travel) |
| Delta protocol | reader 1, writer 2 |

| # | Column | Type | NULL allowed | Meaning |
|---:|---|---|---|---|
| 1 | `month` (partition) | text | yes | Month as text YYYY-MM. Partition column: one month can be rewritten alone |
| 2 | `acq_date` | date | yes | Day of the satellite pass, in UTC |
| 3 | `acq_year` | integer (32 bits) | yes | Year of the satellite pass |
| 4 | `data_quality` | text | yes | NRT = live rows, not checked by NASA yet. standard = checked rows. Never mixed in one row |
| 5 | `detections` | integer (64 bits) | yes | Number of valid detections. A detection is one hot pixel, not one fire |
| 6 | `reliable_detections` | integer (64 bits) | yes | Detections with confidence nominal or high |
| 7 | `vegetation_fire_detections` | integer (64 bits) | yes | Detections of type 0 (presumed vegetation fire) |
| 8 | `other_source_detections` | integer (64 bits) | yes | Detections of type 1, 2 or 3 (volcano, static land source, offshore) |
| 9 | `not_classified_detections` | integer (64 bits) | yes | Detections with no type yet (live rows) |
| 10 | `day_detections` | integer (64 bits) | yes | Detections made on a day pass |
| 11 | `night_detections` | integer (64 bits) | yes | Detections made on a night pass |
| 12 | `tropics_detections` | integer (64 bits) | yes | Detections north of the Tropic of Capricorn |
| 13 | `saturated_detections` | integer (64 bits) | yes | Detections where the sensor was saturated |
| 14 | `detections_with_power` | integer (64 bits) | yes | Detections that have a fire power value (not NULL) |
| 15 | `frp_total_mw` | double | yes | Sum of fire power, in MW |
| 16 | `frp_mean_mw` | double | yes | Mean fire power per detection, in MW. To combine rows, use frp_total_mw / detections_with_power |

### `gold/cell_monthly`

Per month and map square of 1 degree: detections and fire power.

| Fact | Value |
|---|---|
| Rows | 15,713 |
| Version | 51 (52 entries in the transaction log; last operation: WRITE) |
| Data files | 37 files, 0.44 MB |
| Partition columns | month |
| Created (UTC) | 2026-12-14 06:29 |
| Last write (UTC) | 2026-12-14 06:33 |
| Fed by | `silver/detections` |
| Refresh | after each silver batch: only the months touched are rewritten |
| Owner (role) | data analyst |
| Sensitivity | aggregates only: counts per day, per month, per map square of 1 degree |
| Retention | old versions are kept: they are the audit trail (time travel) |
| Delta protocol | reader 1, writer 2 |

| # | Column | Type | NULL allowed | Meaning |
|---:|---|---|---|---|
| 1 | `month` (partition) | text | yes | Month as text YYYY-MM. Partition column: one month can be rewritten alone |
| 2 | `acq_year` | integer (32 bits) | yes | Year of the satellite pass |
| 3 | `cell_lat` | integer (32 bits) | yes | Map square of 1 degree: south edge, floor(latitude) |
| 4 | `cell_lon` | integer (32 bits) | yes | Map square of 1 degree: west edge, floor(longitude) |
| 5 | `data_quality` | text | yes | NRT = live rows, not checked by NASA yet. standard = checked rows. Never mixed in one row |
| 6 | `detections` | integer (64 bits) | yes | Number of valid detections. A detection is one hot pixel, not one fire |
| 7 | `reliable_detections` | integer (64 bits) | yes | Detections with confidence nominal or high |
| 8 | `active_days` | integer (64 bits) | yes | Number of days of the month with at least one detection in the square |
| 9 | `frp_total_mw` | double | yes | Sum of fire power, in MW |
| 10 | `frp_max_mw` | double | yes | Highest fire power of one detection, in MW |

### `gold/type_monthly`

Per month and detection type, with 'not classified yet'.

| Fact | Value |
|---|---|
| Rows | 109 |
| Version | 51 (52 entries in the transaction log; last operation: WRITE) |
| Data files | 37 files, 0.09 MB |
| Partition columns | month |
| Created (UTC) | 2026-12-14 06:29 |
| Last write (UTC) | 2026-12-14 06:33 |
| Fed by | `silver/detections` |
| Refresh | after each silver batch: only the months touched are rewritten |
| Owner (role) | data analyst |
| Sensitivity | aggregates only: counts per day, per month, per map square of 1 degree |
| Retention | old versions are kept: they are the audit trail (time travel) |
| Delta protocol | reader 1, writer 2 |

| # | Column | Type | NULL allowed | Meaning |
|---:|---|---|---|---|
| 1 | `month` (partition) | text | yes | Month as text YYYY-MM. Partition column: one month can be rewritten alone |
| 2 | `acq_year` | integer (32 bits) | yes | Year of the satellite pass |
| 3 | `type_code` | text | yes | Type code of NASA (0, 1, 2, 3), or NA for 'not classified yet' |
| 4 | `type_label` | text | yes | Name of the type, from the reference table |
| 5 | `data_quality` | text | yes | NRT = live rows, not checked by NASA yet. standard = checked rows. Never mixed in one row |
| 6 | `detections` | integer (64 bits) | yes | Number of valid detections. A detection is one hot pixel, not one fire |
| 7 | `reliable_detections` | integer (64 bits) | yes | Detections with confidence nominal or high |
| 8 | `frp_total_mw` | double | yes | Sum of fire power, in MW |

### `gold/daynight_monthly`

Per month, day or night, and confidence level.

| Fact | Value |
|---|---|
| Rows | 185 |
| Version | 51 (52 entries in the transaction log; last operation: WRITE) |
| Data files | 37 files, 0.14 MB |
| Partition columns | month |
| Created (UTC) | 2026-12-14 06:29 |
| Last write (UTC) | 2026-12-14 06:33 |
| Fed by | `silver/detections` |
| Refresh | after each silver batch: only the months touched are rewritten |
| Owner (role) | data analyst |
| Sensitivity | aggregates only: counts per day, per month, per map square of 1 degree |
| Retention | old versions are kept: they are the audit trail (time travel) |
| Delta protocol | reader 1, writer 2 |

| # | Column | Type | NULL allowed | Meaning |
|---:|---|---|---|---|
| 1 | `month` (partition) | text | yes | Month as text YYYY-MM. Partition column: one month can be rewritten alone |
| 2 | `acq_year` | integer (32 bits) | yes | Year of the satellite pass |
| 3 | `daynight` | text | yes | D = day pass, N = night pass |
| 4 | `confidence_level` | text | yes | Confidence: low, nominal or high |
| 5 | `data_quality` | text | yes | NRT = live rows, not checked by NASA yet. standard = checked rows. Never mixed in one row |
| 6 | `detections` | integer (64 bits) | yes | Number of valid detections. A detection is one hot pixel, not one fire |
| 7 | `detections_with_power` | integer (64 bits) | yes | Detections that have a fire power value (not NULL) |
| 8 | `frp_total_mw` | double | yes | Sum of fire power, in MW |
| 9 | `frp_mean_mw` | double | yes | Mean fire power per detection, in MW. To combine rows, use frp_total_mw / detections_with_power |
| 10 | `frp_median_mw` | double | yes | Median fire power, in MW. Cannot be combined across rows |
| 11 | `frp_p90_mw` | double | yes | Fire power that 90 % of the detections stay under, in MW. Cannot be combined across rows |
| 12 | `saturated_detections` | integer (64 bits) | yes | Detections where the sensor was saturated |

## Layer meta

### `meta/batch_tracking`

Which batch was processed, in which layer, with which result.

| Fact | Value |
|---|---|
| Rows | 17 |
| Version | 17 (18 entries in the transaction log; last operation: WRITE) |
| Data files | 2 files, 0.01 MB |
| Partition columns | none |
| Created (UTC) | 2026-12-14 06:29 |
| Last write (UTC) | 2026-12-14 06:33 |
| Fed by | written by the pipeline itself (not in the lineage log) |
| Refresh | one append per batch and per layer |
| Owner (role) | data engineer (governance) |
| Sensitivity | technical logs. No coordinate, no personal data |
| Retention | kept: never vacuumed |
| Delta protocol | reader 1, writer 2 |

| # | Column | Type | NULL allowed | Meaning |
|---:|---|---|---|---|
| 1 | `run_id` | text | yes | Name of one run of one pipeline step |
| 2 | `batch_id` | text | yes | Name of the batch, or of the request, that caused the write |
| 3 | `layer` | text | yes | bronze, silver or gold |
| 4 | `source_file` | text | yes | Raw file of the batch |
| 5 | `sha256` | text | yes | Fingerprint of the raw file. The same file always gives the same value |
| 6 | `write_mode` | text | yes | How the table was written: append, MERGE, overwrite of a partition |
| 7 | `table_name` | text | yes | Table that was written |
| 8 | `table_version` | integer (64 bits) | yes | Version of the table after the write |
| 9 | `rows_in` | integer (64 bits) | yes | Rows read by the step |
| 10 | `rows_out` | integer (64 bits) | yes | Rows written by the step |
| 11 | `rows_rejected` | integer (64 bits) | yes | Rows sent to quarantine by the step |
| 12 | `details` | text | yes | More facts about the step, as JSON text |
| 13 | `started_at` | timestamp (UTC) | yes | Start of the step, in UTC |
| 14 | `finished_at` | timestamp (UTC) | yes | End of the step, in UTC |

### `meta/quality_log`

One row per quality rule and per batch: rows checked and rejected.

| Fact | Value |
|---|---|
| Rows | 35 |
| Version | 5 (6 entries in the transaction log; last operation: OPTIMIZE) |
| Data files | 1 files, 0.00 MB |
| Partition columns | none |
| Created (UTC) | 2026-12-14 06:29 |
| Last write (UTC) | 2026-12-14 06:33 |
| Fed by | written by the pipeline itself (not in the lineage log) |
| Refresh | one append per silver batch: one row per quality rule |
| Owner (role) | data engineer (governance) |
| Sensitivity | technical logs. No coordinate, no personal data |
| Retention | kept: never vacuumed |
| Delta protocol | reader 1, writer 2 |

| # | Column | Type | NULL allowed | Meaning |
|---:|---|---|---|---|
| 1 | `run_id` | text | yes | Name of one run of one pipeline step |
| 2 | `batch_id` | text | yes | Name of the batch, or of the request, that caused the write |
| 3 | `rule_id` | text | yes | Quality rule: R1 to R7 |
| 4 | `rule` | text | yes | What the rule checks, in plain words |
| 5 | `rows_checked` | integer (64 bits) | yes | Rows that the rule looked at |
| 6 | `rows_failed` | integer (64 bits) | yes | Rows that broke the rule |
| 7 | `fail_rate_pct` | double | yes | rows_failed / rows_checked, in percent |
| 8 | `checked_at` | timestamp (UTC) | yes | Moment of the check, in UTC |

### `meta/lineage_log`

Which version of which table produced which version of which table.

| Fact | Value |
|---|---|
| Rows | 226 |
| Version | 7 (8 entries in the transaction log; last operation: WRITE) |
| Data files | 2 files, 0.01 MB |
| Partition columns | none |
| Created (UTC) | 2026-12-14 06:29 |
| Last write (UTC) | 2026-12-14 06:33 |
| Fed by | written by the pipeline itself (not in the lineage log) |
| Refresh | one append per batch or per erasure request: one row per write |
| Owner (role) | data engineer (governance) |
| Sensitivity | technical logs. No coordinate, no personal data |
| Retention | kept: never vacuumed |
| Delta protocol | reader 1, writer 2 |

| # | Column | Type | NULL allowed | Meaning |
|---:|---|---|---|---|
| 1 | `run_id` | text | yes | Name of one run of one pipeline step |
| 2 | `batch_id` | text | yes | Name of the batch, or of the request, that caused the write |
| 3 | `source_table` | text | yes | Table (or raw file, or request) that was read |
| 4 | `source_version` | integer (64 bits) | yes | Version of the source table that was read |
| 5 | `target_table` | text | yes | Table that was written |
| 6 | `target_version` | integer (64 bits) | yes | Version of the target table after the write |
| 7 | `operation` | text | yes | Kind of write: APPEND, MERGE, OVERWRITE of one partition, DELETE |
| 8 | `rows_written` | integer (64 bits) | yes | Rows written (or deleted) by the operation |
| 9 | `written_at` | timestamp (UTC) | yes | Moment of the write, in UTC |

### `meta/erasure_register`

Erasure requests (GDPR art. 17) and proof of their execution.

| Fact | Value |
|---|---|
| Rows | 1 |
| Version | 0 (1 entries in the transaction log; last operation: WRITE) |
| Data files | 1 files, 0.01 MB |
| Partition columns | none |
| Created (UTC) | 2026-12-14 06:34 |
| Last write (UTC) | 2026-12-14 06:34 |
| Fed by | written by the pipeline itself (not in the lineage log) |
| Refresh | one append per erasure request |
| Owner (role) | data engineer (governance) |
| Sensitivity | technical logs. No coordinate, no personal data |
| Retention | kept: never vacuumed |
| Delta protocol | reader 1, writer 2 |

| # | Column | Type | NULL allowed | Meaning |
|---:|---|---|---|---|
| 1 | `request_id` | text | yes | Name of the erasure request |
| 2 | `request_kind` | text | yes | Kind of request. This project has only a SIMULATED one |
| 3 | `legal_basis` | text | yes | Legal text behind the request |
| 4 | `subject_reference` | text | yes | Who asked. Never a name, never a coordinate |
| 5 | `scope` | text | yes | What had to be erased, in words |
| 6 | `requested_at` | timestamp (UTC) | yes | Moment of the request, in UTC |
| 7 | `executed_at` | timestamp (UTC) | yes | Moment of the delete, in UTC |
| 8 | `rows_deleted` | text | yes | Rows deleted in each table, as JSON text |
| 9 | `versions_before` | text | yes | Version of each table before the delete, as JSON text |
| 10 | `versions_after_delete` | text | yes | Version of each table after the delete, as JSON text |
| 11 | `vacuum_at` | timestamp (UTC) | yes | Moment when the old files were removed for good, in UTC |
| 12 | `files_removed` | integer (64 bits) | yes | Number of old data files removed by VACUUM |
| 13 | `old_version_readable_after` | boolean | yes | FALSE = the proof: the version from before the delete cannot be read any more |
| 14 | `operator` | text | yes | Who ran the erasure |
| 15 | `note` | text | yes | Free text |

### `meta/catalog`

Generated list of every table: schema, version, rows, files.

| Fact | Value |
|---|---|
| Rows | 184 |
| Version | 0 (1 entries in the transaction log; last operation: WRITE) |
| Data files | 1 files, 0.01 MB |
| Partition columns | none |
| Created (UTC) | 2026-12-14 06:34 |
| Last write (UTC) | 2026-12-14 06:34 |
| Fed by | written by the pipeline itself (not in the lineage log) |
| Refresh | rewritten in full at each run of scripts/07_build_catalog.py |
| Owner (role) | data engineer (governance) |
| Sensitivity | technical logs. No coordinate, no personal data |
| Retention | kept: never vacuumed |
| Delta protocol | reader 1, writer 2 |

| # | Column | Type | NULL allowed | Meaning |
|---:|---|---|---|---|
| 1 | `layer_name` | text | yes | bronze, silver, gold or meta |
| 2 | `table_name` | text | yes | Table that was written |
| 3 | `table_description` | text | yes | What the table holds |
| 4 | `column_position` | integer (64 bits) | yes | Place of the column in the table, from 1 |
| 5 | `column_name` | text | yes | Name of the column |
| 6 | `data_type` | text | yes | Type of the column |
| 7 | `nullable` | boolean | yes | TRUE when the column accepts NULL |
| 8 | `is_partition_column` | boolean | yes | TRUE when the table is split in folders by this column |
| 9 | `description` | text | yes | Meaning of the column |
| 10 | `table_version` | integer (64 bits) | yes | Version of the table after the write |
| 11 | `table_rows` | integer (64 bits) | yes | Rows in the table when the catalog was generated |
| 12 | `table_files` | integer (64 bits) | yes | Data files of the current version |
| 13 | `table_megabytes` | double | yes | Size of the data files of the current version, in MB |
| 14 | `generated_at` | timestamp (UTC) | yes | Moment when the catalog was generated, in UTC |
