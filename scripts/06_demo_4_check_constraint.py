"""Demo 4 - A CHECK constraint, and atomicity: a write that breaks the rule writes NOTHING.

    python scripts/06_demo_4_check_constraint.py

What it shows:
  1. two CHECK constraints are added to silver/detections (the table refuses bad rows by itself)
  2. a write of 2 rows, 1 good and 1 bad, is refused
  3. version and row count are the same before and after: the good row was not written either
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pyarrow as pa  # noqa: E402

from lakehouse import silver, storage  # noqa: E402
from lakehouse.demo_tools import count, error_text, section  # noqa: E402
from lakehouse.proof import print_table, proof_file  # noqa: E402

# A CHECK refuses a row when its condition is not TRUE. NULL is not TRUE (measured in the lab).
# frp_mw may be NULL (power not computed), so its rule says so.
CONSTRAINTS = {
    "frp_not_negative": "frp_mw IS NULL OR frp_mw >= 0",
    "confidence_known": "confidence_level IN ('low', 'nominal', 'high')",
}
TEST_IDS = ("demo4-good-row", "demo4-bad-row")


def constraints_of(table: str) -> dict[str, str]:
    config = storage.open_table(table).metadata().configuration or {}
    return dict(sorted((k.split(".")[-1], v) for k, v in config.items() if k.startswith("delta.constraints.")))


def main() -> int:
    with proof_file("outputs/demos/demo_4_check_constraint.txt"):
        print("DEMO 4 - CHECK CONSTRAINT AND ATOMICITY")

        section("1. Add two CHECK constraints to silver/detections")
        existing = constraints_of(silver.TABLE)
        print(f"constraints before: {existing or '(none)'} | writer protocol {storage.open_table(silver.TABLE).protocol().min_writer_version}")
        for name, rule in CONSTRAINTS.items():
            if name in existing:
                print(f"  {name}: already there")
                continue
            storage.open_table(silver.TABLE).alter.add_constraint(
                {name: rule}, commit_properties=storage.commit_note(None, f"demo 4: constraint {name}"))
            print(f"  {name}: added. Every existing row was checked first.   CHECK ({rule})")
        print(f"constraints now: {constraints_of(silver.TABLE)}")
        print(f"writer protocol now {storage.open_table(silver.TABLE).protocol().min_writer_version} (a writer must know constraints to write here)")

        section("2. Try to write 2 rows in ONE transaction: 1 good row, 1 row with a negative fire power")
        table = storage.open_table(silver.TABLE)
        version_before, rows_before = table.version(), count(silver.TABLE)
        year = max(int(p["acq_year"]) for p in table.partitions())
        sample = (storage.dataset(silver.TABLE, files_where=f"acq_year = {year}").to_table()
                  .cast(storage.arrow_schema(silver.TABLE)).sort_by("detection_id").slice(0, 2))   # sorted: always the same 2 rows
        rows = sample.set_column(sample.schema.get_field_index("detection_id"), "detection_id", pa.array(TEST_IDS, pa.string()))
        rows = rows.set_column(rows.schema.get_field_index("frp_mw"), "frp_mw", pa.array([12.5, -5.0], pa.float64()))
        print_table(["detection_id", "acq_date", "confidence_level", "frp_mw", "verdict"], [
            (rows["detection_id"][i].as_py(), rows["acq_date"][i].as_py(), rows["confidence_level"][i].as_py(),
             rows["frp_mw"][i].as_py(), "good" if rows["frp_mw"][i].as_py() >= 0 else "BAD: breaks frp_not_negative") for i in range(2)])
        print(f"before the write: version {version_before}, {rows_before:,} rows")
        refused = False
        try:
            storage.write_table(silver.TABLE, rows, mode="append", note="demo 4: this write must fail")
            print("UNEXPECTED: the write was accepted")
        except Exception as error:  # noqa: BLE001
            refused = True
            print("the write is REFUSED by the table:")
            print(f"  {error_text(error, 150)}")

        section("3. Atomicity: all rows or none")
        version_after, rows_after = storage.table_version(silver.TABLE), count(silver.TABLE)
        found = count(silver.TABLE, f"detection_id IN {TEST_IDS}")
        print_table(["", "before", "after", "same"], [
            ("table version", version_before, version_after, version_before == version_after),
            ("rows in the table", rows_before, rows_after, rows_before == rows_after),
        ])
        print(f"rows with the two test IDs in the table: {found}  -> the GOOD row was not written either.")
        print("A transaction is one unit. No reader ever sees half of a batch.")
        ok = refused and version_before == version_after and rows_before == rows_after and found == 0
        print("\nDEMO 4 OK" if ok else "\nDEMO 4 NOT OK")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
