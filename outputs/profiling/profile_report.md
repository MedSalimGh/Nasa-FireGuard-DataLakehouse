# Profile of the raw files

Written by `scripts/01b_profile_data.py` on 2026-12-14 06:39 UTC.
Every column is read as text first. Nothing is corrected here.

## nrt_20261214T0042 · `J1_VIIRS_C2_Australia_NewZealand_7d__20261214T0042Z.csv`

- Rows: **47,149** (the manifest says 47,149). Columns: **13**. Size: 3,991,087 bytes.
- Dates: from 2026-12-06 to 2026-12-13. NASA file date: 2026-12-14 00:42:26 UTC.

### Columns

| column | empty | distinct values | not a number | minimum | maximum |
|---|---|---|---|---|---|
| latitude | 0 | 46,040 | 0 | -46.172 | -10.055 |
| longitude | 0 | 46,020 | 0 | 114.702 | 179.871 |
| bright_ti4 | 0 | 5,963 | 0 | 207.93 | 367 |
| scan | 0 | 49 | 0 | 0.32 | 0.8 |
| track | 0 | 43 | 0 | 0.36 | 0.78 |
| acq_date | 0 | 8 | - | 2026-12-06 | 2026-12-13 |
| acq_time | 0 | 191 | - | 0058 | 1817 |
| satellite | 0 | 1 | - | N20 | N20 |
| confidence | 0 | 3 | - | high | nominal |
| version | 0 | 1 | - | 2.0NRT | 2.0NRT |
| bright_ti5 | 0 | 6,516 | 0 | 242.02 | 378.03 |
| frp | 0 | 4,650 | 0 | 0 | 758.79 |
| daynight | 0 | 2 | - | D | N |

### Codes

`satellite`

| value | rows | % of rows |
|---|---|---|
| N20 | 47,149 | 100 |

`confidence`

| value | rows | % of rows |
|---|---|---|
| nominal | 38,195 | 81.01 |
| low | 5,791 | 12.28 |
| high | 3,163 | 6.71 |

`version`

| value | rows | % of rows |
|---|---|---|
| 2.0NRT | 47,149 | 100 |

`daynight`

| value | rows | % of rows |
|---|---|---|
| D | 29,841 | 63.29 |
| N | 17,308 | 36.71 |

### Checks that prepare the quality rules

| check | rows | share |
|---|---|---|
| R1 · same key twice (satellite, date, time, place) | 1 | 0.00 % |
| R2 · outside the Australia rectangle | 389 | 0.83 % |
| R4 · time that is not a real HHMM | 0 | 0.00 % |
| R7 · fire power below 0 | 0 | 0.00 % |
| R7 · temperature I-4 above 367 K | 0 | 0.00 % |
| R7 · temperature I-5 at 0 K (not physical) | 0 | 0.00 % |
| flag · temperature I-4 below 208 K | 48 | 0.10 % |
| flag · temperature I-4 exactly 367 K (sensor ceiling) | 4,184 | 8.87 % |
| flag · fire power exactly 0 (not computed) | 14 | 0.03 % |
| flag · low confidence | 5,791 | 12.28 % |

Length of the text in `acq_time`: 47,149 rows with 4 characters.

### Where the rows are

| place | rows | lat min | lat max | lon min | lon max |
|---|---|---|---|---|---|
| 1 inside the rectangle (mainland, Tasmania, Torres Strait) | 46,760 | -42.519 | -10.055 | 114.702 | 153.262 |
| 4 east of 160 E (Pacific islands, New Zealand) | 389 | -46.172 | -16.242 | 165.856 | 179.871 |

### Rows per day

| period | rows |
|---|---|
| 2026-12-06 | 6,673 |
| 2026-12-07 | 7,133 |
| 2026-12-08 | 7,666 |
| 2026-12-09 | 6,567 |
| 2026-12-10 | 5,829 |
| 2026-12-11 | 5,323 |
| 2026-12-12 | 3,843 |
| 2026-12-13 | 4,115 |

## std_2025 · `viirs-jpss1_2025_Australia.csv`

- Rows: **1,247,851** (the manifest says 1,247,851). Columns: **15**. Size: 102,666,971 bytes.
- Dates: from 2025-01-01 to 2025-12-31. NASA file date: 2026-10-10 13:25:46 UTC.

### Columns

| column | empty | distinct values | not a number | minimum | maximum |
|---|---|---|---|---|---|
| latitude | 0 | 868,479 | 0 | -43.542 | -9.962 |
| longitude | 0 | 892,607 | 0 | 113.562 | 153.541 |
| bright_ti4 | 0 | 6,550 | 0 | 207.93 | 367 |
| scan | 0 | 49 | 0 | 0.32 | 0.8 |
| track | 0 | 43 | 0 | 0.36 | 0.78 |
| acq_date | 0 | 365 | - | 2025-01-01 | 2025-12-31 |
| acq_time | 0 | 568 | - | 0227 | 1828 |
| satellite | 0 | 1 | - | N20 | N20 |
| instrument | 0 | 1 | - | VIIRS | VIIRS |
| confidence | 0 | 3 | - | h | n |
| version | 0 | 1 | - | 2 | 2 |
| bright_ti5 | 0 | 11,077 | 0 | 232.61 | 381.22 |
| frp | 0 | 15,774 | 0 | 0 | 2,341.78 |
| daynight | 0 | 2 | - | D | N |
| type | 0 | 3 | - | 0 | 3 |

### Codes

`satellite`

| value | rows | % of rows |
|---|---|---|
| N20 | 1,247,851 | 100 |

`instrument`

| value | rows | % of rows |
|---|---|---|
| VIIRS | 1,247,851 | 100 |

`confidence`

| value | rows | % of rows |
|---|---|---|
| n | 1,047,153 | 83.92 |
| l | 116,720 | 9.35 |
| h | 83,978 | 6.73 |

`version`

| value | rows | % of rows |
|---|---|---|
| 2 | 1,247,851 | 100 |

`daynight`

| value | rows | % of rows |
|---|---|---|
| D | 790,201 | 63.32 |
| N | 457,650 | 36.68 |

`type`

| value | rows | % of rows |
|---|---|---|
| 0 | 1,236,288 | 99.07 |
| 2 | 10,691 | 0.86 |
| 3 | 872 | 0.07 |

### Checks that prepare the quality rules

| check | rows | share |
|---|---|---|
| R1 · same key twice (satellite, date, time, place) | 3 | 0.00 % |
| R2 · outside the Australia rectangle | 0 | 0.00 % |
| R4 · time that is not a real HHMM | 0 | 0.00 % |
| R7 · fire power below 0 | 0 | 0.00 % |
| R7 · temperature I-4 above 367 K | 0 | 0.00 % |
| R7 · temperature I-5 at 0 K (not physical) | 0 | 0.00 % |
| flag · temperature I-4 below 208 K | 752 | 0.06 % |
| flag · temperature I-4 exactly 367 K (sensor ceiling) | 98,550 | 7.90 % |
| flag · fire power exactly 0 (not computed) | 279 | 0.02 % |
| flag · low confidence | 116,720 | 9.35 % |

Length of the text in `acq_time`: 1,247,851 rows with 4 characters.

### Where the rows are

| place | rows | lat min | lat max | lon min | lon max |
|---|---|---|---|---|---|
| 1 inside the rectangle (mainland, Tasmania, Torres Strait) | 1,247,851 | -43.542 | -9.962 | 113.562 | 153.541 |

### Rows per month

| period | rows |
|---|---|
| 2025-01 | 73,175 |
| 2025-02 | 36,504 |
| 2025-03 | 30,935 |
| 2025-04 | 53,246 |
| 2025-05 | 121,663 |
| 2025-06 | 92,703 |
| 2025-07 | 90,818 |
| 2025-08 | 120,976 |
| 2025-09 | 111,219 |
| 2025-10 | 312,788 |
| 2025-11 | 129,981 |
| 2025-12 | 73,843 |

## std_2024 · `viirs-jpss1_2024_Australia.csv`

- Rows: **1,059,409** (the manifest says 1,059,409). Columns: **15**. Size: 87,165,772 bytes.
- Dates: from 2024-01-01 to 2024-12-31. NASA file date: 2025-06-24 20:22:30 UTC.

### Columns

| column | empty | distinct values | not a number | minimum | maximum |
|---|---|---|---|---|---|
| latitude | 0 | 774,082 | 0 | -43.563 | -9.376 |
| longitude | 0 | 779,376 | 0 | 113.694 | 153.571 |
| bright_ti4 | 0 | 6,465 | 0 | 207.93 | 367 |
| scan | 0 | 49 | 0 | 0.32 | 0.8 |
| track | 0 | 43 | 0 | 0.36 | 0.78 |
| acq_date | 0 | 364 | - | 2024-01-01 | 2024-12-31 |
| acq_time | 0 | 561 | - | 0233 | 1828 |
| satellite | 0 | 1 | - | N20 | N20 |
| instrument | 0 | 1 | - | VIIRS | VIIRS |
| confidence | 0 | 3 | - | h | n |
| version | 0 | 1 | - | 2 | 2 |
| bright_ti5 | 0 | 10,758 | 0 | 0 | 381.16 |
| frp | 0 | 14,105 | 0 | 0 | 1,318.69 |
| daynight | 0 | 2 | - | D | N |
| type | 0 | 3 | - | 0 | 3 |

### Codes

`satellite`

| value | rows | % of rows |
|---|---|---|
| N20 | 1,059,409 | 100 |

`instrument`

| value | rows | % of rows |
|---|---|---|
| VIIRS | 1,059,409 | 100 |

`confidence`

| value | rows | % of rows |
|---|---|---|
| n | 889,015 | 83.92 |
| l | 100,454 | 9.48 |
| h | 69,940 | 6.6 |

`version`

| value | rows | % of rows |
|---|---|---|
| 2 | 1,059,409 | 100 |

`daynight`

| value | rows | % of rows |
|---|---|---|
| D | 694,304 | 65.54 |
| N | 365,105 | 34.46 |

`type`

| value | rows | % of rows |
|---|---|---|
| 0 | 1,047,780 | 98.9 |
| 2 | 10,765 | 1.02 |
| 3 | 864 | 0.08 |

### Checks that prepare the quality rules

| check | rows | share |
|---|---|---|
| R1 · same key twice (satellite, date, time, place) | 0 | 0.00 % |
| R2 · outside the Australia rectangle | 0 | 0.00 % |
| R4 · time that is not a real HHMM | 0 | 0.00 % |
| R7 · fire power below 0 | 0 | 0.00 % |
| R7 · temperature I-4 above 367 K | 0 | 0.00 % |
| R7 · temperature I-5 at 0 K (not physical) | 78 | 0.01 % |
| flag · temperature I-4 below 208 K | 600 | 0.06 % |
| flag · temperature I-4 exactly 367 K (sensor ceiling) | 79,167 | 7.47 % |
| flag · fire power exactly 0 (not computed) | 226 | 0.02 % |
| flag · low confidence | 100,454 | 9.48 % |

Length of the text in `acq_time`: 1,059,409 rows with 4 characters.

### Where the rows are

| place | rows | lat min | lat max | lon min | lon max |
|---|---|---|---|---|---|
| 1 inside the rectangle (mainland, Tasmania, Torres Strait) | 1,059,409 | -43.563 | -9.376 | 113.694 | 153.571 |

### Rows per month

| period | rows |
|---|---|
| 2024-01 | 40,674 |
| 2024-02 | 14,157 |
| 2024-03 | 20,448 |
| 2024-04 | 93,905 |
| 2024-05 | 98,739 |
| 2024-06 | 71,384 |
| 2024-07 | 83,018 |
| 2024-08 | 76,253 |
| 2024-09 | 103,689 |
| 2024-10 | 199,546 |
| 2024-11 | 197,379 |
| 2024-12 | 60,217 |

## std_2023 · `viirs-jpss1_2023_Australia.csv`

- Rows: **1,782,338** (the manifest says 1,782,338). Columns: **15**. Size: 146,585,463 bytes.
- Dates: from 2023-01-01 to 2023-12-31. NASA file date: 2025-06-24 20:15:44 UTC.

### Columns

| column | empty | distinct values | not a number | minimum | maximum |
|---|---|---|---|---|---|
| latitude | 0 | 1,093,382 | 0 | -43.491 | -9.263 |
| longitude | 0 | 1,113,403 | 0 | 113.666 | 153.619 |
| bright_ti4 | 0 | 6,618 | 0 | 207.93 | 367 |
| scan | 0 | 49 | 0 | 0.32 | 0.8 |
| track | 0 | 43 | 0 | 0.36 | 0.78 |
| acq_date | 0 | 360 | - | 2023-01-01 | 2023-12-31 |
| acq_time | 0 | 555 | - | 0230 | 1828 |
| satellite | 0 | 1 | - | N20 | N20 |
| instrument | 0 | 1 | - | VIIRS | VIIRS |
| confidence | 0 | 3 | - | h | n |
| version | 0 | 1 | - | 2 | 2 |
| bright_ti5 | 0 | 12,351 | 0 | 232.93 | 380.65 |
| frp | 0 | 18,486 | 0 | 0 | 1,772.88 |
| daynight | 0 | 2 | - | D | N |
| type | 0 | 3 | - | 0 | 3 |

### Codes

`satellite`

| value | rows | % of rows |
|---|---|---|
| N20 | 1,782,338 | 100 |

`instrument`

| value | rows | % of rows |
|---|---|---|
| VIIRS | 1,782,338 | 100 |

`confidence`

| value | rows | % of rows |
|---|---|---|
| n | 1,451,832 | 81.46 |
| l | 190,632 | 10.7 |
| h | 139,874 | 7.85 |

`version`

| value | rows | % of rows |
|---|---|---|
| 2 | 1,782,338 | 100 |

`daynight`

| value | rows | % of rows |
|---|---|---|
| D | 1,078,601 | 60.52 |
| N | 703,737 | 39.48 |

`type`

| value | rows | % of rows |
|---|---|---|
| 0 | 1,767,770 | 99.18 |
| 2 | 13,561 | 0.76 |
| 3 | 1,007 | 0.06 |

### Checks that prepare the quality rules

| check | rows | share |
|---|---|---|
| R1 · same key twice (satellite, date, time, place) | 1 | 0.00 % |
| R2 · outside the Australia rectangle | 0 | 0.00 % |
| R4 · time that is not a real HHMM | 0 | 0.00 % |
| R7 · fire power below 0 | 0 | 0.00 % |
| R7 · temperature I-4 above 367 K | 0 | 0.00 % |
| R7 · temperature I-5 at 0 K (not physical) | 0 | 0.00 % |
| flag · temperature I-4 below 208 K | 918 | 0.05 % |
| flag · temperature I-4 exactly 367 K (sensor ceiling) | 168,467 | 9.45 % |
| flag · fire power exactly 0 (not computed) | 337 | 0.02 % |
| flag · low confidence | 190,632 | 10.70 % |

Length of the text in `acq_time`: 1,782,338 rows with 4 characters.

### Where the rows are

| place | rows | lat min | lat max | lon min | lon max |
|---|---|---|---|---|---|
| 1 inside the rectangle (mainland, Tasmania, Torres Strait) | 1,782,338 | -43.491 | -9.263 | 113.666 | 153.619 |

### Rows per month

| period | rows |
|---|---|
| 2023-01 | 11,152 |
| 2023-02 | 17,145 |
| 2023-03 | 58,400 |
| 2023-04 | 81,459 |
| 2023-05 | 172,736 |
| 2023-06 | 76,862 |
| 2023-07 | 56,421 |
| 2023-08 | 95,649 |
| 2023-09 | 221,948 |
| 2023-10 | 552,492 |
| 2023-11 | 243,721 |
| 2023-12 | 194,353 |

## corr_2025_SIMULATED · `SIMULATED_correction_2025_type.csv`

- Rows: **584** (the manifest says 584). Columns: **15**. Size: 48,128 bytes.
- Dates: from 2025-01-01 to 2025-12-28. NASA file date: None UTC.

### Columns

| column | empty | distinct values | not a number | minimum | maximum |
|---|---|---|---|---|---|
| latitude | 0 | 551 | 0 | -41.133 | -12.52 |
| longitude | 0 | 537 | 0 | 114.987 | 151.288 |
| bright_ti4 | 0 | 511 | 0 | 295 | 367 |
| scan | 0 | 49 | 0 | 0.32 | 0.8 |
| track | 0 | 43 | 0 | 0.36 | 0.78 |
| acq_date | 0 | 269 | - | 2025-01-01 | 2025-12-28 |
| acq_time | 0 | 202 | - | 0238 | 1826 |
| satellite | 0 | 1 | - | N20 | N20 |
| instrument | 0 | 1 | - | VIIRS | VIIRS |
| confidence | 0 | 3 | - | h | n |
| version | 0 | 1 | - | 2 | 2 |
| bright_ti5 | 0 | 512 | 0 | 271.03 | 316.35 |
| frp | 0 | 284 | 0 | 0.18 | 32.86 |
| daynight | 0 | 2 | - | D | N |
| type | 0 | 1 | - | 2 | 2 |

### Codes

`satellite`

| value | rows | % of rows |
|---|---|---|
| N20 | 584 | 100 |

`instrument`

| value | rows | % of rows |
|---|---|---|
| VIIRS | 584 | 100 |

`confidence`

| value | rows | % of rows |
|---|---|---|
| n | 559 | 95.72 |
| l | 19 | 3.25 |
| h | 6 | 1.03 |

`version`

| value | rows | % of rows |
|---|---|---|
| 2 | 584 | 100 |

`daynight`

| value | rows | % of rows |
|---|---|---|
| N | 524 | 89.73 |
| D | 60 | 10.27 |

`type`

| value | rows | % of rows |
|---|---|---|
| 2 | 584 | 100 |

### Checks that prepare the quality rules

| check | rows | share |
|---|---|---|
| R1 · same key twice (satellite, date, time, place) | 0 | 0.00 % |
| R2 · outside the Australia rectangle | 0 | 0.00 % |
| R4 · time that is not a real HHMM | 0 | 0.00 % |
| R7 · fire power below 0 | 0 | 0.00 % |
| R7 · temperature I-4 above 367 K | 0 | 0.00 % |
| R7 · temperature I-5 at 0 K (not physical) | 0 | 0.00 % |
| flag · temperature I-4 below 208 K | 0 | 0.00 % |
| flag · temperature I-4 exactly 367 K (sensor ceiling) | 6 | 1.03 % |
| flag · fire power exactly 0 (not computed) | 0 | 0.00 % |
| flag · low confidence | 19 | 3.25 % |

Length of the text in `acq_time`: 584 rows with 4 characters.

### Where the rows are

| place | rows | lat min | lat max | lon min | lon max |
|---|---|---|---|---|---|
| 1 inside the rectangle (mainland, Tasmania, Torres Strait) | 584 | -41.133 | -12.52 | 114.987 | 151.288 |

### Rows per month

| period | rows |
|---|---|
| 2025-01 | 70 |
| 2025-02 | 38 |
| 2025-03 | 54 |
| 2025-04 | 88 |
| 2025-05 | 42 |
| 2025-06 | 34 |
| 2025-07 | 36 |
| 2025-08 | 67 |
| 2025-09 | 58 |
| 2025-10 | 49 |
| 2025-11 | 29 |
| 2025-12 | 19 |

## All real files together

- Files: 4 (the simulated correction file is not counted). Rows: **4,136,747**.
- Dates: from 2023-01-01 to 2026-12-13. Times (UTC, HHMM): from 0058 to 1828.

### Files

| batch | file | rows (manifest) | megabytes |
|---|---|---|---|
| nrt_20261214T0042 | `J1_VIIRS_C2_Australia_NewZealand_7d__20261214T0042Z.csv` | 47,149 | 4.0 |
| std_2025 | `viirs-jpss1_2025_Australia.csv` | 1,247,851 | 102.7 |
| std_2024 | `viirs-jpss1_2024_Australia.csv` | 1,059,409 | 87.2 |
| std_2023 | `viirs-jpss1_2023_Australia.csv` | 1,782,338 | 146.6 |
| all real files |  | 4,136,747 | 340.4 |

One megabyte is 1,000,000 bytes here.

### Value ranges

| column | lowest value | highest value | median |
|---|---|---|---|
| latitude | -46.17 | -9.26 | -18.62 |
| longitude | 113.56 | 179.87 | 133.67 |
| bright_ti4 | 207.93 | 367.00 | 337.73 |
| scan | 0.32 | 0.80 | 0.44 |
| track | 0.36 | 0.78 | 0.46 |
| bright_ti5 | 0.00 | 381.22 | 299.35 |
| frp | 0.00 | 2,341.78 | 5.39 |

### Day or night

| value | rows | % of rows |
|---|---|---|
| D | 2,592,947 | 62.7 |
| N | 1,543,800 | 37.3 |

### Marks

| mark | rows |
|---|---|
| fire power exactly 0 (not computed) | 856 |
| temperature I-4 exactly 367 K (sensor ceiling) | 350,368 |
| temperature I-4 below 208 K (folded over) | 2,318 |
| 367 K or below 208 K, together | 352,686 |

These rows are counted in the raw files, before the quality rules and before any erasure.
The same marks counted in silver are in `outputs/governance/quality_report.txt`.

