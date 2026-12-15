"""Step 7c - Governance: follow ONE number of a gold table back to the raw file it comes from.

    python scripts/09_trace_lineage.py                             default: type 2 detections of 2025-10
    python scripts/09_trace_lineage.py --month 2024-06 --type 0

The question of an auditor: "You publish this number. Where does it come from?"
The script answers with four steps, each one checked:
    1. gold    which write produced the number (lineage log + transaction log)
    2. silver  the rows behind the number, and the batch that brought each of them
    3. bronze  every one of these rows still has its raw row, in the batch it names
    4. files   the raw file of each batch still has the fingerprint (sha256) recorded when it was loaded

Output: outputs/governance/lineage_trace.txt for the default number (the slides read this file).
        Another month or type is saved apart: outputs/governance/lineage_trace_2024-06_type0.txt
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse import batches, bronze, meta, silver, storage  # noqa: E402
from lakehouse.config import settings  # noqa: E402
from lakehouse.demo_tools import error_text, history_entry, section, when  # noqa: E402
from lakehouse.proof import print_table, proof_file  # noqa: E402

GOLD_TABLE = "gold/type_monthly"


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--month", default="2025-10", help="month YYYY-MM (default 2025-10)")
    parser.add_argument("--type", default="2", help="detection type code: 0, 1, 2, 3 (default 2)")
    args = parser.parse_args()
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", args.month) or not re.fullmatch(r"\d", args.type):
        print("Give the month as YYYY-MM (for example 2024-06) and the type as one digit (0, 1, 2 or 3).")
        return 2
    year = int(args.month[:4])
    default = (args.month, args.type) == (parser.get_default("month"), parser.get_default("type"))
    name = "lineage_trace.txt" if default else f"lineage_trace_{args.month}_type{args.type}.txt"
    with proof_file(f"outputs/governance/{name}"):
        print("LINEAGE TRACE - where does one gold number come from?")
        con = storage.connect()
        storage.register(con, "gold_t", GOLD_TABLE)
        found = con.execute("SELECT type_label, sum(detections) FROM gold_t WHERE month = ? AND type_code = ? GROUP BY ALL",
                            [args.month, args.type]).fetchall()
        if not found:
            print(f"No row in {GOLD_TABLE} for month {args.month} and type {args.type}.")
            return 1
        label, gold_number = found[0]
        print(f"The number: {GOLD_TABLE}, month {args.month}, type {args.type} ({label}) = {gold_number:,} detections")

        section("1. Gold: which write produced this number?")
        lineage = meta.read("meta/lineage_log", f"WHERE target_table = '{GOLD_TABLE}' AND operation LIKE '%''{args.month}''%' "
                                                "ORDER BY target_version")
        if not lineage:
            print("The lineage log has no write for this month. The chain is broken.")
            return 1
        print_table(["batch or request", "read silver version", "wrote gold version", "operation", "rows", "at (UTC)"],
                    [(r["batch_id"], r["source_version"], r["target_version"], r["operation"], r["rows_written"],
                      f"{r['written_at']:%Y-%m-%d %H:%M:%S}") for r in lineage])
        last = lineage[-1]
        entry = history_entry(GOLD_TABLE, last["target_version"])
        print(f"The last write of this month is version {last['target_version']} of {GOLD_TABLE} "
              f"(the table is now at version {storage.table_version(GOLD_TABLE)}).")
        print(f"The transaction log of the table says the same thing, by itself: {entry.get('operation')} "
              f"{json.dumps(entry.get('operationParameters', {}), sort_keys=True)}, batch_id = {entry.get('batch_id')}, at {when(entry)}")
        log_agrees = entry.get("batch_id") == last["batch_id"] and args.month in json.dumps(entry.get("operationParameters", {}))
        print(f"lineage log and transaction log agree: {log_agrees}")

        section("2. Silver: the rows behind the number")
        storage.register(con, "silver_t", silver.TABLE, files_where=f"acq_year = {year}")
        where = "month = ? AND detection_type = ?"
        silver_number = con.execute(f"SELECT count(*) FROM silver_t WHERE {where}", [args.month, args.type]).fetchall()[0][0]
        print(f"rows in {silver.TABLE} now, for this month and this type: {silver_number:,}")
        print(f"gold number = silver count: {silver_number == gold_number}")
        by_batch = con.execute(f"SELECT _batch_id, _source_file, count(*) FROM silver_t WHERE {where} GROUP BY ALL ORDER BY 3 DESC",
                               [args.month, args.type]).fetchall()
        print_table(["batch that brought the rows", "raw file", "rows"], by_batch)
        try:
            storage.register(con, "silver_then", silver.TABLE, version=last["source_version"], files_where=f"acq_year = {year}")
            then = con.execute(f"SELECT count(*) FROM silver_then WHERE {where}", [args.month, args.type]).fetchall()[0][0]
            print(f"Replay by time travel: silver at version {last['source_version']} (the version that gold read) gives {then:,} rows.")
        except Exception as error:  # the old version was removed by VACUUM (demo 3)
            print(f"Replay by time travel: silver version {last['source_version']} cannot be read any more.")
            print(f"   {error_text(error, 150)}")
            print("   This is expected after the erasure demo: VACUUM removed the old files of silver for good.")
            print("   The lineage log still says WHICH version produced the number. It cannot be replayed. This is the")
            print("   price of a real erasure, and we say it.")

        section("3. Bronze: does every silver row still have its raw row?")
        batch_ids = [b for b, _, _ in by_batch]
        in_list = ", ".join(f"'{b}'" for b in batch_ids)
        storage.register(con, "bronze_t", bronze.TABLE, files_where=f"_batch_id IN ({in_list})")
        matched = con.execute(f"""
            SELECT s._batch_id, count(*) AS silver_rows, count(b.latitude) AS with_raw_row
            FROM (SELECT * FROM silver_t WHERE {where}) AS s
            LEFT JOIN (SELECT DISTINCT _batch_id, satellite, acq_date, lpad(acq_time, 4, '0') AS acq_time, latitude, longitude
                       FROM bronze_t WHERE strftime(acq_date, '%Y-%m') = ?) AS b
              ON  b._batch_id = s._batch_id AND b.satellite = s.satellite AND b.acq_date = s.acq_date
              AND b.acq_time = s.acq_time AND b.latitude = s.latitude AND b.longitude = s.longitude
            GROUP BY ALL ORDER BY 2 DESC""", [args.month, args.type, args.month]).fetchall()
        print_table(["batch", "silver rows", "found in bronze, same batch, date, time and place"], matched)
        rows_matched = all(a == b for _, a, b in matched)
        print(f"every silver row has its raw row in bronze: {rows_matched}")
        steps = meta.read("meta/lineage_log", f"WHERE batch_id IN ({in_list}) AND target_table IN ('{silver.TABLE}', '{bronze.TABLE}') "
                                              "ORDER BY written_at")
        print_table(["batch", "read", "version", "wrote", "version", "operation", "rows"],
                    [(r["batch_id"], r["source_table"], r["source_version"], r["target_table"], r["target_version"], r["operation"],
                      r["rows_written"]) for r in steps], max_width=48)
        chain_complete = all(any(r["batch_id"] == b and r["target_table"] == t for r in steps)
                             for b in batch_ids for t in (bronze.TABLE, silver.TABLE))
        print(f"the lineage log has both steps (file -> bronze, bronze -> silver) for every batch: {chain_complete}")

        section("4. Raw files: are they still the files that were loaded?")
        landing = settings().landing_dir
        manifest = {e["batch_id"]: e for e in batches.load_manifest(landing)}
        loaded = {r["batch_id"]: r for r in meta.read("meta/batch_tracking", f"WHERE layer = 'bronze' AND batch_id IN ({in_list})")}
        file_rows, files_ok = [], True
        for b in batch_ids:
            entry, track = manifest.get(b, {}), loaded.get(b, {})
            path = batches.landing_file(landing, entry) if entry else None
            today = sha256_of(path) if path and path.is_file() else None
            same = today is not None and today == track.get("sha256")
            files_ok = files_ok and same
            file_rows.append((b, entry.get("real_or_simulated", "?"), entry.get("file", "?"), (track.get("sha256") or "?")[:16] + "...",
                              (today or "file not found")[:16] + "...", same))
        print_table(["batch", "real or simulated", "file in data/landing", "sha256 when loaded", "sha256 today", "same"], file_rows,
                    max_width=52)
        for b in batch_ids:
            entry = manifest.get(b, {})
            origin = entry.get("url") or entry.get("note") or "no origin recorded"
            print(f"- {b}: {origin}")

        ok = silver_number == gold_number and rows_matched and chain_complete and files_ok and log_agrees
        section("Result")
        print(f"gold number {gold_number:,} = silver rows {silver_number:,} = raw rows found in bronze, raw files unchanged: {ok}")
        print("\nLINEAGE TRACE OK" if ok else "\nLINEAGE TRACE NOT OK")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
