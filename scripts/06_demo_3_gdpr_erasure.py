"""Demo 3 - Right to erasure (GDPR, article 17): delete in every layer, prove it, VACUUM, keep a register.

    python scripts/06_demo_3_gdpr_erasure.py

THE REQUEST IS SIMULATED, and we say so everywhere. Satellite data holds no person. But a detection on
private land can point to the owner of that land. So we simulate this request: "erase every detection
located on my land", for one small square of the map (about 5 km wide).

The square is written in one place only: the request form, data/requests/erasure_request_SIMULATED.json.
This script reads it. It never prints it and never writes it in a table or in a transaction log.

What it shows:
  1. where the rows of the request are: bronze, silver, quarantine, and the gold numbers built on them
  2. DELETE in every row-level table, then gold is recomputed for the months touched
  3. the rows are gone from the current version, but an OLD version still shows them (a DELETE is logical)
  4. VACUUM deletes the old files; the old version cannot be read any more (the delete is now physical)
  5. one row in the erasure register, with no coordinate and no erased value

Run it AFTER demos 1, 2, 4 and 6: VACUUM removes the time travel of the tables it cleans.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse import bronze, meta, pipeline, silver, storage  # noqa: E402
from lakehouse.demo_tools import count, error_text, history_entry, section  # noqa: E402
from lakehouse.proof import print_table, proof_file  # noqa: E402

# The simulated request form. In real life the form is kept by the data protection officer, outside the
# lakehouse and outside Git. Here it is a file of the repository, so that the demo can be replayed.
FORM = ROOT / "data" / "requests" / "erasure_request_SIMULATED.json"
REQUEST = json.loads(FORM.read_text(encoding="utf-8"))
REQUEST_ID = REQUEST["request_id"]
SQUARE = {name: float(value) for name, value in REQUEST["area"].items()}  # never printed, never logged
WHERE = (f"latitude >= {SQUARE['lat_min']} AND latitude < {SQUARE['lat_max']} "
         f"AND longitude >= {SQUARE['lon_min']} AND longitude < {SQUARE['lon_max']}")
RAW_KEY = ["_batch_id", "satellite", "acq_date", "acq_time", "latitude", "longitude"]
KEYS = {  # tables that hold one row per detection, and the columns that name one row
    bronze.TABLE: RAW_KEY,
    silver.TABLE: ["acq_year", "detection_id"],
    silver.QUARANTINE: RAW_KEY,
}
ROW_TABLES = list(KEYS)
NOTE = f"GDPR erasure {REQUEST_ID}"


def erase_by_key(table: str) -> dict:
    """Delete the rows of the request WITHOUT writing its coordinates in the transaction log.

    A plain DELETE stores its WHERE clause in the log, for ever: "latitude >= ... AND longitude < ...".
    That text would still point to the land after the erasure. So we work in two steps:
      1. read the keys of the rows of the request (in memory only);
      2. MERGE these keys into the table with WHEN MATCHED THEN DELETE.
    The log then keeps only the join rule, for example "t.detection_id = s.detection_id".
    """
    keys = KEYS[table]
    con = storage.connect()
    storage.register(con, "t", table)
    source = con.sql(f"SELECT DISTINCT {', '.join(keys)} FROM t WHERE {WHERE}").to_arrow_table()
    if source.num_rows == 0:
        return {"num_target_rows_deleted": 0, "num_target_files_removed": 0, "num_target_files_added": 0, "num_target_rows_copied": 0}
    return (
        storage.open_table(table)
        .merge(source=source, source_alias="s", target_alias="t", predicate=" AND ".join(f"t.{k} = s.{k}" for k in keys),
               commit_properties=storage.commit_note(None, NOTE))
        .when_matched_delete()
        .execute()
    )


def readable_versions(table: str, up_to: int) -> list[int]:
    """Old versions of a table whose data files are all still there."""
    good = []
    for version in range(up_to + 1):
        try:
            storage.dataset(table, version).count_rows()
            good.append(version)
        except Exception:  # noqa: BLE001
            pass
    return good


def spans(versions: list[int]) -> str:
    return ", ".join(str(v) for v in versions) if versions else "none"


def already_done() -> int:
    row = meta.read("meta/erasure_register", f"WHERE request_id = '{REQUEST_ID}'")[0]
    print(f"The request {REQUEST_ID} was already executed on {row['executed_at']:%Y-%m-%d %H:%M} UTC.")
    print(f"rows deleted then: {row['rows_deleted']}")
    print("rows of the request in the current tables: " + ", ".join(f"{t} {count(t, WHERE)}" for t in ROW_TABLES))
    before = json.loads(row["versions_before"])
    try:
        count(silver.TABLE, WHERE, before[silver.TABLE])
        print("WARNING: the old version of silver is still readable.")
    except Exception as error:  # noqa: BLE001
        print(f"old version {before[silver.TABLE]} of silver/detections: unreadable -> {error_text(error, 110)}")
    print("The full proof of the first run is in outputs/demos/demo_3_gdpr_erasure.txt.")
    return 0


def main() -> int:
    if storage.table_exists("meta/erasure_register") and meta.read("meta/erasure_register", f"WHERE request_id = '{REQUEST_ID}'"):
        return already_done()

    with proof_file("outputs/demos/demo_3_gdpr_erasure.txt"):
        print("DEMO 3 - RIGHT TO ERASURE (GDPR, ARTICLE 17)")
        requested_at = meta.now()

        section("1. The request (SIMULATED and announced)")
        print(f"request   {REQUEST_ID}: 'erase every detection located on my land'")
        print("subject   one small square of the map, about 5 km wide. Its coordinates are NOT printed here:")
        print("          they would point to the land again. They stay in the request form.")
        print(f"form      {FORM.relative_to(ROOT).as_posix()}: a simulated file of the repository, kept so that")
        print("          this demo can be replayed. It is outside the lakehouse: no table and no transaction log holds")
        print("          these numbers. A real form is kept by the data protection officer, never in Git.")

        section("2. Where are the rows of this request?")
        con = storage.connect()
        storage.register(con, "b", bronze.TABLE)
        storage.register(con, "s", silver.TABLE)
        found = {table: count(table, WHERE) for table in ROW_TABLES}
        print_table(["table", "rows of the request", "detail"], [
            (bronze.TABLE, found[bronze.TABLE], ", ".join(f"{b}: {n}" for b, n in con.execute(
                f"SELECT _batch_id, count(*) FROM b WHERE {WHERE} GROUP BY 1 ORDER BY 1").fetchall())),
            (silver.TABLE, found[silver.TABLE], ", ".join(f"{m}: {n}" for m, n in con.execute(
                f"SELECT month, count(*) FROM s WHERE {WHERE} GROUP BY 1 ORDER BY 1").fetchall())),
            (silver.QUARANTINE, found[silver.QUARANTINE], "rejected rows are personal data too"),
        ], max_width=70)
        months = [m for (m,) in con.execute(f"SELECT DISTINCT month FROM s WHERE {WHERE} ORDER BY 1").fetchall()]
        cell = con.execute(f"SELECT min(cell_lat), min(cell_lon) FROM s WHERE {WHERE}").fetchall()[0]
        if found[bronze.TABLE] == 0:
            print("Nothing to erase. Stop.")
            return 1
        gold_sql = (f"SELECT month, sum(detections) FROM g WHERE cell_lat = {cell[0]} AND cell_lon = {cell[1]} "
                    f"AND month IN ({', '.join(repr(m) for m in months)}) GROUP BY 1 ORDER BY 1")
        storage.register(con, "g", "gold/cell_monthly")
        gold_before = dict(con.execute(gold_sql).fetchall())
        print(f"gold: the rows are counted in {len(months)} month(s) of the aggregate tables, inside a map square of 1 degree")
        print("      (1 degree is about 100 km: a gold number does not point to one piece of land).")

        section("3. DELETE BY KEY in every row-level table (one transaction per table)")
        versions_before = {t: storage.table_version(t) for t in ROW_TABLES}
        deleted, rows = {}, []
        run = meta.Run(REQUEST_ID)
        for table in ROW_TABLES:
            metrics = erase_by_key(table)
            deleted[table] = metrics["num_target_rows_deleted"]
            rows.append((table, versions_before[table], storage.table_version(table), metrics["num_target_rows_deleted"],
                         metrics["num_target_files_removed"], metrics["num_target_files_added"], metrics["num_target_rows_copied"]))
            if deleted[table]:
                run.lineage(f"erasure request {REQUEST_ID}", None, table, storage.table_version(table),
                            "DELETE by key (erasure)", deleted[table])
        versions_after = {t: storage.table_version(t) for t in ROW_TABLES}
        print_table(["table", "version before", "version after", "rows deleted", "files replaced", "files written", "rows copied"], rows)
        print("Only the files that hold the rows are rewritten. The other rows of these files are copied.")
        print("\nWhy 'by key'? A plain DELETE writes its WHERE clause in the transaction log, for ever:")
        print("the coordinates of the land would stay in the history of the table. So we read the keys of the rows first,")
        print("then we delete by key (MERGE ... WHEN MATCHED THEN DELETE). This is what the log of silver keeps:")
        entry = history_entry(silver.TABLE, versions_after[silver.TABLE])
        print(f"   operation {entry.get('operation')} | mergePredicate: {entry.get('operationParameters', {}).get('mergePredicate')}"
              f" | matched: {entry.get('operationParameters', {}).get('matchedPredicates')} | note: {entry.get('note')}")

        section("4. Gold is recomputed for the months touched")
        pipeline.gold_step(months, run, reason=NOTE)
        run.flush_lineage()
        storage.register(con, "g", "gold/cell_monthly")
        gold_after = dict(con.execute(gold_sql).fetchall())
        print_table(["month", "detections in the 1-degree square before", "after", "change"],
                    [(m, gold_before.get(m, 0), gold_after.get(m, 0), gold_after.get(m, 0) - gold_before.get(m, 0)) for m in months])

        section("5. Proof: gone from the current version, but still readable in the old version")
        still = {t: count(t, WHERE, versions_before[t]) for t in ROW_TABLES}
        print_table(["table", "current version", "rows of the request", "old version", "rows of the request"],
                    [(t, versions_after[t], count(t, WHERE), versions_before[t], still[t]) for t in ROW_TABLES])
        print("The DELETE is LOGICAL: the transaction log no longer lists the old files, but they are still on the disk.")
        print("Anyone who can read the storage can still travel back in time. For the GDPR this is not enough.")

        section("6. VACUUM: the old files are deleted for ever")
        vacuum_rows, files_removed = [], 0
        for table in ROW_TABLES:
            readable_before = readable_versions(table, versions_before[table])
            removed = storage.open_table(table).vacuum(retention_hours=0, dry_run=False, enforce_retention_duration=False,
                                                       commit_properties=storage.commit_note(None, NOTE))
            files_removed += len(removed)
            start = next((h for h in storage.open_table(table).history(4) if h["operation"] == "VACUUM START"), {})
            megabytes = int(start.get("operationMetrics", {}).get("sizeOfDataToDelete", 0)) / 1e6
            vacuum_rows.append((table, len(removed), f"{megabytes:,.1f}", spans(readable_before),
                                spans(readable_versions(table, versions_before[table]))))
        vacuum_at = meta.now()
        print("vacuum(retention_hours=0, enforce_retention_duration=False, dry_run=False)")
        print_table(["table", "files deleted", "MB freed", "old versions readable before", "old versions readable after"],
                    vacuum_rows, max_width=40)

        section("7. Proof: the old version cannot be read any more")
        unreadable = True
        for table in [t for t in ROW_TABLES if deleted[t]]:
            try:
                n = count(table, WHERE, versions_before[table])
                unreadable = False
                print(f"{table} version {versions_before[table]}: STILL READABLE ({n} rows)")
            except Exception as error:  # noqa: BLE001
                print(f"{table} version {versions_before[table]}: read fails")
                print(f"   {error_text(error, 150)}")
        print("The price: time travel is lost for these tables, for every version that used a deleted file.")
        print("We did NOT vacuum the gold tables: their old versions hold only counts per 1-degree square.")

        section("8. The erasure register (table meta/erasure_register)")
        operator_log = history_entry(silver.TABLE, versions_after[silver.TABLE])
        meta.append("meta/erasure_register", [{
            "request_id": REQUEST_ID, "request_kind": "SIMULATED request (study project)",
            "legal_basis": "GDPR article 17, right to erasure",
            "subject_reference": f"request form {FORM.name}, outside the lakehouse (no coordinate stored here)",
            "scope": ", ".join(ROW_TABLES) + "; gold recomputed for the months touched",
            "requested_at": requested_at, "executed_at": meta.now(),
            "rows_deleted": json.dumps(deleted), "versions_before": json.dumps(versions_before),
            "versions_after_delete": json.dumps(versions_after), "vacuum_at": vacuum_at, "files_removed": files_removed,
            "old_version_readable_after": not unreadable,
            "operator": f"scripts/06_demo_3_gdpr_erasure.py ({operator_log.get('engineInfo', 'delta-rs')})",
            "note": "Rows deleted in bronze, silver and quarantine, then VACUUM with retention 0. Announced as simulated.",
        }])
        row = meta.read("meta/erasure_register", f"WHERE request_id = '{REQUEST_ID}'")[0]
        print_table(["field", "value"], [(k, v if not hasattr(v, "strftime") else f"{v:%Y-%m-%d %H:%M:%S} UTC") for k, v in row.items()],
                    max_width=110)
        print("The register proves WHAT was done and WHEN. It holds no coordinate and no erased value.")

        section("Limits we know (said openly)")
        print("- The raw CSV file in the landing zone still holds the rows. NASA also publishes them. A real erasure")
        print("  must purge the raw file too, or keep a list of erased keys that the ingestion skips.")
        print("- Our reset command rebuilds the lakehouse from the raw files: it would bring the rows back.")
        print("- VACUUM deletes the objects through the S3 API. The storage engine frees the bytes later,")
        print("  and backups keep their own copies.")
        ok = all(count(t, WHERE) == 0 for t in ROW_TABLES) and still[bronze.TABLE] == found[bronze.TABLE] and unreadable
        print("\nDEMO 3 OK" if ok else "\nDEMO 3 NOT OK")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
