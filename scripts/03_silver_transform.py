"""Step 3 - Silver: clean every bronze batch that is not in silver yet.

    python scripts/03_silver_transform.py

For each batch: technical ID, 7 quality rules, quarantine, derived columns, then
APPEND (new period) or MERGE (days already in silver). Only new batches are read (incremental).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse import meta, pipeline, silver, storage  # noqa: E402
from lakehouse.proof import proof_file  # noqa: E402


def main() -> int:
    with proof_file("outputs/pipeline/03_silver_transform.txt", append=True):
        pending = silver.pending_batches()
        if not pending:
            print(f"0 batches to process. Nothing written: the table version stays {storage.table_version(silver.TABLE)}.")
        ok = True
        for row in pending:
            run = meta.Run(row["batch_id"])
            facts, _ = pipeline.silver_step(row, run)
            run.flush_lineage()
            ok &= facts["balanced"]
        if storage.table_exists(silver.TABLE):
            rows, distinct = silver.unique_ids()
            print(f"\nuniqueness check: {rows:,} rows in silver, {distinct:,} distinct detection_id -> {rows == distinct}")
            ok &= rows == distinct
        print("SILVER OK" if ok else "SILVER NOT OK")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
