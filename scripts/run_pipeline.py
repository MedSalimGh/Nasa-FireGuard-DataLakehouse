"""One command: take every new raw file from the landing zone to the gold tables.

    python scripts/run_pipeline.py                      every file that is not in the lakehouse yet
    python scripts/run_pipeline.py --batch std_2025     only this batch (repeat --batch for several)
    python scripts/run_pipeline.py --list               show the batches and their state

The files are processed in their order of arrival (load_order in data/landing/_manifest.json).
A file that was already processed is skipped: the command is safe to run again.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse import batches as B  # noqa: E402
from lakehouse import bronze, gold, meta, pipeline, silver  # noqa: E402
from lakehouse.config import settings  # noqa: E402
from lakehouse.proof import Timer, peak_memory_mb, print_table, proof_file, utc_now  # noqa: E402


def list_batches() -> None:
    landing = settings().landing_dir
    done = {layer: meta.done_batches(layer) for layer in ("bronze", "silver", "gold")}
    rows = []
    for e in B.load_manifest(landing):
        present = "yes" if B.landing_file(landing, e).exists() else "NO (download it)"
        rows.append((e["load_order"], e["batch_id"], e["kind"], e["rows"], e["n_columns"], present,
                     *("done" if e["batch_id"] in done[layer] else "-" for layer in ("bronze", "silver", "gold"))))
    print_table(["order", "batch", "kind", "rows", "columns", "file here", "bronze", "silver", "gold"], rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--batch", action="append", help="process only this batch id")
    parser.add_argument("--list", action="store_true", help="show the batches and their state")
    args = parser.parse_args()
    if args.list:
        list_batches()
        return 0

    pending = bronze.pending_entries(include_corrections=bool(args.batch))
    waiting = [e["batch_id"] for e in bronze.pending_entries(include_corrections=True) if e["kind"] == "correction"]
    if waiting and not args.batch:
        print(f"Held back for demo 2 (python scripts/06_demo_2_merge_audit.py): {', '.join(waiting)}")
    if args.batch:
        unknown = set(args.batch) - {e["batch_id"] for e in pending}
        if unknown:
            print(f"Not pending (already processed, or file missing): {', '.join(sorted(unknown))}")
        pending = [e for e in pending if e["batch_id"] in args.batch]
    leftovers_silver = [] if args.batch else silver.pending_batches()
    leftovers_gold = [] if args.batch else gold.pending_batches()
    if not pending and not leftovers_silver and not leftovers_gold:
        print("0 new files. The lakehouse is up to date.")
        return 0

    results = []
    all_ok = True
    with Timer() as total:
        for row in leftovers_silver:  # a batch that stopped after bronze in an earlier run
            with proof_file(f"outputs/pipeline/run_{row['batch_id']}.txt", append=True):
                run = meta.Run(row["batch_id"])
                s, _ = pipeline.silver_step(row, run)
                g, _ = pipeline.gold_step(s["months"], run)
                run.flush_lineage()
                all_ok &= s["balanced"] and g["balanced"]
        for row in ([] if leftovers_silver else leftovers_gold):  # a batch that stopped after silver
            with proof_file(f"outputs/pipeline/run_{row['batch_id']}.txt", append=True):
                run = meta.Run(row["batch_id"])
                g, _ = pipeline.gold_step(pipeline.months_of(row), run)
                run.flush_lineage()
                all_ok &= g["balanced"]
        for entry in pending:
            with proof_file(f"outputs/pipeline/run_{entry['batch_id']}.txt"):
                print(f"\n=== Batch {entry['batch_id']} ({entry['kind']}): landing -> bronze -> silver -> gold ===")
                result = pipeline.process_batch(entry)
                print(f"\nBATCH {'OK' if result['ok'] else 'NOT OK'}: {entry['batch_id']}")
            results.append(result)
            all_ok &= result["ok"]

    if results:
        print()
        print_table(["batch", "rows", "bronze s", "silver s", "gold s", "silver mode", "quarantine", "ok"],
                    [(r["batch_id"], r["rows"], round(r["bronze_s"], 1), round(r["silver_s"], 1), round(r["gold_s"], 1),
                      r["mode"], r["rejected"], r["ok"]) for r in results])
    peak = peak_memory_mb()
    line = (f"{utc_now():%Y-%m-%d %H:%M} UTC | batches: {', '.join(r['batch_id'] for r in results) or '(leftovers)'} | "
            f"total time {total.seconds:.1f} s | peak memory of the Python process {peak:,.0f} MB (limit of the subject: 8,000 MB)")
    print("\n" + line)
    memory_file = ROOT / "outputs" / "run" / "memory.txt"
    memory_file.parent.mkdir(parents=True, exist_ok=True)
    with open(memory_file, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print("PIPELINE OK" if all_ok else "PIPELINE NOT OK")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
