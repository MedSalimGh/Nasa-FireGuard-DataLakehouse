"""Gold layer: small aggregate tables, ready for the business questions.

Each gold table has one SQL file in sql/gold/. The tables are partitioned by month.
When a batch changes some months, we recompute ONLY these months:
    write_deltalake(..., mode="overwrite", predicate="month = '2025-02'")
The other months are not touched: their files stay the same.
"""
from __future__ import annotations

import pyarrow.compute as pc

from . import meta, silver, storage
from .config import ROOT

GOLD_TABLES = ["gold/daily_activity", "gold/cell_monthly", "gold/type_monthly", "gold/daynight_monthly"]


def sql_of(table: str) -> str:
    return (ROOT / "sql" / "gold" / f"{table.split('/')[1]}.sql").read_text(encoding="utf-8")


def pending_batches() -> list[dict]:
    """Batches that are in silver but whose months are not recomputed in gold yet."""
    done = meta.done_batches("gold")
    return [row for batch_id, row in meta.done_batches("silver").items() if batch_id not in done]


def _write_month(table: str, exists: bool, part, month: str, batch_id: str | None) -> int | None:
    """Replace one month of a gold table. Returns the new version of the table."""
    note = f"gold recompute of month {month}"
    if part.num_rows == 0:
        if exists:  # the month has no detection any more: remove its partition
            storage.open_table(table).delete(f"month = '{month}'", commit_properties=storage.commit_note(batch_id, note))
        return storage.table_version(table)
    if not exists:
        return storage.write_table(table, part, mode="append", batch_id=batch_id, note=note)
    return storage.write_table(table, part, mode="overwrite", predicate=f"month = '{month}'", batch_id=batch_id, note=note)


def recompute(months: list[str], run: meta.Run, reason: str = "batch") -> dict:
    """Recompute the given months in the four gold tables, partition by partition."""
    started = meta.now()
    months = sorted(set(months))
    if not months:
        return {"months": [], "tables": {}, "balanced": True, "silver_rows": 0}
    con = storage.connect()
    silver_table = storage.open_table(silver.TABLE)
    silver_version = silver_table.version()
    years = sorted({m[:4] for m in months})
    # only the files of the touched years are opened: silver is partitioned by year
    storage.register(con, "silver", silver.TABLE, files_where=f"acq_year IN ({', '.join(years)})")
    storage.register(con, "dim_type", "silver/dim_detection_type")
    con.execute("CREATE OR REPLACE TEMP TABLE touched_months AS SELECT unnest(?) AS month", [months]).fetchall()
    silver_counts = dict(con.execute(
        "SELECT month, count(*) FROM silver WHERE month IN (SELECT month FROM touched_months) GROUP BY month").fetchall())

    facts: dict = {"months": months, "tables": {}, "silver_rows": sum(silver_counts.values())}
    balanced = True
    for table in GOLD_TABLES:
        result = con.sql(sql_of(table)).to_arrow_table()
        exists = storage.table_exists(table)
        version = None
        for month in months:
            part = result.filter(pc.equal(result["month"], month))
            version = _write_month(table, exists, part, month, run.batch_id)
            exists = exists or part.num_rows > 0
            run.lineage(silver.TABLE, silver_version, table, version, f"OVERWRITE month = '{month}'", part.num_rows)
            gold_sum = pc.sum(part["detections"]).as_py() or 0
            balanced &= gold_sum == silver_counts.get(month, 0)
        facts["tables"][table] = {"rows": result.num_rows, "detections": pc.sum(result["detections"]).as_py() or 0,
                                  "version": version}
    facts["balanced"] = balanced
    run.track("gold", source_file=None, sha256=None, write_mode="overwrite with predicate (one month at a time)",
              table_name=", ".join(GOLD_TABLES), table_version=None, rows_in=facts["silver_rows"],
              rows_out=sum(t["rows"] for t in facts["tables"].values()), started_at=started,
              details={"months": months, "reason": reason, "silver_version": silver_version,
                       "gold_versions": {t: f["version"] for t, f in facts["tables"].items()}})
    return facts


def month_file_listing(table: str) -> dict[str, list[str]]:
    """Data files of a gold table, per month partition. Used to prove that other months are untouched."""
    listing: dict[str, list[str]] = {}
    for uri in storage.open_table(table).file_uris():
        month = uri.split("month=")[1].split("/")[0]
        listing.setdefault(month, []).append(uri.rsplit("/", 1)[1])
    return {m: sorted(files) for m, files in sorted(listing.items())}
