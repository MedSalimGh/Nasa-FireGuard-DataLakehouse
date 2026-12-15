"""The three steps of the pipeline, with the printed proof of each step.

    bronze_step  raw file  -> bronze table   (check: rows in the file = rows in bronze)
    silver_step  bronze    -> silver tables  (check: rows read = inserted + updated + unchanged + quarantine)
    gold_step    silver    -> gold tables    (check: detections in gold = rows in silver, month by month)
"""
from __future__ import annotations

import json

from . import bronze, gold, meta, rules, silver
from .proof import Timer, print_table


def _span(months: list[str]) -> str:
    if not months:
        return "(none)"
    return months[0] if len(months) == 1 else f"{months[0]} to {months[-1]} ({len(months)} months)"


def bronze_step(entry: dict, run: meta.Run) -> tuple[dict, float]:
    with Timer() as t:
        f = bronze.ingest(entry, run)
    print(f"\n[bronze] batch {f['batch_id']}  <-  {entry['file']}")
    if f["skipped"]:
        print(f"  skipped: {f['reason']}")
        return f, t.seconds
    print(f"  rows in the raw file: {entry['rows']:,} | rows in bronze for this batch: {f['rows']:,} | equal: {entry['rows'] == f['rows']}")
    print(f"  columns of the file: {f['file_columns']} | NEW columns added to the table: {', '.join(f['new_columns']) or '(none)'}"
          f" | columns absent from the file, filled with NULL: {', '.join(f['missing_columns']) or '(none)'}")
    print(f"  values that could not be converted to their type: {f['not_converted']}")
    print(f"  table version: {f['version_before']} -> {f['version']} | columns of the table now: {f['table_columns']} | time: {t.seconds:.1f} s")
    return f, t.seconds


def silver_step(tracking_row: dict, run: meta.Run) -> tuple[dict, float]:
    with Timer() as t:
        f = silver.transform(tracking_row, run)
    print(f"\n[silver] batch {f['batch_id']} (bronze version {f['bronze_version']})  ->  {f['mode']}")
    print(f"  rows read from bronze: {f['rows_in']:,}")
    print(f"  valid rows: {f['valid']:,} (inserted {f['inserted']:,}, updated {f['updated']:,}, unchanged {f['unchanged']:,})"
          f" | rows in quarantine: {f['rejected']:,}")
    print(f"  check: {f['rows_in']:,} = {f['inserted']:,} + {f['updated']:,} + {f['unchanged']:,} + {f['rejected']:,}  ->  {f['balanced']}")
    rate = lambda n: f"{100.0 * n / f['rows_in']:.4f} %" if f["rows_in"] else "-"  # noqa: E731
    print_table(["rule", "rows failed", "rate", "what the rule checks"],
                [(r.rule_id, f["failed"][r.rule_id], rate(f["failed"][r.rule_id]), r.text) for r in rules.RULES], max_width=90)
    print(f"  months touched: {_span(f['months'])} | table version: {f['version']} | time: {t.seconds:.1f} s")
    return f, t.seconds


def gold_step(months: list[str], run: meta.Run, reason: str = "batch") -> tuple[dict, float]:
    with Timer() as t:
        f = gold.recompute(months, run, reason)
    print(f"\n[gold] months recomputed, one partition at a time: {_span(f['months'])}")
    if f["months"]:
        print(f"  silver rows in these months: {f['silver_rows']:,}")
        for table, facts in f["tables"].items():
            print(f"  {table:<24} rows {facts['rows']:>7,} | detections {facts['detections']:>10,} | equal to silver: "
                  f"{facts['detections'] == f['silver_rows']} | version {facts['version']}")
    print(f"  check gold = silver for every month: {f['balanced']} | time: {t.seconds:.1f} s")
    return f, t.seconds


def months_of(silver_tracking_row: dict) -> list[str]:
    return json.loads(silver_tracking_row["details"] or "{}").get("months", [])


def process_batch(entry: dict) -> dict:
    """One raw file, from the landing zone to the gold tables."""
    run = meta.Run(entry["batch_id"])
    b, tb = bronze_step(entry, run)
    row = meta.done_batches("bronze")[entry["batch_id"]]
    s, ts = silver_step(row, run)
    g, tg = gold_step(s["months"], run)
    run.flush_lineage()
    ok = (b.get("skipped") or b["rows"] == entry["rows"]) and s["balanced"] and g["balanced"]
    return {"batch_id": entry["batch_id"], "rows": entry["rows"], "bronze_s": tb, "silver_s": ts, "gold_s": tg,
            "mode": s["mode"], "rejected": s["rejected"], "ok": ok}
