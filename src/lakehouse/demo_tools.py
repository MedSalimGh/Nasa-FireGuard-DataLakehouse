"""Small helpers shared by the six demo scripts."""
from __future__ import annotations

import json
import statistics
import time
from datetime import datetime, timezone

import pyarrow as pa

from . import meta, storage
from .config import settings


def section(title: str) -> None:
    print(f"\n--- {title} " + "-" * max(3, 96 - len(title)))


def drop_table(table: str) -> None:
    """Delete a scratch table (its folder in the bucket), if it exists."""
    fs = storage.s3_filesystem()
    path = f"{settings().bucket}/{table}"
    try:
        fs.delete_dir(path)
    except (FileNotFoundError, OSError):
        pass


def count(table: str, where: str = "TRUE", version: int | None = None) -> int:
    """Number of rows of a table (at a version) that match a SQL condition."""
    con = storage.connect()
    storage.register(con, "t", table, version)
    return con.execute(f"SELECT count(*) FROM t WHERE {where}").fetchall()[0][0]


def lineage_versions(batch_id: str, target_table: str) -> tuple[int, int] | None:
    """(version before, version after) of a table for the writes of one batch, from the lineage log."""
    rows = meta.read("meta/lineage_log", f"WHERE batch_id = '{batch_id}' AND target_table = '{target_table}'")
    versions = [r["target_version"] for r in rows if r["target_version"] is not None]
    return (min(versions) - 1, max(versions)) if versions else None


def history_entry(table: str, version: int) -> dict:
    """The line of the transaction log that created one version."""
    for entry in storage.open_table(table).history():
        if entry["version"] == version:
            return entry
    return {}


def when(entry: dict) -> str:
    return f"{datetime.fromtimestamp(entry['timestamp'] / 1000, tz=timezone.utc):%Y-%m-%d %H:%M:%S}"


def short(value, width: int = 70) -> str:
    text = value if isinstance(value, str) else json.dumps(value, default=str)
    return text if len(text) <= width else text[: width - 3] + "..."


def file_facts(table: str) -> pa.Table:
    """One row per data file of the current version: path, size, rows, min and max of each column."""
    return pa.table(storage.open_table(table).get_add_actions(flatten=True))


def files_and_megabytes(table: str) -> tuple[int, float]:
    facts = file_facts(table)
    return facts.num_rows, sum(facts.column("size_bytes").to_pylist()) / 1e6


def median_seconds(run, repeat: int = 5) -> float:
    """Median time of a function over several runs (the first run warms the caches and is dropped)."""
    run()
    times = []
    for _ in range(repeat):
        start = time.perf_counter()
        run()
        times.append(time.perf_counter() - start)
    return statistics.median(times)


def error_text(error: Exception, width: int = 260) -> str:
    text = " ".join(str(error).split())
    return f"{type(error).__name__}: {text if len(text) <= width else text[:width] + '...'}"
