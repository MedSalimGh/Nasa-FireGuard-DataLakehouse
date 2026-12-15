# Data dictionary

> Notes in English. The French version is on the "sources" slides of the presentation.
> This page explains every column of the raw files, and the columns that we add.

Where the numbers come from:

| Words | Meaning |
|---|---|
| **Profile** | `outputs/profiling/profile_report.md`, written by `scripts/01b_profile_data.py` on 14 Dec 2026, 01:56 UTC. It reads the raw files as text |
| **Silver query** | A read-only query on `silver/detections`, version 12, on 14 Dec 2026, after the golden run of that night. The table then held the rows left after the erasure demo |
| **NASA says** | NASA's page "Active Fire Data Attributes for MODIS and VIIRS", read on 13 Dec 2026 (link at the end) |

One row is one **detection**: one hot pixel seen during one pass of the satellite. It is not one fire.

## 1. Where each column lives

```
  raw CSV file                 bronze/fire_detections            silver/detections
  13 columns (live file)       the same columns, fixed types     the same measures
  15 columns (yearly file) --> + 3 technical columns         --> + 1 technical ID   (detection_id)
                               = 18 columns                      + derived columns  (map square, flags, ...)
                                                                 = 30 columns
  values as NASA wrote them    values as NASA wrote them         one coding per idea, odd rows flagged
```

1. Bronze changes no value. It only gives a fixed type to each column.
2. Silver keeps the measures, maps the codes, and adds columns computed from the others.
3. The meanings below are the same as in the generated catalog. Both come from `src/lakehouse/catalog.py`.

## 2. The 15 raw columns

"Live" is the frozen live file (47,149 rows, 6 to 13 Dec 2026).
"Yearly" is the three checked files together (2025, 2024 and 2023: 4,089,598 rows).
No column has an empty value, in any file (profile).

| # | Column | In the live file | In the yearly files | Type in bronze | Meaning | Real values (profile) | Quality note |
|---:|---|---|---|---|---|---|---|
| 1 | `latitude` | yes | yes | double | Latitude of the centre of the pixel, in degrees. Negative = south | Live: −46.172 to −10.055. Yearly: −43.563 to −9.263 | Rule R2: must be between −44 and −9. It is the centre of a pixel, not the exact place of the fire |
| 2 | `longitude` | yes | yes | double | Longitude of the centre of the pixel, in degrees. Positive = east | Live: 114.702 to 179.871. Yearly: 113.562 to 153.619 | Rule R2: must be between 112 and 154. 389 live rows are east of 160° E: quarantine |
| 3 | `bright_ti4` | yes | yes | double | Brightness temperature of channel I-4 (3.74 micrometres), in kelvin. The channel that sees fires | 207.93 to 367, in every file | Rule R7: 207 to 368 K. 367 K is the ceiling of the sensor: flag `is_saturated`. We never average this column |
| 4 | `scan` | yes | yes | double | Real width of the pixel across the satellite track, in km. Pixels are larger at the edge of the image | 0.32 to 0.8, in every file | No rule |
| 5 | `track` | yes | yes | double | Real height of the pixel along the satellite track, in km | 0.36 to 0.78, in every file | No rule |
| 6 | `acq_date` | yes | yes | date | Date of the satellite pass, in UTC | Live: 2026-12-06 to 2026-12-13. Yearly: 2023-01-01 to 2025-12-31 | Rule R3: inside the period of the batch. Seven calendar days have no row (section 6) |
| 7 | `acq_time` | yes | yes | text | Time of the satellite pass, in UTC, as text HHMM. Text keeps the zeros in front | Live: `0058` to `1817`. Yearly: `0227` to `1828`. Always 4 characters | Rule R4: a real time of day. Read as a number, `0244` would become 244 |
| 8 | `satellite` | yes | yes | text | Satellite code of NASA. N20 = NOAA-20 (called JPSS-1 before launch) | `N20` in every row | Rule R6: the code must exist in `silver/dim_satellite` |
| 9 | `instrument` | **no** | yes | text | Name of the instrument: VIIRS. The live file has no such column | `VIIRS` in every row of the yearly files | NULL in bronze for the live rows. Silver writes `VIIRS`, read from the file name. We announce it |
| 10 | `confidence` | yes | yes | text | Confidence of the detection as NASA wrote it: low, nominal, high in the live file; l, n, h in yearly files | Live: nominal 81.01 %, low 12.28 %, high 6.71 %. Yearly, 2025 · 2024 · 2023: `n` 83.92 · 83.92 · 81.46 %, `l` 9.35 · 9.48 · 10.7 %, `h` 6.73 · 6.6 · 7.85 % | Rule R5, after both codings are mapped. Low confidence is kept and flagged: `is_reliable` is false |
| 11 | `version` | yes | yes | text | Processing version of NASA. 2.0NRT = live (near real time). 2 = checked (standard) | Live: `2.0NRT`. Yearly: `2` | It gives the column `data_quality` of silver. It is text: `2.0NRT` is not a number |
| 12 | `bright_ti5` | yes | yes | double | Brightness temperature of channel I-5 (11.45 micrometres), in kelvin. The background temperature | Live: 242.02 to 378.03. Yearly: 0 to 381.22. The value 0 sits in 78 rows of the 2024 file. Without these rows: 221.73 to 381.22 (silver query) | Rule R7: 150 to 400 K. The 78 rows at 0 K are in quarantine: night detections of December 2024 |
| 13 | `frp` | yes | yes | double | Fire Radiative Power in megawatts (MW): the heat power that the pixel sends out | Live: 0 to 758.79. Yearly: 0 to 2,341.78. Exactly 0 in 14 live rows and in 279, 226 and 337 rows of 2025, 2024, 2023 | Rule R7: never negative. NASA writes 0 when the power could not be computed. Silver turns this 0 into NULL (`frp_mw`) |
| 14 | `daynight` | yes | yes | text | D = day pass, N = night pass | Live: D 63.29 %, N 36.71 %. Yearly, share of D: 63.32 % (2025), 65.54 % (2024), 60.52 % (2023) | NASA says: the live data uses the direction of the orbit, the checked data uses the angle of the sun. So live and checked shares are not fully comparable |
| 15 | `type` | **no** | yes | text | Kind of heat source, by NASA: 0 vegetation fire, 1 volcano, 2 other static land source, 3 offshore. Only in checked files | 2025: `0` 99.07 %, `2` 0.86 %, `3` 0.07 %. 2024: 98.9 · 1.02 · 0.08 %. 2023: 99.18 · 0.76 · 0.06 %. No row has type 1 | NULL for the live rows: not classified yet. It never becomes 0. Rule R6 when a value is present |

Why two columns are text and not numbers:

- `acq_time` is a code of four characters. A number would lose the zeros in front.
- `type` is a code with four values. A code is a name, not a quantity. As text it joins the lookup table directly.

## 3. The three technical columns of bronze

Bronze adds them to every row. They answer three questions: which file, when, which delivery.

| Column | Type | Meaning | Example |
|---|---|---|---|
| `_source_file` | text | TECHNICAL. Name of the raw file that brought the row | `viirs-jpss1_2025_Australia.csv` |
| `_ingested_at` | timestamp (UTC) | TECHNICAL. Moment when the row entered bronze, in UTC | The time of the pipeline run that loaded the batch |
| `_batch_id` | text, partition column | TECHNICAL. Name of the batch that brought the row. One batch = one raw file | `std_2025` |

The five batches (the last one is **SIMULATED**, we built it for demo 2):

| `_batch_id` | Raw file | Rows in the file |
|---|---|---:|
| `nrt_20261214T0042` | `J1_VIIRS_C2_Australia_NewZealand_7d__20261214T0042Z.csv` | 47,149 |
| `std_2025` | `viirs-jpss1_2025_Australia.csv` | 1,247,851 |
| `std_2024` | `viirs-jpss1_2024_Australia.csv` | 1,059,409 |
| `std_2023` | `viirs-jpss1_2023_Australia.csv` | 1,782,338 |
| `corr_2025_SIMULATED` | `SIMULATED_correction_2025_type.csv` | 584 |

After the erasure demo, bronze holds 47 rows fewer for `std_2025` and 12 rows fewer for `std_2024`.

## 4. The columns that silver adds

Counts come from the silver query: 4,136,216 rows, and 4,136,216 distinct `detection_id`.

| Column | Type | How it is computed | Real values (silver query) | Why we need it |
|---|---|---|---|---|
| `detection_id` | text, 32 characters | TECHNICAL KEY. MD5 of satellite, date, time on 4 digits, latitude and longitude on 5 decimals | One ID per row: 4,136,216 distinct values | The files have no ID. Without it: no deduplication, no MERGE |
| `acq_ts_utc` | timestamp (UTC) | DERIVED. `acq_date` and `acq_time` as one timestamp | 2023-01-01 03:17 to 2026-12-13 17:04 | One column to sort and filter by moment |
| `acq_time` | text | Same as in bronze, always on 4 digits | 4 characters in every row | The time used by the ID |
| `cell_lat` | integer | DERIVED. `floor(latitude)`: the south edge of a map square of 1 degree | −44 to −10 | Gold counts per square (scenario S2) |
| `cell_lon` | integer | DERIVED. `floor(longitude)`: the west edge of the square | 113 to 153 | Same |
| `is_tropics` | boolean | DERIVED. TRUE when `latitude` > −23.44: north of the Tropic of Capricorn | TRUE in 3,280,679 rows | The fire season differs between north and south (scenario S1) |
| `frp_mw` | double | DERIVED. `frp`, with 0 turned into NULL | 0.02 to 2,341.78. NULL in 856 rows | A 0 would pull every average down |
| `is_saturated` | boolean | DERIVED. TRUE when `bright_ti4` is 367 K or more, or under 208 K | TRUE in 352,671 rows | The sensor was at its ceiling: the power is less sure |
| `confidence_level` | text | DERIVED. One coding for all files: `low`, `nominal`, `high` | nominal 3,425,710 · low 413,566 · high 296,940 | A GROUP BY on the raw column would give six groups |
| `is_reliable` | boolean | DERIVED. TRUE when the confidence is nominal or high | FALSE in 413,566 rows | Gold gives two counts: all detections, and reliable ones |
| `instrument` | text | The raw value. For the live rows: `VIIRS`, read from the file name | `VIIRS` in every row | No hole in silver. Bronze keeps the NULL |
| `detection_type` | text | The raw column `type`, under a clearer name | `0`: 4,051,113 · `2`: 35,601 · `3`: 2,743 · NULL: 46,759 | NULL = not classified yet. Never replaced by 0 |
| `data_quality` | text | DERIVED. `NRT` when `version` holds "RT", else `standard` | NRT 46,759 · standard 4,089,457 | Every gold number says "live" or "checked" |
| `row_hash` | text | TECHNICAL. MD5 of the values that can change: power, temperatures, pixel size, confidence, day or night, version, type, instrument | 4,135,923 distinct values | A MERGE updates a row only when this hash changes |
| `acq_year` | integer, partition column | DERIVED. Year of the pass | 2023 to 2026 | A correction or an erasure rewrites one year only |
| `month` | text | DERIVED. Month of the pass, `YYYY-MM` | 37 months, `2023-01` to `2026-12` | Gold is partitioned by month |
| `_silver_at` | timestamp (UTC) | TECHNICAL. Moment when the row was written in silver, in UTC | | Tracing |

Silver also keeps the raw measures (`latitude`, `longitude`, `bright_ti4`, `bright_ti5`, `scan`, `track`, `daynight`, `version`, `satellite`, `acq_date`)
and the three technical columns of bronze.

The quarantine table `silver/detections_quarantine` keeps the row as it arrived in bronze, plus three columns:

| Column | Meaning | Real values |
|---|---|---|
| `detection_id` | The ID that the row would have in silver | |
| `failed_rules` | List of the quality rules that the row broke, for example R2 or R1,R7 | `R1`: 5 rows · `R2`: 389 rows · `R7`: 78 rows. No row broke two rules |
| `_quarantined_at` | TECHNICAL. Moment when the row was put in quarantine, in UTC | |

## 5. The two lookup tables

NASA publishes its code lists on a web page, not as a file. We typed these two tables from that page. We say so in the column `source` of each table.

`silver/dim_satellite`

| `satellite_code` | `satellite_name` | `name_before_launch` | `used_in_this_project` |
|---|---|---|---|
| `N` | Suomi NPP | | no |
| `N20` | NOAA-20 | JPSS-1 | **yes** |
| `N21` | NOAA-21 | JPSS-2 | no |

`silver/dim_detection_type`

| `type_code` | `type_label` | `is_vegetation_fire` | In our files |
|---|---|---|---|
| `0` | presumed vegetation fire | yes | yes |
| `1` | active volcano | no | no row has it |
| `2` | other static land source | no | yes |
| `3` | offshore | no | yes |

## 6. Facts to know before using a column

| Fact | Detail |
|---|---|
| A detection is not a fire | One fire gives many rows: several pixels, several passes. No column gives a burned area |
| Times are UTC | Australia is 8 to 11 hours ahead of UTC. "Per day" means a UTC day |
| Seven calendar days have no row | 19, 20, 21 and 22 July 2023 · 30 September 2023 · 4 and 5 February 2024. The cause is not known. We state none |
| A hole in 2026 | January to November 2026 are missing: the yearly file of 2026 does not exist yet, and older live data needs a NASA login |
| Live and checked rows differ | NASA says: live positions can differ from checked ones, usually by less than 100 m. The live rows have no `type` |
| `bright_ti4` under 208 K | 48 live rows and 752, 600 and 918 rows of 2025, 2024, 2023. NASA says: a very strong fire can show a false low value. Silver flags them with `is_saturated` |

## 7. Where to find more

- Every table and every column, generated from the lakehouse itself: [`outputs/catalog/catalog.md`](../outputs/catalog/catalog.md). Run `python scripts/07_build_catalog.py` to rebuild it.
- The ranges and the codes of each raw file: [`outputs/profiling/profile_report.md`](../outputs/profiling/profile_report.md).
- The two file shapes, side by side: [`outputs/profiling/schema_diff.md`](../outputs/profiling/schema_diff.md).
- The publisher, the files and the rules of use: [data_source.md](data_source.md).
- NASA's page that explains the columns: <https://www.earthdata.nasa.gov/data/tools/firms/active-fire-data-attributes-modis-viirs>
