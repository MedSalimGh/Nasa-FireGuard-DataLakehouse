"""Compare two live files of NASA: what would the MERGE do with the second one? Read only.

    python tools/compare_live_files.py                    download NASA's current live file (about 4 MB), then compare
    python tools/compare_live_files.py path/to/file.csv   compare a copy that is already on the disk

NASA rebuilds the live file every 60 minutes and keeps 7 days. So a second live file holds days that silver has
already, and the pipeline uses MERGE on detection_id. This works only if NASA keeps the time and the place of a
detection from one file to the next, because the ID is made from them. If not, the same detection gets a second ID
and silver holds it twice. This tool measures it before any table is touched.

It uses the code of the pipeline: same reading, same rules, same ID, same row hash. It works in memory: no table is
read or written, so the storage does not need to run. The download goes to .cache/live_check/ (not in Git), outside
the landing zone: the pipeline does not see it.

The file of 15 Dec 2026 is in Git, in data/live_check/. So this comparison can be repeated after NASA has removed
these days: give the path of that file.
"""
from __future__ import annotations

import importlib
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse import batches as B, bronze, reference, rules, silver  # noqa: E402
from lakehouse.config import settings  # noqa: E402
from lakehouse.demo_tools import section  # noqa: E402
from lakehouse.proof import print_table, proof_file  # noqa: E402

PROOF = "outputs/live_check/compare_live_files.txt"
CACHE = ROOT / ".cache" / "live_check"


def download() -> Path:
    """NASA's current live file, under the name that the pipeline would give it."""
    sys.path.insert(0, str(ROOT / "scripts"))
    fetch = importlib.import_module("01_download_data")._fetch
    CACHE.mkdir(parents=True, exist_ok=True)
    temp = CACHE / "_download.part"
    facts = fetch(B.LIVE_URL, temp)
    target = CACHE / B.live_file_name(facts["nasa_last_modified"] or datetime.now(timezone.utc))
    temp.replace(target)
    return target


def prepare(con, path: Path, name: str) -> dict:
    """The steps of bronze and silver for one file, in memory. The valid rows go to the table 'name'."""
    batch = B.batch_from_file_name(path.name)
    table, file_columns, _ = bronze.read_raw_file(con, path, batch.batch_id)
    con.register("bronze_batch", table)
    columns = [f'"{c}"' if c in file_columns else f'CAST(NULL AS {kind}) AS "{c}"' for c, kind in bronze.RAW_TYPES.items()]
    con.execute(f"CREATE OR REPLACE TEMP VIEW b AS SELECT {', '.join(columns)}, _source_file, _ingested_at, _batch_id FROM bronze_batch").fetchall()
    con.execute("CREATE OR REPLACE TEMP TABLE stage AS " + rules.staging_sql(batch.period_start, batch.period_end)).fetchall()
    con.execute(f"CREATE OR REPLACE TEMP TABLE {name} AS " + silver.SILVER_SELECT).fetchall()
    total, rejected = con.execute("SELECT count(*), count(*) FILTER (WHERE failed_rules <> '') FROM stage").fetchall()[0]
    return {"file": path.name, "rows": total, "valid": total - rejected, "rejected": rejected, "sha256": bronze.sha256_of(path)[:16]}


def raw_lines(path: Path, start: str, end: str) -> list[str]:
    """The lines of a file between two moments, exactly as NASA wrote them: a check that uses no rule, no type and no ID."""
    header, *lines = path.read_text(encoding="utf-8").splitlines()
    day, time = header.split(",").index("acq_date"), header.split(",").index("acq_time")
    return sorted(ln for ln in lines if start <= f"{ln.split(',')[day]} {ln.split(',')[time].zfill(4)}" <= end)


def main() -> int:
    second = Path(sys.argv[1]) if len(sys.argv) > 1 else download()
    landing = settings().landing_dir
    older = [e for e in B.load_manifest(landing)
             if e["kind"] == "nrt" and e["batch_id"] < B.batch_from_file_name(second.name).batch_id]
    if not older:
        print("This file is not newer than our frozen copy: nothing to compare. NASA rebuilds it every 60 minutes.")
        return 1
    first = B.landing_file(landing, max(older, key=lambda e: e["batch_id"]))

    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'").fetchall()
    con.register("dim_sat", reference.DIM_SATELLITE)
    con.register("dim_type", reference.DIM_DETECTION_TYPE)
    files = [prepare(con, first, "a"), prepare(con, second, "n")]
    start, end = con.execute("""
        SELECT strftime(greatest((SELECT min(acq_ts_utc) FROM a), (SELECT min(acq_ts_utc) FROM n)), '%Y-%m-%d %H%M'),
               strftime(least((SELECT max(acq_ts_utc) FROM a), (SELECT max(acq_ts_utc) FROM n)), '%Y-%m-%d %H%M')""").fetchall()[0]
    if start > end:
        print("The two files share no time: the first one is too old (NASA keeps 7 days). The saved proof is not changed.")
        return 1

    # both = every ID of the two files; in_window = the moment is covered by both files
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE both_files AS
        SELECT coalesce(a.acq_date, n.acq_date) AS day, a.detection_id AS id_a, n.detection_id AS id_n,
               a.row_hash <> n.row_hash AS changed,
               strftime(coalesce(a.acq_ts_utc, n.acq_ts_utc), '%Y-%m-%d %H%M') BETWEEN '{start}' AND '{end}' AS in_window
        FROM a FULL JOIN n USING (detection_id)""").fetchall()
    counts = """count(id_a), count(id_n), count(*) FILTER (WHERE id_a IS NOT NULL AND id_n IS NOT NULL), count(*) FILTER (WHERE changed),
                count(*) FILTER (WHERE id_n IS NULL), count(*) FILTER (WHERE id_a IS NULL)"""
    per_day = con.execute(f"SELECT CAST(day AS VARCHAR), {counts} FROM both_files GROUP BY day ORDER BY day").fetchall()
    in_first, in_second, common, changed, only_first, only_second = con.execute(
        f"SELECT {counts} FROM both_files WHERE in_window").fetchall()[0]
    inserted, updated, unchanged = con.execute("""
        SELECT count(*) FILTER (WHERE id_a IS NULL), count(*) FILTER (WHERE changed), count(*) FILTER (WHERE NOT changed)
        FROM both_files WHERE id_n IS NOT NULL""").fetchall()[0]
    lines_a, lines_n = raw_lines(first, start, end), raw_lines(second, start, end)
    balanced = inserted + updated + unchanged + files[1]["rejected"] == files[1]["rows"]
    stable = only_first == 0 and only_second == 0

    with proof_file(PROOF):
        print("# read only: two CSV files compared in memory. No table was touched. The second file is NOT loaded.")
        section("1. The two live files (the name holds NASA's date)")
        print_table(list(files[0]), [tuple(f.values()) for f in files])
        section("2. Day by day: the IDs of the valid rows")
        print_table(["day", "first file", "second file", "same ID", "values changed", "only first", "only second"], per_day)
        section("3. What the MERGE would do with the second file (a forecast)")
        print(f"inserted {inserted:,} | updated {updated:,} | unchanged {unchanged:,} | rejected by the rules {files[1]['rejected']:,}")
        print(f"balance: the four numbers add up to the {files[1]['rows']:,} rows of the file -> {'OK' if balanced else 'NOT OK'}")
        section("4. Does NASA keep the time and the place of a detection from one file to the next?")
        print(f"time covered by both files: {start} to {end} UTC, {sum(1 for d in per_day if d[1] and d[2])} days")
        print(f"detections in this time: {in_first:,} in the first file, {in_second:,} in the second file")
        print(f"same ID in both files: {common:,} | values changed: {changed:,} | only in one file: {only_first:,} + {only_second:,}")
        print(f"same lines of text, New Zealand included, without our code: {len(lines_a):,} and {len(lines_n):,} lines -> "
              f"{'IDENTICAL' if lines_a == lines_n else 'DIFFERENT'}")
        section("5. What this does not prove")
        print("- It is one pair of files. NASA can still change a detection in another week.")
        print("- The pipeline did not run on the second file. This is a forecast of the MERGE, not the MERGE.")
        print(f"\n{'IDS STABLE BETWEEN THE TWO LIVE FILES' if stable and balanced else 'NOT OK: read parts 3 and 4'}")
    return 0 if stable and balanced else 1


if __name__ == "__main__":
    raise SystemExit(main())
