# Runbook: how to run, check and repair the lakehouse

> Notes in English, short sentences. The install steps are in `livrables/Installation Guide By Med Salim & Nour Abed.pdf`.
> This page is for the days after the install: run again, look inside, repair.

## 1. The picture

```
  terminal 1                       terminal 2
  python scripts/start_storage.py  python scripts/golden_run.py --yes
  (stays open: the S3 storage)     (empties the lakehouse, then runs every step)

  data/landing/  --->  bronze  --->  silver  --->  gold  --->  scenarios (SQL on gold)
  raw CSV files        raw rows      clean rows    totals      CSV + charts
  + manifest           + 3 columns   7 rules       per month
                                     quarantine
  every step writes a proof file in outputs/
```

Two rules to remember:

1. **The storage must run first.** Every other command talks to it.
2. **The raw files are never changed.** A reset empties the tables, not `data/landing/`.

## 2. Start and stop

| I want to | Command | What I must see |
|---|---|---|
| Start the storage | `python scripts/start_storage.py` | The terminal stays busy. Leave it open |
| Check that all is ready | `python scripts/00_check_env.py` | `ENV OK` |
| Stop the storage | Press `Ctrl + C` in terminal 1 | The prompt comes back |

The storage answers this computer only (address 127.0.0.1). Its files are in `storage_data/`.

## 3. Rebuild everything with one command

```powershell
python scripts/golden_run.py --yes
```

- It empties the lakehouse. Then it runs 21 steps, one after the other.
- Each step has its own log file in `outputs/golden_run/`. The summary is `outputs/golden_run/summary.txt`.
- It stops at the first step that fails. The last line must be `GOLDEN RUN OK`.
- On our laptop it takes about 6 minutes. The seconds of each step are in the summary.

The 21 steps, in order:

| # | Step | What it proves |
|---|---|---|
| 1 | empty the lakehouse | We start from nothing |
| 2 | check the raw files | Each file has the fingerprint (SHA-256) written in the manifest |
| 3 | pipeline, all real batches | Bronze, silver and gold for the 4 real files |
| 4 | pipeline again | A second run writes nothing (idempotence) |
| 5 to 7 | check bronze, silver, gold | Counts balance between the layers |
| 8 | gold: one month alone | A recompute of one month replaces the file of that month only |
| 9 | demo 1 | Schema evolution: 16 to 18 columns |
| 10, 11 | simulated correction, demo 2 | MERGE of 584 rows, then audit by time travel |
| 12 | demo 4 | CHECK constraint and atomicity |
| 13 | demo 6 | Compaction and Z-order, measured |
| 14 | demo 3 | Erasure by key, VACUUM, register |
| 15, 16 | demo 5 | History of silver, then of bronze |
| 17 | six scenarios | SQL on gold, CSV and charts |
| 18 to 20 | catalog, quality report, lineage trace | The three governance outputs |
| 21 | lab: concurrent writes | Two writers on test tables: nothing is lost |

**The order of the demos matters.** Demo 3 runs VACUUM: it destroys old versions.
So it comes after demos 1, 2, 4 and 6. Demo 5 comes last: its history then shows everything.

## 4. Everyday commands

| I want to | Command |
|---|---|
| See the batches and their state | `python scripts/run_pipeline.py --list` |
| Process only what is new | `python scripts/run_pipeline.py` |
| Process one batch only | `python scripts/run_pipeline.py --batch std_2025` |
| List the tables | `python scripts/inspect_table.py --list` |
| Look at a table | `python scripts/inspect_table.py silver/detections --rows 5` |
| Read an old version (time travel) | `python scripts/inspect_table.py gold/type_monthly --version 37 --rows 5` |
| Filter the rows | `python scripts/inspect_table.py bronze/fire_detections --where "_batch_id = 'std_2025'"` |
| Run one scenario | `python scripts/05_run_scenarios.py --only S1` |
| Trace another gold number | `python scripts/09_trace_lineage.py --month 2024-10 --type 0` (saved apart, in `outputs/governance/lineage_trace_2024-10_type0.txt`) |
| Read the history of bronze | `python scripts/06_demo_5_history.py --table bronze/fire_detections` |
| Empty the lakehouse | `python scripts/reset_lakehouse.py` (it asks for a confirmation) |
| Check the raw files | `python scripts/01_download_data.py --verify` |

A demo that already ran says so and changes nothing. To see it run again, rebuild with the golden run.

## 5. A new file arrives

```
  NASA live file  --freeze-->  data/landing/nrt/...csv  -->  manifest (new line)  -->  run_pipeline.py
```

```powershell
python scripts/01_download_data.py --live     # saves a copy only if NASA's file changed
python scripts/run_pipeline.py                # processes the new batch only
```

- The new copy shares days with the first one. Silver then uses MERGE, not APPEND.
- **We did not test this case with two real copies.** On 14 Dec 2026 NASA's file had not changed at our second try.
- A new batch changes the numbers of the slides. Do it after the hand-in, or rebuild the documents (section 7).

## 6. When something goes wrong

| What I see | Likely cause | What to do |
|---|---|---|
| `Could not connect` or `connection refused` on port 8333 | The storage is not running | Start it in terminal 1: `python scripts/start_storage.py` |
| The storage does not start: the port is already used | Another program uses port 8333 | Change `S3_ENDPOINT` in `.env` to another port, start again. The fresh-clone test runs the whole project on port 8334 (`outputs/fresh_clone/fresh_clone_test.txt`) |
| `checksum differs from the manifest` | A raw file changed. NASA may have published it again | Download it again. If NASA really changed it: `python scripts/01_download_data.py --yearly --accept-new`. Your numbers will then differ from ours |
| `ENV NOT OK`, a version is wrong | The wrong Python is active | Activate `.venv`, then `pip install -r requirements.txt` |
| A demo says "already done" | It ran before. A demo runs once per rebuild | `python scripts/golden_run.py --yes` |
| A demo shows other version numbers than the documents | The demos ran in another order, or one of them ran twice | Rebuild with the golden run: it runs the demos in the right order |
| A file is "used by another process" | OneDrive is syncing the storage files | Pause the OneDrive sync during the run, then run again |
| The run is slow or the laptop swaps | Little free memory. The pipeline peaks near 3 GB | Close other programs. The limit of DuckDB is 4 GB (`src/lakehouse/storage.py`) |
| `.env` is missing | It is never in Git | `python scripts/make_env.py` writes a new one with random local keys |

Safe at any time: the golden run. It rebuilds every table and every proof from the raw files.

## 7. Test on a fresh copy, and with a second live file

```powershell
python tools/fresh_clone_test.py         # a second copy of the repository, rebuilt from zero (about 9 minutes)
python tools/compare_live_files.py       # NASA's current live file compared with ours: what would the MERGE do? Nothing is loaded
python tools/live_merge_test.py          # this second live file loaded by a real MERGE, in a clone made from GitHub (about 6 minutes)
```

- `compare_live_files.py` downloads about 4 MB from NASA and writes `outputs/live_check/compare_live_files.txt`. It needs common days: it works until about 20 Dec 2026, because NASA keeps 7 days. To repeat the comparison later, give it the path of the file in `data/live_check/`. Without a path, it later says that no day is common and keeps the old proof.
- `live_merge_test.py` uses the second live file of `data/live_check/`, which is in Git. So it also works after 20 Dec. **Stop the storage first** too. The copy is deleted at the end. It writes `outputs/live_check/live_merge_test.txt`.
- `fresh_clone_test.py` needs the last commit: it clones what Git holds, not your unsaved changes. **Stop the storage first** (Ctrl+C in terminal 1): the test refuses to start while port 8333 answers. It works in `.cache/fresh_clone/`, on port 8334, and deletes that folder at the end. It first deletes our committed proof files in the clone, so every file that it compares was written by the clone. Its report is `outputs/fresh_clone/fresh_clone_test.txt`: it lists every line that differs.

## 8. What lives where

| Folder | Content | In Git? |
|---|---|---|
| `data/landing/` | Raw files, manifest, simulated correction file | The small files yes. The 3 yearly files no (336 MB): the download script fetches them |
| `data/live_check/` | The second live file (15 Dec 2026). Only for the test of the MERGE: the pipeline does not load it | Yes |
| `data/requests/` | The simulated erasure request form | Yes |
| `storage_data/` | The files of the S3 storage: every Delta table | No. Rebuilt by the pipeline |
| `outputs/` | Proof files of every step | Yes |
| `.venv/`, `.cache/` | Python packages, temporary files | No |
| `.env` | Address and keys of the local storage | No, never |
