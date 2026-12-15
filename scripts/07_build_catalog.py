"""Step 7a - Governance: generate the catalog of every table.

    python scripts/07_build_catalog.py

The script reads the lakehouse itself (schemas, versions, files, rows, constraints, lineage log) and writes:
    outputs/catalog/catalog.md      the catalog for people (goes in the annex of the slides)
    meta/catalog                    the same catalog as a Delta table: one row per column of each table
    outputs/catalog/catalog_run.txt what the script printed (proof)

Nothing about the structure is typed by hand. Only the meaning of the columns is written once,
in src/lakehouse/catalog.py. A column with no description makes the script fail: the catalog cannot go stale.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pyarrow as pa  # noqa: E402

from lakehouse import catalog, meta, storage  # noqa: E402
from lakehouse.config import TABLES  # noqa: E402
from lakehouse.demo_tools import section  # noqa: E402
from lakehouse.proof import print_table, proof_file  # noqa: E402

CATALOG_TABLE = "meta/catalog"
SCHEMA = pa.schema([
    ("layer_name", pa.string()), ("table_name", pa.string()), ("table_description", pa.string()),
    ("column_position", pa.int64()), ("column_name", pa.string()), ("data_type", pa.string()), ("nullable", pa.bool_()),
    ("is_partition_column", pa.bool_()), ("description", pa.string()), ("table_version", pa.int64()),
    ("table_rows", pa.int64()), ("table_files", pa.int64()), ("table_megabytes", pa.float64()), ("generated_at", meta.TS),
])


def column_rows(entry: dict, generated_at) -> list[dict]:
    return [{
        "layer_name": entry["layer"], "table_name": entry["table"], "table_description": entry["description"],
        "column_position": c["position"], "column_name": c["name"], "data_type": c["type"], "nullable": c["nullable"],
        "is_partition_column": c["partition"], "description": c["description"], "table_version": entry["version"],
        "table_rows": entry["rows"], "table_files": entry["files"], "table_megabytes": round(entry["megabytes"], 3),
        "generated_at": generated_at,
    } for c in entry["columns"]]


def markdown(entries: list[dict], generated_at) -> str:
    out = ["# Catalog of the lakehouse", "",
           f"Generated on {generated_at:%Y-%m-%d %H:%M} UTC by `python scripts/07_build_catalog.py`. Do not edit by hand: run the script again.",
           "", "Data: NASA FIRMS, VIIRS 375 m active fire detections, satellite NOAA-20, Australia. "
           "A detection is one hot pixel seen by the satellite. It is not one fire.", "",
           "## All tables", "",
           "| Layer | Table | Rows | Files | Size (MB) | Version | Partition | Last write (UTC) |",
           "|---|---|---:|---:|---:|---:|---|---|"]
    for e in entries:
        out.append(f"| {e['layer']} | `{e['table']}` | {e['rows']:,} | {e['files']} | {e['megabytes']:.2f} | {e['version']} | "
                   f"{', '.join(e['partition_columns']) or '-'} | {e['last_write_at']:%Y-%m-%d %H:%M} |")
    out += ["", f"Total: {len(entries)} tables, {sum(e['rows'] for e in entries):,} rows, "
            f"{sum(e['megabytes'] for e in entries):.1f} MB in {sum(e['files'] for e in entries)} data files "
            "(current versions only).", ""]
    for layer in ("bronze", "silver", "gold", "meta"):
        out += [f"## Layer {layer}", ""]
        for e in (x for x in entries if x["layer"] == layer):
            out += [f"### `{e['table']}`", "", e["description"] + ".", "",
                    "| Fact | Value |", "|---|---|",
                    f"| Rows | {e['rows']:,} |",
                    f"| Version | {e['version']} ({e['versions_in_log']} entries in the transaction log; last operation: {e['last_operation']}) |",
                    f"| Data files | {e['files']} files, {e['megabytes']:.2f} MB |",
                    f"| Partition columns | {', '.join(e['partition_columns']) or 'none'} |",
                    f"| Created (UTC) | {e['created_at']:%Y-%m-%d %H:%M} |",
                    f"| Last write (UTC) | {e['last_write_at']:%Y-%m-%d %H:%M} |",
                    f"| Fed by | {', '.join(f'`{s}`' if '/' in s and ' ' not in s else s for s in e['fed_by']) or 'written by the pipeline itself (not in the lineage log)'} |",
                    f"| Refresh | {e['refresh']} |", f"| Owner (role) | {e['owner']} |",
                    f"| Sensitivity | {e['sensitivity']} |", f"| Retention | {e['retention']} |",
                    f"| Delta protocol | {e['protocol']} |"]
            for name, rule in e["constraints"].items():
                out.append(f"| CHECK constraint `{name}` | `{rule}` |")
            out += ["", "| # | Column | Type | NULL allowed | Meaning |", "|---:|---|---|---|---|"]
            for c in e["columns"]:
                mark = " (partition)" if c["partition"] else ""
                out.append(f"| {c['position']} | `{c['name']}`{mark} | {c['type']} | {'yes' if c['nullable'] else 'no'} | {c['description'] or '**NO DESCRIPTION**'} |")
            out.append("")
    return "\n".join(out)


def main() -> int:
    with proof_file("outputs/catalog/catalog_run.txt"):
        generated_at = meta.now()
        print("CATALOG - generated from the lakehouse itself")
        feeds = catalog.feeds_from_lineage()
        entries = [e for e in (catalog.table_entry(t, feeds) for t in TABLES if t != CATALOG_TABLE) if e]
        missing_tables = [t for t in TABLES if t != CATALOG_TABLE and not storage.table_exists(t)]

        section("1. Tables found")
        print_table(["layer", "table", "rows", "rows in log statistics", "files", "MB", "version", "columns"],
                    [(e["layer"], e["table"], e["rows"], e["rows_from_log"], e["files"], round(e["megabytes"], 2), e["version"],
                      len(e["columns"])) for e in entries])
        if missing_tables:
            print("not created yet (no entry): " + ", ".join(missing_tables))
        own_columns = [{"position": i, "name": f.name, "type": catalog.clean_type(f.type), "nullable": True, "partition": False,
                        "description": catalog.describe_column(CATALOG_TABLE, f.name)} for i, f in enumerate(SCHEMA, start=1)]
        print(f"plus {CATALOG_TABLE}: the catalog itself, {len(own_columns)} columns, written in step 3 "
              f"-> {len(entries) + 1} tables in all")

        section("2. Checks")
        no_text = [(e["table"], c["name"]) for e in entries for c in e["columns"] if not c["description"]]
        no_text += [(CATALOG_TABLE, c["name"]) for c in own_columns if not c["description"]]
        rows_differ = [e["table"] for e in entries if e["rows"] != e["rows_from_log"]]
        all_columns = sum(len(e["columns"]) for e in entries) + len(own_columns)
        print(f"columns described: {all_columns - len(no_text)} of {all_columns} (in {len(entries) + 1} tables, the catalog table included)")
        for table, column in no_text:
            print(f"   NO DESCRIPTION: {table}.{column}  -> add it in src/lakehouse/catalog.py")
        print(f"rows counted by a real scan = rows in the statistics of the transaction log, for every table: {not rows_differ}")
        for table in rows_differ:
            print(f"   DIFFERENT: {table}")

        section("3. Write the catalog")
        own_version = (storage.table_version(CATALOG_TABLE) + 1) if storage.table_exists(CATALOG_TABLE) else 0
        rows = [r for e in entries for r in column_rows(e, generated_at)]
        own = {"table": CATALOG_TABLE, "layer": "meta", "description": TABLES[CATALOG_TABLE][2], "version": own_version,
               "rows": len(rows) + len(own_columns), "files": 1, "megabytes": 0.0, "columns": own_columns}
        rows += column_rows(own, generated_at)
        version = storage.write_table(CATALOG_TABLE, pa.Table.from_pylist(rows, schema=SCHEMA), mode="overwrite",
                                      note="catalog generated by scripts/07_build_catalog.py")
        entries.append(catalog.table_entry(CATALOG_TABLE, feeds))
        text = markdown(entries, generated_at)
        path = ROOT / "outputs" / "catalog" / "catalog.md"
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"Delta table {CATALOG_TABLE}: version {version}, {len(rows)} rows (one row per column of each table)")
        print(f"file outputs/catalog/catalog.md: {len(entries)} tables, {len(text.splitlines())} lines")

        section("4. A question the catalog answers with SQL")
        con = storage.connect()
        storage.register(con, "catalog", CATALOG_TABLE)
        print("Which tables hold coordinates? (useful before an erasure request)")
        print_table(["table", "columns"], con.execute("""
            SELECT table_name, string_agg(column_name, ', ' ORDER BY column_position)
            FROM catalog WHERE column_name IN ('latitude', 'longitude', 'cell_lat', 'cell_lon')
            GROUP BY table_name ORDER BY table_name""").fetchall())

        ok = not no_text and not rows_differ
        print("\nCATALOG OK" if ok else "\nCATALOG NOT OK")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
