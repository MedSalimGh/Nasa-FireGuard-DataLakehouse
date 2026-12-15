"""Look inside a Delta table: schema, version, rows, files, first rows, history.

    python scripts/inspect_table.py bronze/fire_detections
    python scripts/inspect_table.py silver/detections --version 0 --rows 3
    python scripts/inspect_table.py meta/lineage_log --rows 20
    python scripts/inspect_table.py --list
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse import storage  # noqa: E402
from lakehouse.config import TABLES, table_uri  # noqa: E402
from lakehouse.proof import print_table  # noqa: E402


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("table", nargs="?", help="for example silver/detections")
    parser.add_argument("--version", type=int, help="read an old version (time travel)")
    parser.add_argument("--rows", type=int, default=5, help="number of rows to show")
    parser.add_argument("--where", help="SQL filter, for example \"_batch_id = 'std_2025'\"")
    parser.add_argument("--list", action="store_true", help="list the tables of the lakehouse")
    args = parser.parse_args()
    if args.list or not args.table:
        rows = [(name, layer, storage.table_version(name) if storage.table_exists(name) else "-", text)
                for name, (layer, _, text) in TABLES.items()]
        print_table(["table", "layer", "version", "content"], rows, max_width=70)
        return 0
    if not storage.table_exists(args.table):
        print(f"The table {args.table} does not exist yet.")
        return 1
    dt = storage.open_table(args.table, args.version)
    metadata = dt.metadata()
    print(f"table    {table_uri(args.table)}")
    print(f"version  {dt.version()}{' (time travel)' if args.version is not None else ' (current)'}")
    print(f"content  {metadata.description}")
    print(f"partitioned by: {', '.join(metadata.partition_columns) or '(nothing)'} | data files: {len(dt.file_uris())}")
    constraints = {k: v for k, v in (metadata.configuration or {}).items() if k.startswith("delta.constraints.")}
    if constraints:
        print("constraints: " + "; ".join(f"{k.split('.')[-1]}: {v}" for k, v in constraints.items()))
    print("\nschema")
    print_table(["column", "type", "can be empty"], [(f.name, str(f.type).replace('PrimitiveType("', "").rstrip('")'), f.nullable) for f in dt.schema().fields])
    con = storage.connect()
    con.register("t", storage.dataset(args.table, args.version))
    where = f"WHERE {args.where}" if args.where else ""
    print(f"\nrows: {con.execute(f'SELECT count(*) FROM t {where}').fetchall()[0][0]:,}")
    result = con.execute(f"SELECT * FROM t {where} LIMIT {args.rows}")
    print_table([d[0] for d in result.description], result.fetchall(), max_width=34)
    print("\nlast operations (history)")
    history = sorted(storage.open_table(args.table).history(8), key=lambda h: h["version"])
    print_table(["version", "operation", "batch", "note"],
                [(h["version"], h["operation"], h.get("batch_id", ""), h.get("note", "")) for h in history], max_width=60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
