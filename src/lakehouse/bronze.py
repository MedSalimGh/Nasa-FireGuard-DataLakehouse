"""Bronze layer: keep the raw rows, but traced.

Rule of the layer: normalise, do not correct.
  - column names in lower case, a fixed type for each known column (no guessing)
  - three technical columns: _source_file, _ingested_at, _batch_id
  - the values themselves stay as NASA wrote them: judging them is the job of silver
The table is partitioned by batch. A file that was already ingested is skipped (idempotent).
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from . import batches as B
from . import meta, storage
from .config import settings

TABLE = "bronze/fire_detections"

# The fixed list of types. Codes stay text: '0244' must not become 244, and '2.0NRT' is not a number.
RAW_TYPES: dict[str, str] = {
    "latitude": "DOUBLE", "longitude": "DOUBLE", "bright_ti4": "DOUBLE", "scan": "DOUBLE", "track": "DOUBLE",
    "acq_date": "DATE", "acq_time": "VARCHAR", "satellite": "VARCHAR", "instrument": "VARCHAR",
    "confidence": "VARCHAR", "version": "VARCHAR", "bright_ti5": "DOUBLE", "frp": "DOUBLE", "daynight": "VARCHAR",
    "type": "VARCHAR",
}
TECHNICAL = ["_source_file", "_ingested_at", "_batch_id"]


def normalise_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")


def sha256_of(path: Path) -> str:
    sha = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def pending_entries(include_corrections: bool = False) -> list[dict]:
    """Raw files of the landing zone that are not in bronze yet, in arrival order.

    A correction batch is held back by default: demo 2 sends it through the pipeline
    (or name it yourself:  python scripts/run_pipeline.py --batch corr_2025_SIMULATED).
    """
    landing = settings().landing_dir
    done = meta.done_batches("bronze")
    return [e for e in B.load_manifest(landing)
            if e["batch_id"] not in done and B.landing_file(landing, e).exists()
            and (include_corrections or e["kind"] != "correction")]


def read_raw_file(con, path: Path, batch_id: str):
    """Read a CSV file as text, then give each known column its fixed type.

    Returns (arrow table, columns of the file, number of values that could not be converted).
    A value that does not fit its type becomes NULL here and is counted. It is never changed.
    """
    con.execute(f"CREATE OR REPLACE TEMP VIEW raw_file AS SELECT * FROM read_csv('{path.as_posix()}', header=true, all_varchar=true)").fetchall()
    file_columns = [r[0] for r in con.execute("DESCRIBE raw_file").fetchall()]
    select, broken = [], []
    for original in file_columns:
        name = normalise_name(original)
        kind = RAW_TYPES.get(name, "VARCHAR")  # an unknown new column is kept as text
        if kind == "VARCHAR":
            select.append(f'"{original}" AS "{name}"')
        else:
            select.append(f'try_cast("{original}" AS {kind}) AS "{name}"')
            broken.append(f'count(*) FILTER (WHERE "{original}" IS NOT NULL AND try_cast("{original}" AS {kind}) IS NULL)')
    not_converted = sum(con.execute(f"SELECT {', '.join(broken)} FROM raw_file").fetchall()[0]) if broken else 0
    table = con.sql(
        f"SELECT {', '.join(select)}, ? AS _source_file, now() AS _ingested_at, ? AS _batch_id FROM raw_file",
        params=[path.name, batch_id],
    ).to_arrow_table()
    return table, [normalise_name(c) for c in file_columns], not_converted


def table_columns() -> list[str]:
    if not storage.table_exists(TABLE):
        return []
    return [f.name for f in storage.open_table(TABLE).schema().fields]


def batch_row_count(batch_id: str) -> int:
    if not storage.table_exists(TABLE):
        return 0
    con = storage.connect()
    storage.register(con, "bronze", TABLE)
    return con.execute("SELECT count(*) FROM bronze WHERE _batch_id = ?", [batch_id]).fetchall()[0][0]


def ingest(entry: dict, run: meta.Run) -> dict:
    """Append one raw file to the bronze table. Returns the facts of the ingestion."""
    started = meta.now()
    landing = settings().landing_dir
    path = B.landing_file(landing, entry)
    batch = B.batch_from_file_name(entry["file"])
    checksum = sha256_of(path)
    if checksum != entry["sha256"]:
        raise SystemExit(f"{entry['file']}: the checksum differs from the manifest. The file changed since it arrived.")
    if batch_row_count(batch.batch_id) > 0:
        return {"batch_id": batch.batch_id, "skipped": True, "reason": "this batch is already in bronze"}

    con = storage.connect()
    table, file_columns, not_converted = read_raw_file(con, path, batch.batch_id)
    before = table_columns()
    version_before = storage.table_version(TABLE)
    new_columns = [c for c in file_columns if before and c not in before]
    missing_columns = [c for c in before if c not in file_columns and c not in TECHNICAL]

    # schema_mode="merge": new columns are added to the table; absent columns are filled with NULL.
    version = storage.write_table(TABLE, table, mode="append", schema_mode="merge", batch_id=batch.batch_id,
                                  note=f"bronze ingestion of {entry['file']}")
    rows_in_table = batch_row_count(batch.batch_id)
    if rows_in_table != table.num_rows or table.num_rows != entry["rows"]:
        raise SystemExit(f"Row count problem for {batch.batch_id}: file {entry['rows']}, read {table.num_rows}, bronze {rows_in_table}")
    facts = {
        "batch_id": batch.batch_id, "skipped": False, "file": entry["file"], "rows": table.num_rows,
        "file_columns": len(file_columns), "new_columns": new_columns, "missing_columns": missing_columns,
        "not_converted": not_converted, "version_before": version_before, "version": version,
        "table_columns": len(table_columns()),
    }
    run.track("bronze", source_file=entry["file"], sha256=checksum, write_mode="append", table_name=TABLE,
              table_version=version, rows_in=entry["rows"], rows_out=rows_in_table, started_at=started,
              details={"new_columns": new_columns, "missing_columns_filled_with_null": missing_columns,
                       "values_not_converted": not_converted, "kind": batch.kind})
    run.lineage(f"landing/{entry['file']}", None, TABLE, version, "APPEND", table.num_rows)
    return facts
