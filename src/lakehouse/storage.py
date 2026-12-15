"""Small helpers around the three libraries: deltalake (tables), pyarrow (memory), duckdb (SQL)."""
from __future__ import annotations

from urllib.parse import urlparse

import duckdb
import pyarrow as pa
import pyarrow.fs as pafs
from deltalake import CommitProperties, DeltaTable, write_deltalake

from .config import ROOT, TABLES, settings, storage_options, table_uri


# --------------------------------------------------------------------------- object storage

def s3_filesystem() -> pafs.S3FileSystem:
    """Direct access to the bucket (list, read, write, delete objects)."""
    s = settings(require_keys=True)
    url = urlparse(s.endpoint)
    return pafs.S3FileSystem(
        access_key=s.access_key,
        secret_key=s.secret_key,
        endpoint_override=url.netloc,
        scheme=url.scheme,
        region=s.region,
        allow_bucket_creation=True,
    )


# --------------------------------------------------------------------------- Delta tables

def table_exists(table: str) -> bool:
    return DeltaTable.is_deltatable(table_uri(table), storage_options())


def open_table(table: str, version: int | None = None) -> DeltaTable:
    """Open a Delta table. Give a version number to travel back in time."""
    return DeltaTable(table_uri(table), version=version, storage_options=storage_options())


def table_version(table: str) -> int | None:
    """Current version of a table, or None if the table does not exist yet."""
    return open_table(table).version() if table_exists(table) else None


def write_table(
    table: str,
    data,
    *,
    mode: str = "append",
    schema_mode: str | None = None,
    predicate: str | None = None,
    batch_id: str | None = None,
    note: str | None = None,
    target_file_size: int | None = None,
) -> int:
    """Write Arrow data into a Delta table and return the new version of the table.

    The partition columns and the description come from config.TABLES.
    The batch id and a short note are saved in the transaction log (see the history).
    """
    layer, partitions, description = TABLES.get(table, ("demo", [], "Demo table"))
    exists = table_exists(table)
    metadata = {k: v for k, v in (("batch_id", batch_id), ("note", note)) if v}
    write_deltalake(
        table_uri(table),
        data,
        mode=mode,
        partition_by=(partitions or None) if not exists else None,
        schema_mode=schema_mode,
        predicate=predicate,
        storage_options=storage_options(),
        target_file_size=target_file_size,
        name=None if exists else table.replace("/", "_"),
        description=None if exists else description,
        commit_properties=CommitProperties(custom_metadata=metadata) if metadata else None,
    )
    return open_table(table).version()


def commit_note(batch_id: str | None = None, note: str | None = None) -> CommitProperties | None:
    """Text saved with a transaction (MERGE, DELETE, ...), visible in the table history."""
    metadata = {k: v for k, v in (("batch_id", batch_id), ("note", note)) if v}
    return CommitProperties(custom_metadata=metadata) if metadata else None


def file_count(table: str) -> int:
    """Number of data files of the current version of a table."""
    return len(open_table(table).file_uris())


# --------------------------------------------------------------------------- DuckDB

def connect() -> duckdb.DuckDBPyConnection:
    """A DuckDB engine in memory. Times are in UTC. Memory is limited (we design for 8 GB)."""
    con = duckdb.connect()
    # In DuckDB 2.0.0 a result must be read to its end before the next query: we always use fetchall().
    con.execute("SET TimeZone = 'UTC'").fetchall()
    con.execute("SET memory_limit = '4GB'").fetchall()
    temp = ROOT / ".cache" / "duckdb_tmp"
    temp.mkdir(parents=True, exist_ok=True)
    con.execute(f"SET temp_directory = '{temp.as_posix()}'").fetchall()
    return con


def arrow_schema(table: str, version: int | None = None) -> pa.Schema:
    """The schema of a Delta table as a PyArrow schema (text columns are plain strings)."""
    return pa.schema(open_table(table, version).schema().to_arrow())


def dataset(table: str, version: int | None = None, files_where: str | None = None):
    """A lazy Arrow dataset over a Delta table, safe to give to DuckDB.

    Two details, both learnt on the real tables:
      - A file written by an append stores text as Arrow "string". A file rewritten by MERGE, DELETE or
        OPTIMIZE stores text as Arrow "string_view". PyArrow 26 cannot filter a mix of the two.
        So we declare every text column as string_view: DuckDB then filters text itself.
        Numbers, dates and partition columns are still pushed down, so whole files are still skipped.
      - files_where is a SQL condition on partition columns (for example "_batch_id = 'std_2025'").
        Delta Lake applies it on its transaction log: the other files are not even opened.
    """
    dt = open_table(table, version)
    partitions = set(dt.metadata().partition_columns)
    schema = pa.schema([
        pa.field(f.name, pa.string_view() if f.type == pa.string() and f.name not in partitions else f.type, f.nullable)
        for f in pa.schema(dt.schema().to_arrow())
    ])
    return dt.to_pyarrow_dataset(schema=schema, file_pruning_predicate=files_where)


def register(con: duckdb.DuckDBPyConnection, alias: str, table: str, version: int | None = None,
             files_where: str | None = None) -> None:
    """Show a Delta table to DuckDB under a short name. The data is read lazily, through Arrow."""
    con.register(alias, dataset(table, version, files_where))


def query(con: duckdb.DuckDBPyConnection, sql: str, params: list | None = None) -> list[tuple]:
    """Run SQL and return the rows."""
    return con.execute(sql, params or []).fetchall()


def query_arrow(con: duckdb.DuckDBPyConnection, sql: str, params: list | None = None):
    """Run SQL and return an Arrow table (ready to be written into a Delta table)."""
    return con.sql(sql, params=params).to_arrow_table() if params else con.sql(sql).to_arrow_table()
