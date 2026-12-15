"""Demo 2 - A correction batch goes through the pipeline by MERGE, then we audit it with time travel.

    python scripts/make_correction_batch.py      (once: it builds the SIMULATED correction file)
    python scripts/06_demo_2_merge_audit.py

What it shows:
  1. the correction file (simulated, and announced as simulated)
  2. the batch crosses landing -> bronze -> silver (MERGE) -> gold
  3. the MERGE metrics: rows updated, inserted, copied
  4. one indicator BEFORE and AFTER the correction, read from two versions of a gold table (time travel)
  5. the audit trail: who changed these rows, and when
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse import batches as B  # noqa: E402
from lakehouse import bronze, meta, pipeline, silver, storage  # noqa: E402
from lakehouse.config import settings  # noqa: E402
from lakehouse.demo_tools import history_entry, lineage_versions, section, short, when  # noqa: E402
from lakehouse.proof import print_table, proof_file  # noqa: E402

INDICATOR = "gold/type_monthly"


def main() -> int:
    landing = settings().landing_dir
    entry = next((e for e in B.load_manifest(landing) if e["kind"] == "correction"), None)
    if entry is None or not B.landing_file(landing, entry).exists():
        print("No correction file yet. Build it first:  python scripts/make_correction_batch.py")
        return 1
    batch_id = entry["batch_id"]
    year = batch_id.split("_")[1]

    with proof_file("outputs/demos/demo_2_merge_audit.txt"):
        print("DEMO 2 - CORRECTION BY MERGE, THEN AUDIT WITH TIME TRAVEL")

        section("1. The correction batch (SIMULATED and announced)")
        print(f"file      data/landing/corrections/{entry['file']}")
        print(f"batch id  {batch_id}   |   rows {entry['rows']:,}   |   marked in the manifest: {entry['real_or_simulated']}")
        print(f"content   {entry['rows']:,} detections of {year}: NASA's file says type 0 (presumed vegetation fire),")
        print("          the correction says type 2 (other static land source). Only the column 'type' changes.")
        print("model     in May 2025 NASA really fixed a bug of this column and rebuilt its files (FIRMS user guide).")

        section("2. The batch crosses the pipeline: landing -> bronze -> silver (MERGE) -> gold")
        if batch_id in meta.done_batches("gold"):
            print("Already processed in an earlier run. The versions below come from the lineage log.")
        else:
            pending = [e for e in bronze.pending_entries(include_corrections=True) if e["batch_id"] == batch_id]
            if pending:
                result = pipeline.process_batch(pending[0])
            else:  # the batch stopped between two layers in an earlier run
                run = meta.Run(batch_id)
                row = meta.done_batches("silver").get(batch_id)
                if row is None:
                    facts, _ = pipeline.silver_step(meta.done_batches("bronze")[batch_id], run)
                    months = facts["months"]
                else:
                    months = pipeline.months_of(row)
                gold_facts, _ = pipeline.gold_step(months, run)
                run.flush_lineage()
                result = {"ok": gold_facts["balanced"]}
            if not result["ok"]:
                print("The pipeline reported a problem. Stop.")
                return 1

        silver_before, silver_after = lineage_versions(batch_id, silver.TABLE)
        gold_before, gold_after = lineage_versions(batch_id, INDICATOR)

        section(f"3. MERGE metrics (transaction log of silver/detections, version {silver_after})")
        log = history_entry(silver.TABLE, silver_after)
        metrics = log.get("operationMetrics", {})
        print(f"operation  {log.get('operation')}   at {when(log)} UTC   batch {log.get('batch_id')}")
        print(f"predicate  {short(log.get('operationParameters', {}).get('mergePredicate', ''), 110)}")
        print_table(["metric", "value", "meaning"], [
            ("num_source_rows", metrics.get("num_source_rows"), "rows of the correction batch"),
            ("num_target_rows_updated", metrics.get("num_target_rows_updated"), "rows of silver replaced by the corrected row"),
            ("num_target_rows_inserted", metrics.get("num_target_rows_inserted"), "rows that silver did not know"),
            ("num_target_rows_copied", metrics.get("num_target_rows_copied"), "rows of the touched files, rewritten unchanged"),
            ("num_target_files_removed", metrics.get("num_target_files_removed"), "files replaced"),
            ("num_target_files_added", metrics.get("num_target_files_added"), "new files"),
            ("execution_time_ms", metrics.get("execution_time_ms"), "duration of the MERGE"),
        ])
        con = storage.connect()
        storage.register(con, "s", silver.TABLE)
        total, distinct, from_batch = con.execute(
            f"SELECT count(*), count(DISTINCT detection_id), count(*) FILTER (WHERE _batch_id = '{batch_id}') FROM s").fetchall()[0]
        print(f"silver now: {total:,} rows, {distinct:,} distinct detection_id (no double row: {total == distinct})")

        section(f"4. Audit: the indicator BEFORE (version {gold_before}) and AFTER (version {gold_after}) of {INDICATOR}")
        storage.register(con, "g_before", INDICATOR, gold_before)
        storage.register(con, "g_after", INDICATOR, gold_after)
        rows = con.execute(f"""
            WITH b AS (SELECT month, type_code, sum(detections) AS n FROM g_before WHERE acq_year = {year} GROUP BY ALL),
                 a AS (SELECT month, type_code, sum(detections) AS n FROM g_after  WHERE acq_year = {year} GROUP BY ALL)
            SELECT coalesce(a.month, b.month) AS month,
                   sum(b.n) FILTER (WHERE coalesce(a.type_code, b.type_code) = '0') AS veg_before,
                   sum(a.n) FILTER (WHERE coalesce(a.type_code, b.type_code) = '0') AS veg_after,
                   sum(b.n) FILTER (WHERE coalesce(a.type_code, b.type_code) = '2') AS static_before,
                   sum(a.n) FILTER (WHERE coalesce(a.type_code, b.type_code) = '2') AS static_after
            FROM a FULL JOIN b ON a.month = b.month AND a.type_code = b.type_code
            GROUP BY 1 ORDER BY 1""").fetchall()
        table = [(m, vb, va, va - vb, sb, sa, sa - sb) for m, vb, va, sb, sa in rows]
        totals = tuple(sum(r[i] for r in table) for i in range(1, 7))
        print_table(["month", "type 0 before", "type 0 after", "change", "type 2 before", "type 2 after", "change"],
                    table + [(f"TOTAL {year}", *totals)])
        print(f"Indicator 'vegetation-fire detections of {year}': {totals[0]:,} -> {totals[1]:,} ({totals[2]:+,}).")
        print(f"Detections of static land sources: {totals[3]:,} -> {totals[4]:,} ({totals[5]:+,}).")
        print(f"The sum of the two types does not move: {totals[0] + totals[3]:,} = {totals[1] + totals[4]:,} "
              f"-> {totals[0] + totals[3] == totals[1] + totals[4]}")
        print("Both numbers stay readable: a report made before the correction can be reproduced and explained.")

        section("5. Audit trail: who changed these rows?")
        print(f"silver rows that now carry _batch_id = '{batch_id}': {from_batch:,}")
        storage.register(con, "b", bronze.TABLE)
        print("bronze keeps what we received, in two partitions (nothing is overwritten):")
        print_table(["_batch_id", "rows", "type 0", "type 2"], con.execute(f"""
            SELECT b._batch_id, count(*), count(*) FILTER (WHERE b."type" = '0'), count(*) FILTER (WHERE b."type" = '2')
            FROM b JOIN (SELECT latitude, longitude, acq_date, acq_time FROM b WHERE _batch_id = '{batch_id}') AS c
              USING (latitude, longitude, acq_date, acq_time)
            WHERE b._batch_id IN ('std_{year}', '{batch_id}') GROUP BY 1 ORDER BY 1 DESC""").fetchall())
        print("lineage log of this batch:")
        print_table(["source", "version", "target", "version", "operation", "rows"], [
            (r["source_table"], r["source_version"], r["target_table"], r["target_version"], r["operation"], r["rows_written"])
            for r in meta.read("meta/lineage_log", f"WHERE batch_id = '{batch_id}' ORDER BY written_at, target_table, target_version")
            if not r["target_table"].startswith("gold/") or r["target_table"] == INDICATOR][:16], max_width=44)
        ok = metrics.get("num_target_rows_updated") == entry["rows"] and totals[2] == -entry["rows"] and total == distinct
        print(f"\nchecks: rows updated = rows of the correction ({metrics.get('num_target_rows_updated')} = {entry['rows']}), "
              f"indicator moved by the same number ({-totals[2]}), no double row -> {ok}")
        print("DEMO 2 OK" if ok else "DEMO 2 NOT OK")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
