"""Demo 5 - History: read the transaction log of a table, version by version, and explain it.

    python scripts/06_demo_5_history.py                           (silver/detections)
    python scripts/06_demo_5_history.py --table bronze/fire_detections

Run it last: the history then shows every kind of operation (WRITE, MERGE, ADD CONSTRAINT,
OPTIMIZE, MERGE-delete of the erasure, VACUUM).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse import silver, storage  # noqa: E402
from lakehouse.config import table_uri  # noqa: E402
from lakehouse.demo_tools import section, short, when  # noqa: E402
from lakehouse.proof import print_table, proof_file  # noqa: E402


def number(metrics: dict, key: str) -> int:
    try:
        return int(metrics.get(key, 0))
    except (TypeError, ValueError):
        return 0


def explain(entry: dict) -> tuple[str, str]:
    """(what the operation did, in numbers ; our comment in plain words)."""
    operation = entry["operation"]
    parameters = entry.get("operationParameters", {})
    metrics = entry.get("operationMetrics", {})
    if operation == "WRITE":
        mode = parameters.get("mode", "")
        facts = f"+{number(metrics, 'num_added_rows'):,} rows, +{number(metrics, 'num_added_files')} files, mode {mode}"
        if parameters.get("predicate"):
            return facts + f", where {parameters['predicate']}", "One partition is replaced. The other partitions are not touched."
        return facts, "A new batch is appended. Old files are not touched."
    if operation == "MERGE":
        if "delete" in parameters.get("matchedPredicates", ""):
            return (f"{number(metrics, 'num_target_rows_deleted'):,} rows deleted, {number(metrics, 'num_target_rows_copied'):,} copied, "
                    f"files -{number(metrics, 'num_target_files_removed')} +{number(metrics, 'num_target_files_added')}",
                    "Erasure by key. The log keeps the join rule only, no coordinate.")
        return (f"{number(metrics, 'num_target_rows_updated'):,} updated, {number(metrics, 'num_target_rows_inserted'):,} inserted, "
                f"{number(metrics, 'num_target_rows_copied'):,} copied, files -{number(metrics, 'num_target_files_removed')} "
                f"+{number(metrics, 'num_target_files_added')}",
                "Upsert: known rows are updated, new rows are inserted, in one transaction.")
    if operation == "ADD CONSTRAINT":
        constraints = json.loads(parameters.get("constraints", "[]"))
        return (short("; ".join(f"{c.get('name')}: {c.get('expr')}" for c in constraints), 80),
                "From now on the table refuses rows that break this rule.")
    if operation == "OPTIMIZE":
        kind = "Z-order" if metrics.get("plannerStrategy") == "zOrder" else "compaction"
        return (f"{kind}: files -{number(metrics, 'numFilesRemoved')} +{number(metrics, 'numFilesAdded')}, "
                f"target {int(parameters.get('targetSize', 0)) // 1024 // 1024} MiB",
                "Same rows, rewritten in other files. Readers see no difference.")
    if operation == "DELETE":
        return (f"{number(metrics, 'num_deleted_rows'):,} rows deleted, {number(metrics, 'num_copied_rows'):,} copied",
                "Rows removed. Careful: the WHERE clause is kept in the log.")
    if operation == "VACUUM START":
        return (f"{number(metrics, 'numFilesToDelete')} old files to delete, {number(metrics, 'sizeOfDataToDelete') / 1e6:,.1f} MB, "
                f"retention {int(parameters.get('specifiedRetentionMillis', 0)) // 3600000} h",
                "The cleaning starts. It is written in the log, so it can be audited.")
    if operation == "VACUUM END":
        return f"{number(metrics, 'numDeletedFiles')} files deleted, status {parameters.get('status')}", "Old versions that used these files cannot be read any more."
    return short(parameters, 80), ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--table", default=silver.TABLE)
    args = parser.parse_args()
    name = args.table.replace("/", "_")
    with proof_file(f"outputs/demos/demo_5_history_{name}.txt"):
        print(f"DEMO 5 - HISTORY OF {args.table}")
        table = storage.open_table(args.table)
        history = sorted(table.history(), key=lambda e: e["version"])
        print(f"table {table_uri(args.table)} | current version {table.version()} | {len(history)} entries in the transaction log")
        print("Each version is one small JSON file in the folder _delta_log/. The log IS the table: it lists the files to read.")

        section("1. Every version, with what it did and our comment")
        rows = []
        for entry in history:
            facts, comment = explain(entry)
            rows.append((entry["version"], when(entry)[5:], entry["operation"], entry.get("batch_id", ""), facts, comment))
        print_table(["v", "when (UTC)", "operation", "batch", "what it did", "our comment"], rows, max_width=92)

        section("2. Summary")
        print_table(["operation", "times"], sorted(Counter(e["operation"] for e in history).items()))
        print(f"written by: {', '.join(sorted({e.get('engineInfo', '?') for e in history}))}")

        section("3. One entry in full (the raw content of the log)")
        merge = next((e for e in reversed(history) if e["operation"] == "MERGE"), history[-1])
        print(json.dumps(merge, indent=2, default=str, sort_keys=True))    # keys sorted: the same text at every run

        section("4. What the history is good for")
        print("- Audit: who wrote what, when, with which batch (our pipeline adds 'batch_id' and 'note' to each commit).")
        print("- Time travel: DeltaTable(path, version=N) reads the table as it was, while the files of version N exist.")
        print("- Debugging: the metrics show how many rows and files each operation touched.")
        print("- Limit: after VACUUM, the log still LISTS the old versions, but their files are gone.")
        print("\nDEMO 5 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
