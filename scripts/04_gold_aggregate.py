"""Step 4 - Gold: recompute the aggregate tables, one month partition at a time.

    python scripts/04_gold_aggregate.py                  months of the batches that are not in gold yet
    python scripts/04_gold_aggregate.py --month 2025-02  recompute ONE month and prove that the others are untouched

Each write is:  write_deltalake(table, data, mode="overwrite", predicate="month = '2025-02'")
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse import gold, meta, pipeline, storage  # noqa: E402
from lakehouse.proof import print_table, proof_file  # noqa: E402


def partition_proof(month: str) -> bool:
    """Recompute one month and compare the data files of every month, before and after."""
    before = {t: gold.month_file_listing(t) for t in gold.GOLD_TABLES}
    versions = {t: storage.table_version(t) for t in gold.GOLD_TABLES}
    run = meta.Run(f"recompute_{month}")
    pipeline.gold_step([month], run, reason="proof of partition-by-partition recompute")
    run.flush_lineage()
    ok = True
    print(f"\nData files per month partition, before and after the recompute of {month}:")
    for table in gold.GOLD_TABLES:
        after = gold.month_file_listing(table)
        same = [m for m in after if after[m] == before[table].get(m)]
        replaced = [m for m in after if after[m] != before[table].get(m)]
        ok &= replaced == [month]
        print(f"  {table:<24} version {versions[table]} -> {storage.table_version(table)} | "
              f"partitions with the same file: {len(same)} | partitions with a new file: {', '.join(replaced)}")
    table = gold.GOLD_TABLES[0]
    after = gold.month_file_listing(table)
    months = sorted(after)[:2] + [month] + sorted(after)[-1:]
    print(f"\nDetail for {table} (4 partitions as an example):")
    print_table(["month", "file before", "file after", "status"],
                [(m, before[table][m][0][:28] + "...", after[m][0][:28] + "...",
                  "REPLACED" if after[m] != before[table][m] else "same file") for m in dict.fromkeys(months)])
    print(f"\nOnly the partition {month} was rewritten: {ok}")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--month", help="recompute one month (YYYY-MM) and show which files changed")
    args = parser.parse_args()
    if args.month:
        with proof_file("outputs/pipeline/04_gold_partition_proof.txt"):
            return 0 if partition_proof(args.month) else 1
    with proof_file("outputs/pipeline/04_gold_aggregate.txt", append=True):
        pending = gold.pending_batches()
        if not pending:
            print("0 batches to process. The gold tables are up to date.")
        ok = True
        for row in pending:
            run = meta.Run(row["batch_id"])
            facts, _ = pipeline.gold_step(pipeline.months_of(row), run)
            run.flush_lineage()
            ok &= facts["balanced"]
        print("GOLD OK" if ok else "GOLD NOT OK")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
