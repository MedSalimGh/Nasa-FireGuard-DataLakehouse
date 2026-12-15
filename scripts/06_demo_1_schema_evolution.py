"""Demo 1 - Schema evolution: two columns appeared in the bronze table.

    python scripts/06_demo_1_schema_evolution.py

What it shows:
  1. the schema of bronze BEFORE and AFTER the batch that brought new columns (time travel on the schema)
  2. on a small test table: a write with new columns is REFUSED by default, and accepted with schema merge
  3. the number of empty values (NULL) of the new columns, batch by batch
  4. why the older rows keep NULL and do not get 0
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse import bronze, meta, storage  # noqa: E402
from lakehouse.demo_tools import drop_table, error_text, section  # noqa: E402
from lakehouse.proof import print_table, proof_file  # noqa: E402

TEST_TABLE = "demo/schema_evolution_test"


def main() -> int:
    tracking = meta.done_batches("bronze")
    change = next((r for r in tracking.values() if json.loads(r["details"]).get("new_columns")), None)
    if change is None:
        print("No batch has brought a new column yet. Run the pipeline first:  python scripts/run_pipeline.py")
        return 1
    after, before = change["table_version"], change["table_version"] - 1
    new_columns = json.loads(change["details"])["new_columns"]

    with proof_file("outputs/demos/demo_1_schema_evolution.txt"):
        print("DEMO 1 - SCHEMA EVOLUTION")
        print(f"The batch {change['batch_id']} ({change['source_file']}) brought {len(new_columns)} new columns: {', '.join(new_columns)}")

        section(f"1. Schema of bronze/fire_detections at version {before} and at version {after} (time travel)")
        old = {f.name: str(f.type) for f in storage.open_table(bronze.TABLE, before).schema().fields}
        new = {f.name: str(f.type) for f in storage.open_table(bronze.TABLE, after).schema().fields}
        clean = lambda t: t.replace('PrimitiveType("', "").rstrip('")')  # noqa: E731
        print_table(["column", "type", f"in version {before}", f"in version {after}"],
                    [(c, clean(t), "yes" if c in old else "-", "yes  <- NEW" if c not in old else "yes") for c, t in new.items()])
        print(f"columns: {len(old)} -> {len(new)}   (the 3 technical columns are _source_file, _ingested_at, _batch_id)")

        section("2. Test on a small table: what happens when a file brings new columns?")
        drop_table(TEST_TABLE)
        con = storage.connect()
        storage.register(con, "b", bronze.TABLE)
        first_batch = next(iter(tracking))
        old_columns = ", ".join(f'"{c}"' for c in old)
        first_rows = "ORDER BY acq_date, acq_time, latitude, longitude, bright_ti4, frp LIMIT 3"   # always the same 3 rows
        live_rows = con.sql(f"SELECT {old_columns} FROM b WHERE _batch_id = '{first_batch}' {first_rows}").to_arrow_table()
        yearly_rows = con.sql(f"SELECT * FROM b WHERE _batch_id = '{change['batch_id']}' {first_rows}").to_arrow_table()
        v0 = storage.write_table(TEST_TABLE, live_rows, mode="append")
        print(f"step a  3 rows of the live batch written ({live_rows.num_columns} columns)            -> version {v0}")
        try:
            storage.write_table(TEST_TABLE, yearly_rows, mode="append")
            print("step b  UNEXPECTED: the write was accepted")
            return 1
        except Exception as error:  # noqa: BLE001
            print(f"step b  3 rows with {yearly_rows.num_columns} columns, default mode                 -> REFUSED")
            print(f"        {error_text(error)}")
        print(f"        version still {storage.table_version(TEST_TABLE)}, rows still {storage.open_table(TEST_TABLE).to_pyarrow_table().num_rows}")
        v1 = storage.write_table(TEST_TABLE, yearly_rows, mode="append", schema_mode="merge")
        print(f"step c  the same 3 rows, with schema_mode=\"merge\"                 -> accepted, version {v1}")
        storage.register(con, "test", TEST_TABLE)
        print_table(["_batch_id", "acq_date", "instrument", "type"], con.execute(
            'SELECT _batch_id, acq_date, instrument, "type" FROM test ORDER BY _ingested_at, acq_date').fetchall())
        print("The 3 older rows have NULL in the new columns. Nothing was rewritten: old files stay as they are.")
        drop_table(TEST_TABLE)

        section("3. The real table: empty values (NULL) of the new columns, batch by batch")
        order = {batch_id: i for i, batch_id in enumerate(tracking)}
        rows = con.execute("""
            SELECT _batch_id, count(*), count(*) FILTER (WHERE instrument IS NULL), count(*) FILTER (WHERE "type" IS NULL)
            FROM b GROUP BY _batch_id""").fetchall()
        print_table(["batch (in arrival order)", "rows", "instrument is NULL", "type is NULL"],
                    sorted(rows, key=lambda r: order.get(r[0], 99)))

        section("4. NULL or 0 for the rows that came before the new column?")
        storage.register(con, "s", "silver/detections")
        live, veg, other = con.execute("""
            SELECT count(*) FILTER (WHERE detection_type IS NULL),
                   count(*) FILTER (WHERE detection_type = '0'),
                   count(*) FILTER (WHERE detection_type IN ('1', '2', '3')) FROM s""").fetchall()[0]
        share_other = other / (veg + other)
        print("In NASA's code list, type 0 is a real answer: 'presumed vegetation fire'.")
        print("The live rows have no type yet: NASA classifies a detection only in the checked files, months later.")
        print_table(["how we count 'vegetation fire' detections (silver, all batches)", "result"], [
            ("our choice: NULL stays NULL (type = '0' only)", veg),
            ("wrong choice: NULL becomes 0", veg + live),
            ("difference = live rows that would be called vegetation fires without proof", live),
        ], max_width=80)
        print(f"In the checked years, {100 * share_other:.2f} % of the detections are NOT vegetation fires (types 1, 2, 3).")
        print(f"So with 0, about {live * share_other:,.0f} of the {live:,} live detections would get a wrong label (estimate).")
        print("Our choice: NULL = 'not known yet'. The gold table shows these rows on their own line:")
        storage.register(con, "g", "gold/type_monthly")
        print_table(["month", "type_code", "type_label", "data_quality", "detections"], con.execute("""
            SELECT month, type_code, type_label, data_quality, detections FROM g
            WHERE month = (SELECT max(month) FROM g) ORDER BY type_code""").fetchall())
        print("\nDEMO 1 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
