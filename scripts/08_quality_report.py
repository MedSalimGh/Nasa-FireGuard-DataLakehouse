"""Step 7b - Governance: read the quality log and check that it tells the truth.

    python scripts/08_quality_report.py

The pipeline writes one row per quality rule and per batch in meta/quality_log.
This script reads that log and answers three questions:
    1. Which rule rejected how many rows, in which batch?          (the matrix rule x batch)
    2. What is the reject rate of each batch?                       (rows in = rows valid + rows rejected)
    3. Can we trust the log?  The quarantine table must hold exactly the rows that the log counts.

Output: outputs/governance/quality_report.txt and outputs/governance/quality_matrix.csv
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse import meta, rules, silver, storage  # noqa: E402
from lakehouse.demo_tools import section  # noqa: E402
from lakehouse.proof import print_table, proof_file  # noqa: E402


def main() -> int:
    with proof_file("outputs/governance/quality_report.txt"):
        print("QUALITY REPORT - from meta/quality_log, checked against the quarantine table")
        log = meta.read("meta/quality_log", "ORDER BY checked_at, rule_id")
        tracking = [r for r in meta.read("meta/batch_tracking", "ORDER BY started_at") if r["layer"] == "silver"]
        if not log:
            print("The quality log is empty. Run the pipeline first: python scripts/run_pipeline.py")
            return 1
        batches = list(dict.fromkeys(r["batch_id"] for r in log))  # in the order they were processed
        failed = {(r["batch_id"], r["rule_id"]): r["rows_failed"] for r in log}

        section("1. The quality rules of silver")
        print_table(["rule", "what it checks"], [(r.rule_id, r.text) for r in rules.RULES], max_width=110)
        print("A row that breaks one rule or more goes to silver/detections_quarantine, with the list of rules it broke.")

        section("2. Rows rejected, per rule and per batch")
        matrix = [(r.rule_id, *[failed.get((b, r.rule_id), 0) for b in batches],
                   sum(failed.get((b, r.rule_id), 0) for b in batches)) for r in rules.RULES]
        print_table(["rule", *batches, "all batches"], matrix)
        out = ROOT / "outputs" / "governance" / "quality_matrix.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["rule_id", "rule", *batches, "all_batches"])
            writer.writerows([(m[0], next(r.text for r in rules.RULES if r.rule_id == m[0]), *m[1:]) for m in matrix])
        print("One row can break two rules: the sum of a column can be larger than the rows rejected.")

        section("3. Reject rate of each batch")
        rate_rows, balanced = [], True
        for t in tracking:
            rate = 100.0 * t["rows_rejected"] / t["rows_in"] if t["rows_in"] else 0.0
            balance = t["rows_in"] == t["rows_out"] + t["rows_rejected"]
            balanced = balanced and balance
            rate_rows.append((t["batch_id"], t["write_mode"], t["rows_in"], t["rows_out"], t["rows_rejected"], f"{rate:.4f} %", balance))
        total_in, total_rejected = sum(t["rows_in"] for t in tracking), sum(t["rows_rejected"] for t in tracking)
        rate_rows.append(("ALL BATCHES", "", total_in, sum(t["rows_out"] for t in tracking), total_rejected,
                          f"{100.0 * total_rejected / total_in:.4f} %", balanced))
        print_table(["batch", "write", "rows read from bronze", "rows valid", "rows rejected", "reject rate", "in = valid + rejected"], rate_rows)
        print("These numbers were written by the pipeline when each batch was processed (meta/batch_tracking).")
        merged = sum(t["rows_out"] for t in tracking if t["write_mode"] == "MERGE")
        appended = sum(t["rows_out"] for t in tracking if t["write_mode"] != "MERGE")
        if merged:
            print(f"The line ALL BATCHES adds up the batches. A batch written by MERGE reads detections again: {merged:,} valid rows here.")
            print(f"Valid rows of the batches written by APPEND: {appended:,} = the detections that silver held before any erasure.")

        section("4. Can we trust the log? The quarantine table is counted again")
        con = storage.connect()
        storage.register(con, "q", silver.QUARANTINE)
        in_quarantine = {(b, r): n for b, r, n in con.execute("""
            SELECT _batch_id, rule_id, count(*)
            FROM (SELECT _batch_id, unnest(string_split(failed_rules, ',')) AS rule_id FROM q)
            GROUP BY ALL""").fetchall()}
        rows_per_batch = dict(con.execute("SELECT _batch_id, count(*) FROM q GROUP BY ALL").fetchall())
        check_rows, same = [], True
        for b in batches:
            for r in rules.RULES:
                logged, found = failed.get((b, r.rule_id), 0), in_quarantine.get((b, r.rule_id), 0)
                same = same and logged == found
                if logged or found:
                    check_rows.append((b, r.rule_id, logged, found, logged == found))
        print_table(["batch", "rule", "rows failed in the log", "rows found in quarantine", "same"], check_rows)
        rejected_logged = {t["batch_id"]: t["rows_rejected"] for t in tracking}
        rows_same = all(rows_per_batch.get(b, 0) == rejected_logged.get(b, 0) for b in batches)
        print(f"rows in quarantine per batch = rows rejected in the tracking log, for every batch: {rows_same}")
        print(f"for every pair (batch, rule), rows failed in the log = rows found in quarantine: {same}")

        section("5. Rules that the table itself enforces (CHECK constraints)")
        constraints = {k.replace("delta.constraints.", ""): v for k, v in
                       storage.open_table(silver.TABLE).metadata().configuration.items() if k.startswith("delta.constraints.")}
        if constraints:
            print_table(["constraint", "rule"], sorted(constraints.items()), max_width=110)
            print("A write that breaks one of these rules is refused by Delta Lake itself (demo 4).")
        else:
            print("none yet. Demo 4 adds two: python scripts/06_demo_4_check_constraint.py")

        section("6. Rows that are kept, with a mark (they are not rejects)")
        storage.register(con, "s", silver.TABLE)
        in_silver, no_power, saturated, low = con.execute("""
            SELECT count(*), count(*) FILTER (WHERE frp_mw IS NULL), count(*) FILTER (WHERE is_saturated),
                   count(*) FILTER (WHERE confidence_level = 'low') FROM s""").fetchone()
        share = lambda n: f"{100.0 * n / in_silver:.2f} %"  # noqa: E731
        print_table(["mark in silver/detections", "rows", "share of silver"], [
            ("frp_mw IS NULL (the raw power was 0: not computed)", no_power, share(no_power)),
            ("is_saturated (I-4 at 367 K, or folded under 208 K)", saturated, share(saturated)),
            ("confidence_level = 'low'", low, share(low)),
        ])
        print(f"rows in silver/detections today: {in_silver:,}. A mark is a warning for the reader of the data. The row stays.")

        section("7. How to read these numbers")
        print(f"- {total_rejected:,} rows rejected out of {total_in:,} read: {100.0 * total_rejected / total_in:.4f} %. The data of NASA is clean.")
        print("- The live file covers Australia AND New Zealand: rule R2 removes the rows outside our rectangle. This is")
        print("  a choice of scope, not an error of NASA.")
        print("- A low reject rate does not prove that every detection is a fire. It proves that the rows are well formed.")

        ok = balanced and same and rows_same
        print("\nQUALITY REPORT OK" if ok else "\nQUALITY REPORT NOT OK")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
