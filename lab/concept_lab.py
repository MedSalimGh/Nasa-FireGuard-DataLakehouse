"""Step 0.4 - Concept lab: every Delta Lake idea of the course, on a tiny table.

    python lab/concept_lab.py

It replays the steps of the course (slides 14 to 25) with our own vocabulary:
six fire detections instead of six taxi rides. Everything runs on the real stack:
SeaweedFS (S3) + deltalake 1.6.6 + DuckDB 2.0.0 + PyArrow 26.0.1.

It also answers four questions that our real data will ask:
  A. What happens when a batch brings 2 new columns?
  B. What happens when a later batch has 2 columns fewer?
  C. Does a CHECK constraint accept a NULL?
  D. Can a MERGE update only the rows that really changed?

The table lives under s3://lakehouse/lab/ and is deleted at each start.
"""
from __future__ import annotations

import hashlib
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pyarrow as pa  # noqa: E402
import pyarrow.fs as pafs  # noqa: E402
from deltalake import DeltaTable, write_deltalake  # noqa: E402

from lakehouse import storage  # noqa: E402
from lakehouse.config import settings, storage_options, table_uri  # noqa: E402
from lakehouse.proof import print_table, proof_file  # noqa: E402

S3 = storage_options()
T = table_uri("lab/detections")
CHECKS: list[tuple[str, bool]] = []


def title(text: str) -> None:
    print(f"\n{'=' * 78}\n{text}\n{'=' * 78}")


def check(label: str, ok: bool) -> None:
    CHECKS.append((label, bool(ok)))
    print(f"  [{'ok' if ok else 'FAILED'}] {label}")


def row_hash(*values) -> str:
    return hashlib.md5("|".join(str(v) for v in values).encode()).hexdigest()


def detections(rows: list[tuple], with_type: bool = False) -> pa.Table:
    """rows: (detection_id, satellite, frp, confidence, batch[, instrument, type])"""
    columns = {
        "detection_id": pa.array([r[0] for r in rows], pa.int64()),
        "satellite": pa.array([r[1] for r in rows], pa.string()),
        "frp": pa.array([r[2] for r in rows], pa.float64()),
        "confidence": pa.array([r[3] for r in rows], pa.string()),
        "row_hash": pa.array([row_hash(r[1], r[2], r[3]) for r in rows], pa.string()),
        "_batch_id": pa.array([r[4] for r in rows], pa.string()),
    }
    if with_type:
        columns["instrument"] = pa.array([r[5] for r in rows], pa.string())
        columns["type"] = pa.array([r[6] for r in rows], pa.string())
    return pa.table(columns)


def show(version: int | None = None, sql: str = "SELECT * FROM t ORDER BY detection_id") -> list[tuple]:
    con = storage.connect()
    con.register("t", DeltaTable(T, version=version, storage_options=S3).to_pyarrow_dataset())
    result = con.execute(sql)
    headers = [d[0] for d in result.description]
    rows = result.fetchall()
    print_table(headers, rows)
    return rows


def main() -> int:
    fs = storage.s3_filesystem()
    bucket = settings().bucket
    if fs.get_file_info(f"{bucket}/lab").type != pafs.FileType.NotFound:
        fs.delete_dir(f"{bucket}/lab")

    # ------------------------------------------------------------------ 1
    title("1. Write two batches. A Delta table = Parquet files + a transaction log")
    write_deltalake(T, detections([(1, "N20", 5.0, "nominal", "b1"), (2, "N20", 12.5, "high", "b1"),
                                   (3, "N20", 0.9, "low", "b1")]),
                    mode="append", partition_by=["_batch_id"], storage_options=S3)
    write_deltalake(T, detections([(4, "N20", 7.2, "nominal", "b2"), (5, "N20", 3.3, "nominal", "b2")]),
                    mode="append", storage_options=S3)
    dt = DeltaTable(T, storage_options=S3)
    print(f"table version: {dt.version()} (one version per write) | data files: {len(dt.file_uris())}")
    objects = fs.get_file_info(pafs.FileSelector(f"{bucket}/lab/detections", recursive=True))
    for name in sorted(o.path.replace(f"{bucket}/lab/detections/", "") for o in objects if o.type == pafs.FileType.File):
        print("   ", name)
    rows = show()
    check("5 rows after 2 batches, version 1", len(rows) == 5 and dt.version() == 1)

    # ------------------------------------------------------------------ 2
    title("2. Schema evolution (question A): batch b3 brings 2 new columns, instrument and type")
    b3 = detections([(6, "N20", 9.9, "high", "b3", "VIIRS", "0")], with_type=True)
    try:
        write_deltalake(T, b3, mode="append", storage_options=S3)
        refused = False
    except Exception as error:  # the library refuses: the schemas differ
        refused = True
        print(f"WITHOUT schema_mode: refused -> {type(error).__name__}: {str(error).splitlines()[0][:140]}")
    check("a write with new columns is refused by default", refused)
    write_deltalake(T, b3, mode="append", schema_mode="merge", storage_options=S3)
    print('WITH schema_mode="merge": accepted. The table has 2 more columns.')
    rows = show(sql="SELECT _batch_id, count(*) AS n_rows, count(type) AS type_known, count(*) - count(type) AS type_null "
                    "FROM t GROUP BY _batch_id ORDER BY _batch_id")
    check("old batches have NULL in the new column", rows[0][3] == 3 and rows[2][3] == 0)
    print("NULL means 'not known'. It is not the value '0'. avg() and count(type) skip the NULLs.")

    # ------------------------------------------------------------------ 3
    title("3. Question B: a later batch (b4) has 2 columns fewer than the table")
    b4 = detections([(7, "N20", 4.4, "nominal", "b4")])
    try:
        write_deltalake(T, b4, mode="append", storage_options=S3)
        how = "accepted without any option: the missing columns are filled with NULL"
    except Exception as error:
        print(f"plain append refused -> {type(error).__name__}: {str(error).splitlines()[0][:140]}")
        try:
            write_deltalake(T, b4, mode="append", schema_mode="merge", storage_options=S3)
            how = 'accepted with schema_mode="merge": the missing columns are filled with NULL'
        except Exception as error2:
            print(f'schema_mode="merge" refused too -> {type(error2).__name__}: {str(error2).splitlines()[0][:140]}')
            padded = b4.append_column("instrument", pa.nulls(1, pa.string())).append_column("type", pa.nulls(1, pa.string()))
            write_deltalake(T, padded, mode="append", storage_options=S3)
            how = "accepted only after our code added the two columns as NULL"
    print("result:", how)
    rows = show(sql="SELECT detection_id, _batch_id, instrument, type FROM t WHERE detection_id >= 6 ORDER BY 1")
    check("the batch with fewer columns is in the table, with NULL", rows[-1] == (7, "b4", None, None))

    # ------------------------------------------------------------------ 4
    title("4. MERGE (question D): update the rows that changed, insert the new ones, leave the rest")
    version_before = DeltaTable(T, storage_options=S3).version()
    source = detections([
        (2, "N20", 12.5, "high", "b5", "VIIRS", None),  # same values as in the table: must NOT be rewritten
        (3, "N20", 1.4, "nominal", "b5", "VIIRS", None),  # changed: frp 0.9 -> 1.4, confidence low -> nominal
        (8, "N20", 6.6, "nominal", "b5", "VIIRS", None),  # new
    ], with_type=True)
    metrics = (
        DeltaTable(T, storage_options=S3)
        .merge(source=source, predicate="t.detection_id = s.detection_id", source_alias="s", target_alias="t")
        .when_matched_update_all(predicate="s.row_hash <> t.row_hash")
        .when_not_matched_insert_all()
        .execute()
    )
    keep = ("num_source_rows", "num_target_rows_inserted", "num_target_rows_updated", "num_target_rows_copied",
            "num_target_rows_deleted", "num_output_rows", "num_target_files_added", "num_target_files_removed")
    print("MERGE metrics:", {k: metrics[k] for k in keep if k in metrics})
    check("1 row updated, 1 row inserted, the unchanged row is not updated",
          metrics["num_target_rows_updated"] == 1 and metrics["num_target_rows_inserted"] == 1)

    # ------------------------------------------------------------------ 5
    title("5. Time travel: the same indicator, at two versions")
    version_after = DeltaTable(T, storage_options=S3).version()
    con = storage.connect()
    con.register("before", DeltaTable(T, version=version_before, storage_options=S3).to_pyarrow_dataset())
    con.register("after", DeltaTable(T, storage_options=S3).to_pyarrow_dataset())
    before = con.execute("SELECT count(*), round(sum(frp), 2) FROM before").fetchall()[0]
    after = con.execute("SELECT count(*), round(sum(frp), 2) FROM after").fetchall()[0]
    print(f"version {version_before} (before the MERGE): {before[0]} rows, total fire power {before[1]}")
    print(f"version {version_after} (after the MERGE):  {after[0]} rows, total fire power {after[1]}")
    check("the old version is still readable and differs", before == (7, 43.2) and after == (8, 50.3))

    # ------------------------------------------------------------------ 6
    title("6. CHECK constraint and atomicity (and question C: what about NULL?)")
    dt = DeltaTable(T, storage_options=S3)
    dt.alter.add_constraint({"frp_not_negative": "frp >= 0"})
    dt = DeltaTable(T, storage_options=S3)
    v0, n0 = dt.version(), dt.count()
    bad = detections([(9, "N20", 5.0, "nominal", "b6", "VIIRS", "0"), (10, "N20", -3.0, "nominal", "b6", "VIIRS", "0")],
                     with_type=True)
    try:
        write_deltalake(T, bad, mode="append", storage_options=S3)
        refused = False
    except Exception as error:
        refused = True
        print(f"write of 2 rows (one with frp = -3) -> {type(error).__name__}: {str(error).splitlines()[0][:160]}")
    dt = DeltaTable(T, storage_options=S3)
    print(f"before the attempt: {n0} rows, version {v0} | after the attempt: {dt.count()} rows, version {dt.version()}")
    check("the bad write is refused and NO row is written (not even the good one)",
          refused and dt.count() == n0 and dt.version() == v0)
    with_null = detections([(11, "N20", None, "nominal", "b6", "VIIRS", "0")], with_type=True)
    try:
        write_deltalake(T, with_null, mode="append", storage_options=S3)
        null_result = "accepted"
    except Exception as error:
        null_result = f"refused ({type(error).__name__})"
    print(f"a row with frp = NULL is {null_result} by the constraint frp >= 0")
    check("we know how CHECK treats NULL", True)

    # ------------------------------------------------------------------ 7
    title("7. Gold style: overwrite ONE partition with a predicate")
    G = table_uri("lab/gold_month")
    gold = pa.table({"month": ["2025-01", "2025-02"], "detections": pa.array([100, 200], pa.int64())})
    write_deltalake(G, gold, mode="overwrite", partition_by=["month"], storage_options=S3)
    files_before = sorted(u.split("lab/gold_month/")[1] for u in DeltaTable(G, storage_options=S3).file_uris())
    february = pa.table({"month": ["2025-02"], "detections": pa.array([222], pa.int64())})
    write_deltalake(G, february, mode="overwrite", predicate="month = '2025-02'", storage_options=S3)
    files_after = sorted(u.split("lab/gold_month/")[1] for u in DeltaTable(G, storage_options=S3).file_uris())
    for name in files_before:
        print(f"   before: {name}   {'kept' if name in files_after else 'replaced'}")
    for name in files_after:
        if name not in files_before:
            print(f"   new:    {name}")
    con = storage.connect()
    con.register("g", DeltaTable(G, storage_options=S3).to_pyarrow_dataset())
    values = con.execute("SELECT month, detections FROM g ORDER BY month").fetchall()
    print("values:", values)
    check("only the partition of February was replaced",
          values == [("2025-01", 100), ("2025-02", 222)] and sum(n in files_after for n in files_before) == 1)

    # ------------------------------------------------------------------ 8
    title("8. Compaction: many small files become few files")
    dt = DeltaTable(T, storage_options=S3)
    n_before = len(dt.file_uris())
    result = dt.optimize.compact()
    n_after = len(DeltaTable(T, storage_options=S3).file_uris())
    print(f"files before: {n_before} | files after: {n_after} | metrics: "
          f"{ {k: result[k] for k in ('numFilesAdded', 'numFilesRemoved') if k in result} }")
    print("(the table is partitioned by batch, so one file stays per batch)")
    check("compaction does not add files", n_after <= n_before)

    # ------------------------------------------------------------------ 9
    title("9. Z-order: sort the rows so that a query can skip whole files")
    Z = table_uri("lab/points")
    rng = random.Random(42)
    for part in range(8):  # 8 writes -> 8 files, each one covers the whole map
        n = 5000
        points = pa.table({
            "latitude": pa.array([rng.uniform(-44, -10) for _ in range(n)], pa.float64()),
            "longitude": pa.array([rng.uniform(112, 154) for _ in range(n)], pa.float64()),
            "frp": pa.array([rng.uniform(0, 50) for _ in range(n)], pa.float64()),
        })
        write_deltalake(Z, points, mode="append", storage_options=S3)

    def files_to_read(lat_min, lat_max, lon_min, lon_max):
        actions = pa.table(DeltaTable(Z, storage_options=S3).get_add_actions(flatten=True)).to_pylist()
        hit = [a for a in actions if a["max.latitude"] >= lat_min and a["min.latitude"] <= lat_max
               and a["max.longitude"] >= lon_min and a["min.longitude"] <= lon_max]
        return len(hit), len(actions)

    box = (-34.5, -33.5, 150.0, 151.5)  # a small rectangle around Sydney
    hit_before, total_before = files_to_read(*box)
    DeltaTable(Z, storage_options=S3).optimize.z_order(["latitude", "longitude"], target_size=110_000)
    hit_after, total_after = files_to_read(*box)
    print(f"query: detections inside the rectangle lat {box[0]}..{box[1]}, lon {box[2]}..{box[3]}")
    print(f"before Z-order: {hit_before} files to read out of {total_before}")
    print(f"after  Z-order: {hit_after} files to read out of {total_after}")
    check("after Z-order, the query reads a smaller share of the files",
          hit_after / total_after < hit_before / total_before)

    # ------------------------------------------------------------------ 10
    title("10. Erasure in two steps: DELETE (logical), then VACUUM (physical)")
    dt = DeltaTable(T, storage_options=S3)
    version_with_row = dt.version()
    deleted = dt.delete("detection_id = 3")
    print("DELETE metrics:", {k: v for k, v in deleted.items() if "rows" in k})
    now = DeltaTable(T, storage_options=S3).to_pyarrow_table().num_rows
    old = DeltaTable(T, version=version_with_row, storage_options=S3).to_pyarrow_table()
    still_there = 3 in old.column("detection_id").to_pylist()
    print(f"current version: {now} rows | version {version_with_row} still shows detection 3: {still_there}")
    removed_files = DeltaTable(T, storage_options=S3).vacuum(retention_hours=0, enforce_retention_duration=False, dry_run=False)
    print(f"VACUUM deleted {len(removed_files)} old files from the storage")
    try:
        DeltaTable(T, version=version_with_row, storage_options=S3).to_pyarrow_table()
        unreadable = False
    except Exception as error:
        unreadable = True
        print(f"read of version {version_with_row} after VACUUM -> {type(error).__name__}: {str(error).splitlines()[0][:150]}")
    check("after DELETE the old version still shows the row; after VACUUM it cannot be read", still_there and unreadable)

    # ------------------------------------------------------------------ 11
    title("11. History: the transaction log, one line per version")
    history = DeltaTable(T, storage_options=S3).history()
    rows = []
    for h in sorted(history, key=lambda h: h["version"]):
        params = h.get("operationParameters") or {}
        detail = params.get("predicate") or params.get("mergePredicate") or params.get("mode") or ""
        rows.append((h["version"], h["operation"], str(detail)[:60]))
    print_table(["version", "operation", "detail"], rows)
    check("the history lists every kind of operation", {"WRITE", "MERGE", "DELETE"} <= {r[1] for r in rows})

    title("Summary")
    for label, ok in CHECKS:
        print(f"  [{'ok' if ok else 'FAILED'}] {label}")
    all_ok = all(ok for _, ok in CHECKS)
    print("\nLAB OK" if all_ok else "\nLAB NOT OK")
    return 0 if all_ok else 1


if __name__ == "__main__":
    with proof_file("outputs/lab/lab_output.txt"):
        code = main()
    sys.exit(code)
