"""Build the SIMULATED correction batch used by demo 2. It is announced as simulated everywhere.

    python scripts/make_correction_batch.py

A real event inspired it: in May 2025 NASA fixed a bug of the column `type` and rebuilt its files.
We simulate a small correction of the same kind, for the year 2025:

  1. a "static heat source" place is a map square of 0.01 degree (about 1 km) where NASA itself
     labels 10 detections or more as type 2 (other static land source) in 2025;
  2. the 2025 detections that NASA labels type 0 (presumed vegetation fire) INSIDE these squares
     get type 2 in the correction file.

Only the column `type` changes. The key (satellite, date, time, place) and every measure keep
NASA's own text, so the correction finds its row in silver by MERGE.

Output: data/landing/corrections/SIMULATED_correction_2025_type.csv  (+ one entry in the manifest)
"""
from __future__ import annotations

import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import duckdb  # noqa: E402

from lakehouse import batches as B  # noqa: E402
from lakehouse.config import settings  # noqa: E402
from lakehouse.proof import print_table, proof_file  # noqa: E402

YEAR = 2025
FILE_NAME = f"SIMULATED_correction_{YEAR}_type.csv"
SQUARE_DECIMALS = 2      # a square of 0.01 degree
MIN_TYPE2_ROWS = 10      # NASA labels 10 rows or more as type 2 in the square


def main() -> int:
    landing = settings().landing_dir
    source = landing / "std" / f"viirs-jpss1_{YEAR}_Australia.csv"
    if not source.exists():
        print(f"Missing file: {source}\nDownload it first:  python scripts/01_download_data.py --yearly")
        return 1
    target = landing / "corrections" / FILE_NAME
    target.parent.mkdir(parents=True, exist_ok=True)

    with proof_file("outputs/demos/demo_2_correction_file.txt"):
        con = duckdb.connect()
        con.execute(f"CREATE VIEW raw AS SELECT * FROM read_csv('{source.as_posix()}', header=true, all_varchar=true)").fetchall()
        con.execute(f"""
            CREATE TABLE squares AS
            SELECT round(latitude::DOUBLE, {SQUARE_DECIMALS}) AS sq_lat, round(longitude::DOUBLE, {SQUARE_DECIMALS}) AS sq_lon,
                   count(*) AS type2_rows
            FROM raw WHERE "type" = '2'
            GROUP BY 1, 2 HAVING count(*) >= {MIN_TYPE2_ROWS}""").fetchall()
        columns = [r[0] for r in con.execute("DESCRIBE raw").fetchall()]
        select = ", ".join(f"'2' AS \"{c}\"" if c == "type" else f'r."{c}"' for c in columns)
        con.execute(f"""
            CREATE TABLE correction AS
            SELECT {select}
            FROM raw AS r
            JOIN squares AS q ON round(r.latitude::DOUBLE, {SQUARE_DECIMALS}) = q.sq_lat
                             AND round(r.longitude::DOUBLE, {SQUARE_DECIMALS}) = q.sq_lon
            WHERE r."type" = '0'
            ORDER BY r.acq_date, r.acq_time, r.latitude, r.longitude""").fetchall()
        con.execute(f"COPY correction TO '{target.as_posix()}' (HEADER, DELIMITER ',')").fetchall()

        n_squares, n_rows = con.execute("SELECT (SELECT count(*) FROM squares), (SELECT count(*) FROM correction)").fetchall()[0]
        print("SIMULATED correction batch (announced): some 2025 detections change from type 0 to type 2.")
        print(f"  source file            {source.name}")
        print(f"  static heat squares    {n_squares} squares of 0.01 degree with {MIN_TYPE2_ROWS} type-2 rows or more")
        print(f"  rows in the correction {n_rows:,} (type 0 in NASA's file, type 2 in ours)")
        print("\nThe 5 squares with the most corrected rows:")
        print_table(["square lat", "square lon", "type-2 rows (NASA)", "rows we correct"], con.execute(f"""
            SELECT q.sq_lat, q.sq_lon, q.type2_rows, count(*)
            FROM correction AS c JOIN squares AS q
              ON round(c.latitude::DOUBLE, {SQUARE_DECIMALS}) = q.sq_lat AND round(c.longitude::DOUBLE, {SQUARE_DECIMALS}) = q.sq_lon
            GROUP BY ALL ORDER BY 4 DESC, 1, 2 LIMIT 5""").fetchall())
        print("\nCorrected rows per month:")
        print_table(["month", "rows"], con.execute(
            "SELECT substr(acq_date, 1, 7), count(*) FROM correction GROUP BY 1 ORDER BY 1").fetchall())

        data = target.read_bytes()
        checksum = hashlib.sha256(data).hexdigest()
        batch = B.batch_from_file_name(FILE_NAME)
        entries = B.load_manifest(landing)
        old = next((e for e in entries if e["batch_id"] == batch.batch_id), None)
        entry = {
            "load_order": old["load_order"] if old else B.next_load_order(entries),
            "batch_id": batch.batch_id,
            "kind": batch.kind,
            "file": FILE_NAME,
            "url": None,
            "bytes": len(data),
            "sha256": checksum,
            "rows": n_rows,
            "n_columns": len(columns),
            "columns": columns,
            "nasa_last_modified_utc": None,
            "downloaded_at_utc": old["downloaded_at_utc"] if old and old["sha256"] == checksum
            else f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}",
            "real_or_simulated": "SIMULATED",
            "note": f"Built by scripts/make_correction_batch.py from {source.name}. Not a NASA file.",
        }
        if old and old["sha256"] != checksum:
            print("\nWARNING: the correction file changed since the last time. If it is already in bronze, reset first.")
        B.save_manifest(landing, [e for e in entries if e["batch_id"] != batch.batch_id] + [entry])
        print(f"\nwritten: data/landing/corrections/{FILE_NAME}  ({len(data):,} bytes, sha256 {checksum[:16]}...)")
        print(f"manifest: batch {batch.batch_id}, load order {entry['load_order']}, marked SIMULATED")
        print("next:  python scripts/06_demo_2_merge_audit.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
