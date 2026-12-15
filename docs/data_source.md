# Data source

> Notes in English. The French version is on slide 6 of the presentation.
> Every number below is read from `data/landing/_manifest.json`, the file that the download script writes.

## 1. Who publishes the data

| Fact | Value |
|---|---|
| Publisher | NASA, through FIRMS (Fire Information for Resource Management System). FIRMS is part of NASA's LANCE system |
| Product | VIIRS 375 m Active Fire. VIIRS is the instrument. 375 m is the size of one pixel under the satellite |
| Satellite | NOAA-20. NASA writes it `N20` in the data and `JPSS-1` / `J1` in the file names (its name before launch) |
| Area | Australia. The live file also covers New Zealand and Pacific islands: rule R2 removes those rows |
| Website | <https://firms.modaps.eosdis.nasa.gov/> |
| Access | Plain HTTPS download. No account, no key, no form |

One row is one **detection**: the centre of a hot pixel seen during one pass of the satellite.
A detection is not a fire. One fire gives many detections.

## 2. The files we use

| # | Batch | File | Real or simulated | Rows | Columns | Size (bytes) | NASA file date (UTC) | Period of the data |
|---|---|---|---|---:|---:|---:|---|---|
| 1 | `nrt_20261214T0042` | `J1_VIIRS_C2_Australia_NewZealand_7d__20261214T0042Z.csv` | real | 47,149 | 13 | 3,991,087 | 2026-12-14 00:42 | 6 to 13 Dec 2026 |
| 2 | `std_2025` | `viirs-jpss1_2025_Australia.csv` | real | 1,247,851 | 15 | 102,666,971 | 2026-10-10 13:25 | year 2025 |
| 3 | `std_2024` | `viirs-jpss1_2024_Australia.csv` | real | 1,059,409 | 15 | 87,165,772 | 2025-06-24 20:22 | year 2024 |
| 4 | `std_2023` | `viirs-jpss1_2023_Australia.csv` | real | 1,782,338 | 15 | 146,585,463 | 2025-06-24 20:15 | year 2023 |
| 5 | `corr_2025_SIMULATED` | `SIMULATED_correction_2025_type.csv` | **SIMULATED** | 584 | 15 | 48,128 | none: we built it | 584 rows of 2025 |

Real data in total: **4,136,747 rows, 340,409,293 bytes (340 MB) of CSV**.

The manifest also keeps the SHA-256 checksum of each file (its fingerprint).
`python scripts/01_download_data.py --verify` computes the checksums again and compares them.

### Addresses

- Live file (last 7 days). NASA's FAQ says these files are updated every 60 minutes. On 14 Dec 2026 we saw no change between 00:42 and about 01:50 UTC:
  `https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/J1_VIIRS_C2_Australia_NewZealand_7d.csv`
- Checked yearly file, one per country and per year (replace the year):
  `https://firms.modaps.eosdis.nasa.gov/data/country/viirs-jpss1/2025/viirs-jpss1_2025_Australia.csv`

### Why we "freeze" the live file

NASA keeps only the last 7 days in the live file and replaces the file at every update.
The file we downloaded on 14 Dec 2026 no longer exists at NASA a week later.
So we save our own copy. Its name holds NASA's date. The copy is committed in Git (4 MB): a fresh clone gives the same numbers.
The yearly files are too big for Git (87 to 147 MB). The download script fetches them again and checks their checksums.

### Note: the second live file, for one test only

`data/live_check/` holds NASA's live file of 15 Dec 2026, 16:42 UTC (39,698 rows, 3,358,562 bytes, committed in Git).

- **What it is for:** one test, the real MERGE of a second live file (`python tools/live_merge_test.py`, proof in `outputs/live_check/live_merge_test.txt`).
- **Why we keep it:** the test needs days that are in both live files. Our first file ends on 13 December and NASA keeps 7 days. After about 20 December a new download shares no day with it.
- **What it does not change:** this folder is not the landing zone, and the file is not in the manifest. The pipeline does not load it, so the numbers above do not count it.
- **Fingerprint (SHA-256):** `dfb2c8a63c0a2ff1636bd7d662fda3693b828df4748e154d4fb8d053cddbeca2`

## 3. Two kinds of data, two file shapes

| | Live data (NRT = near real time) | Checked data (standard) |
|---|---|---|
| When | Within about 3 hours of the satellite pass | 2 to 3 months later |
| Column `version` | `2.0NRT` | `2` |
| Columns | 13 | 15: `instrument` and `type` are added |
| Column `confidence` | `low`, `nominal`, `high` | `l`, `n`, `h` |
| Column `type` | absent: the detection is not classified yet | 0, 2 or 3 in our files |

This difference is real. It is the schema change of the project (demo 1).
Proof: `outputs/profiling/schema_diff.md`.

## 4. Rules of use (licence)

What we read on NASA's pages on 13 Dec 2026 (the links are below):

- NASA shares this data in a full and open way.
- Unless a restriction is marked, NASA data carries no restriction of use (NASA names the licence CC0). We saw no restriction mark on these files.
- NASA asks users to credit the source.
- The data is given "as is".
- The checked data replaces the live data after 2 to 3 months. So a study of past years must use the checked files, as we do.

**Our credit line (our own words):**

> Data: NASA FIRMS (Fire Information for Resource Management System), product VIIRS 375 m Active Fire, satellite NOAA-20. https://firms.modaps.eosdis.nasa.gov/

**Credit used on the slides, the end card and the README (French, our own words):**

> Merci à la NASA pour les données de FIRMS (Fire Information for Resource Management System), un service du système LANCE de la NASA. Les données sont fournies « en l'état ».

NASA gives its own English credit sentence and its disclaimer on the LANCE page (section "Acknowledgements & Citation").
On 14 Dec 2026 the site `www.earthdata.nasa.gov` refused automated reading (HTTP error 403), from three different tools.
We did not work around the refusal. So our credit follows NASA's request in our own words. To use NASA's exact sentence, open the page in a browser and copy it:
<https://www.earthdata.nasa.gov/data/projects/lance>

We never publish the raw files as a new dataset. The repository holds one small frozen live file (4 MB), for reproducibility.

## 5. What this data cannot tell

- A missed fire is possible: the satellite covers the Earth every 12 hours; clouds, smoke and tree cover hide fires; small or cool fires are not seen.
- A detection gives the centre of a pixel, not the exact place of the fire. The pixel is 375 m wide under the satellite and wider at the edge of the image.
- The number of detections depends on the size of the pixel and on the number of passes. It is not a burned area.
- Live positions can differ a little from checked positions (NASA: usually under 100 m).

## 6. Links

- NASA FIRMS: <https://firms.modaps.eosdis.nasa.gov/>
- Credit line and disclaimer (LANCE): <https://www.earthdata.nasa.gov/data/projects/lance>
- NASA data-use guidance: <https://www.earthdata.nasa.gov/engage/open-data-services-software-policies/data-use-guidance>
- FIRMS questions and answers (FAQ): <https://www.earthdata.nasa.gov/data/tools/firms/faq>
- The case-study organisation, DEA Hotspots (Geoscience Australia): <https://hotspots.dea.ga.gov.au/>
