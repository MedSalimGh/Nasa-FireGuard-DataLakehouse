"""Governance tables (layer "meta"): tracking, quality log, lineage log, erasure register.

They are small Delta tables. Every step of the pipeline appends rows to them:
    meta/batch_tracking     which batch was processed, in which layer, with which result
    meta/quality_log        one row per quality rule and per batch
    meta/lineage_log        source table and version -> target table and version
    meta/erasure_register   erasure requests and proof of their execution
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pyarrow as pa

from . import storage

TS = pa.timestamp("us", tz="UTC")

SCHEMAS: dict[str, pa.Schema] = {
    "meta/batch_tracking": pa.schema([
        ("run_id", pa.string()), ("batch_id", pa.string()), ("layer", pa.string()), ("source_file", pa.string()),
        ("sha256", pa.string()), ("write_mode", pa.string()), ("table_name", pa.string()), ("table_version", pa.int64()),
        ("rows_in", pa.int64()), ("rows_out", pa.int64()), ("rows_rejected", pa.int64()), ("details", pa.string()),
        ("started_at", TS), ("finished_at", TS),
    ]),
    "meta/quality_log": pa.schema([
        ("run_id", pa.string()), ("batch_id", pa.string()), ("rule_id", pa.string()), ("rule", pa.string()),
        ("rows_checked", pa.int64()), ("rows_failed", pa.int64()), ("fail_rate_pct", pa.float64()), ("checked_at", TS),
    ]),
    "meta/lineage_log": pa.schema([
        ("run_id", pa.string()), ("batch_id", pa.string()), ("source_table", pa.string()), ("source_version", pa.int64()),
        ("target_table", pa.string()), ("target_version", pa.int64()), ("operation", pa.string()),
        ("rows_written", pa.int64()), ("written_at", TS),
    ]),
    "meta/erasure_register": pa.schema([
        ("request_id", pa.string()), ("request_kind", pa.string()), ("legal_basis", pa.string()),
        ("subject_reference", pa.string()), ("scope", pa.string()), ("requested_at", TS), ("executed_at", TS),
        ("rows_deleted", pa.string()), ("versions_before", pa.string()), ("versions_after_delete", pa.string()),
        ("vacuum_at", TS), ("files_removed", pa.int64()), ("old_version_readable_after", pa.bool_()),
        ("operator", pa.string()), ("note", pa.string()),
    ]),
}


def now() -> datetime:
    return datetime.now(timezone.utc)


def new_run_id(batch_id: str) -> str:
    return f"{now():%Y%m%dT%H%M%S}_{batch_id}"


def append(table: str, rows: list[dict]) -> int | None:
    """Append rows to a meta table. Missing fields become NULL."""
    if not rows:
        return None
    schema = SCHEMAS[table]
    data = pa.Table.from_pylist([{name: row.get(name) for name in schema.names} for row in rows], schema=schema)
    return storage.write_table(table, data, mode="append")


def read(table: str, sql_tail: str = "") -> list[dict]:
    """Read a meta table as a list of dictionaries. sql_tail may hold WHERE / ORDER BY."""
    if not storage.table_exists(table):
        return []
    con = storage.connect()
    storage.register(con, "m", table)
    result = con.execute(f"SELECT * FROM m {sql_tail}")
    names = [d[0] for d in result.description]
    return [dict(zip(names, row)) for row in result.fetchall()]


def done_batches(layer: str) -> dict[str, dict]:
    """Batches already processed in a layer: batch_id -> tracking row."""
    return {row["batch_id"]: row for row in read("meta/batch_tracking", f"WHERE layer = '{layer}' ORDER BY finished_at")}


class Run:
    """One run of the pipeline for one batch. It collects the lineage rows and writes them at the end."""

    def __init__(self, batch_id: str):
        self.batch_id = batch_id
        self.run_id = new_run_id(batch_id)
        self._lineage: list[dict] = []

    def lineage(self, source_table: str, source_version: int | None, target_table: str, target_version: int | None,
                operation: str, rows_written: int | None) -> None:
        self._lineage.append({
            "run_id": self.run_id, "batch_id": self.batch_id, "source_table": source_table,
            "source_version": source_version, "target_table": target_table, "target_version": target_version,
            "operation": operation, "rows_written": rows_written, "written_at": now(),
        })

    def track(self, layer: str, *, source_file: str | None, sha256: str | None, write_mode: str, table_name: str,
              table_version: int | None, rows_in: int, rows_out: int, rows_rejected: int = 0, details: dict | None = None,
              started_at: datetime | None = None) -> None:
        append("meta/batch_tracking", [{
            "run_id": self.run_id, "batch_id": self.batch_id, "layer": layer, "source_file": source_file,
            "sha256": sha256, "write_mode": write_mode, "table_name": table_name, "table_version": table_version,
            "rows_in": rows_in, "rows_out": rows_out, "rows_rejected": rows_rejected,
            "details": json.dumps(details or {}, ensure_ascii=False), "started_at": started_at or now(),
            "finished_at": now(),
        }])

    def flush_lineage(self) -> None:
        append("meta/lineage_log", self._lineage)
        self._lineage = []
