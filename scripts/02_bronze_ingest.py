"""Step 2 - Bronze: append every new raw file to the table bronze/fire_detections.

    python scripts/02_bronze_ingest.py

The table is partitioned by batch. Three technical columns are added:
_source_file, _ingested_at, _batch_id. New columns of a file are accepted (schema merge).
The script is idempotent: a file that is already in bronze is skipped. Run it twice to see it.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse import bronze, meta, pipeline, storage  # noqa: E402
from lakehouse.proof import proof_file  # noqa: E402


def main() -> int:
    with proof_file("outputs/pipeline/02_bronze_ingest.txt", append=True):
        entries = bronze.pending_entries()
        before = storage.table_version(bronze.TABLE)
        if not entries:
            print(f"0 new files. Nothing written: the table version stays {before}.")
            return 0
        for entry in entries:
            run = meta.Run(entry["batch_id"])
            pipeline.bronze_step(entry, run)
            run.flush_lineage()
        print(f"\n{len(entries)} file(s) ingested. Table version: {before} -> {storage.table_version(bronze.TABLE)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
