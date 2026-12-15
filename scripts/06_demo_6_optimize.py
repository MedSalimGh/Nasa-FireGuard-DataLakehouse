"""Demo 6 - Optimisation: compact small files, then Z-order the big table. Measured before and after.

    python scripts/06_demo_6_optimize.py            (does nothing if the table is already optimised)
    python scripts/06_demo_6_optimize.py --force    (run it again)

Part A  COMPACTION  Each run of the pipeline appends one tiny file to the log tables (meta/...).
                    Many tiny files are slow to open. compact() rewrites them into one file.
Part B  Z-ORDER     silver/detections is rewritten so that rows that are close on the map are close
                    in the files. Each file then covers a small area. A query on a small rectangle
                    of the map can skip most files, thanks to the min and max kept for each file.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pyarrow.compute as pc  # noqa: E402

from lakehouse import silver, storage  # noqa: E402
from lakehouse.demo_tools import count, file_facts, files_and_megabytes, median_seconds, section  # noqa: E402
from lakehouse.proof import Timer, print_table, proof_file  # noqa: E402

COMPACT_TABLES = ["meta/batch_tracking", "meta/lineage_log", "meta/quality_log", "gold/daily_activity"]
ZORDER_COLUMNS = ["latitude", "longitude"]
TARGET_SIZES_MIB = [4, 8, 16]  # we try three target file sizes; the last one stays
# The test question: "all detections in a rectangle of the Top End (around Kakadu), all years"
BOX = {"lat_min": -13.5, "lat_max": -12.5, "lon_min": 131.0, "lon_max": 132.5}
BOX_SQL = (f"latitude BETWEEN {BOX['lat_min']} AND {BOX['lat_max']} "
           f"AND longitude BETWEEN {BOX['lon_min']} AND {BOX['lon_max']}")
NOTE = "demo 6: z-order on latitude, longitude"


def measure() -> dict:
    """File facts of silver and the cost of the test query, right now."""
    facts = file_facts(silver.TABLE).to_pylist()
    overlap = [f for f in facts
               if f["min.latitude"] <= BOX["lat_max"] and f["max.latitude"] >= BOX["lat_min"]
               and f["min.longitude"] <= BOX["lon_max"] and f["max.longitude"] >= BOX["lon_min"]]
    data = storage.dataset(silver.TABLE)
    expression = ((pc.field("latitude") >= BOX["lat_min"]) & (pc.field("latitude") <= BOX["lat_max"])
                  & (pc.field("longitude") >= BOX["lon_min"]) & (pc.field("longitude") <= BOX["lon_max"]))
    opened = len(list(data.get_fragments(filter=expression)))
    con = storage.connect()
    con.register("silver", data)
    sql = f"SELECT count(*), round(sum(frp_mw), 1) FROM silver WHERE {BOX_SQL}"
    answer = con.execute(sql).fetchall()[0]
    seconds = median_seconds(lambda: con.execute(sql).fetchall())
    return {
        "files": len(facts), "megabytes": sum(f["size_bytes"] for f in facts) / 1e6,
        "overlap_files": len(overlap), "overlap_megabytes": sum(f["size_bytes"] for f in overlap) / 1e6,
        "opened": opened, "answer": answer, "seconds": seconds, "rows": sum(f["num_records"] for f in facts),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--force", action="store_true", help="run again even if the table is already optimised")
    parser.add_argument("--sizes", type=int, nargs="+", default=TARGET_SIZES_MIB, help="target file sizes to try, in MiB; the last one stays")
    args = parser.parse_args()
    sizes = args.sizes
    done = next((h for h in storage.open_table(silver.TABLE).history() if str(h.get("note", "")).startswith(NOTE)), None)
    if done and not args.force:
        files, megabytes = files_and_megabytes(silver.TABLE)
        print(f"silver/detections was already Z-ordered at version {done['version']}. Now: {files} files, {megabytes:,.0f} MB.")
        print("The before and after numbers are in outputs/demos/demo_6_optimize.txt.  (--force runs it again)")
        return 0

    with proof_file("outputs/demos/demo_6_optimize.txt"):
        print("DEMO 6 - OPTIMISATION: COMPACTION AND Z-ORDER")

        section("A. Compaction of small files")
        rows = []
        for table in COMPACT_TABLES:
            files_before, mb_before = files_and_megabytes(table)
            rows_before = count(table)
            partitions = len(storage.open_table(table).partitions()) or 1
            metrics = storage.open_table(table).optimize.compact(
                commit_properties=storage.commit_note(None, "demo 6: compaction of small files"))
            files_after, mb_after = files_and_megabytes(table)
            rows.append((table, partitions, files_before, files_after, metrics["numFilesRemoved"], metrics["numFilesAdded"],
                         f"{mb_before * 1000:,.0f} -> {mb_after * 1000:,.0f}", count(table) == rows_before))
        print_table(["table", "partitions", "files before", "files after", "removed", "added", "size kB", "same rows"], rows)
        print("The log tables go from many tiny files to 1 file. The rows are the same.")
        print("gold/daily_activity does not change: it has 1 file per month partition already.")
        print("compact() merges files INSIDE a partition. It never merges two partitions.")

        section(f"B. Z-order of silver/detections on ({', '.join(ZORDER_COLUMNS)})")
        print(f"test query: SELECT count(*), sum(frp_mw) FROM silver WHERE {BOX_SQL}")
        print(f"We try three target file sizes, {', '.join(str(s) for s in sizes)} MiB. The last one stays.\n")
        before = measure()
        trials = [("before: files as the pipeline wrote them", before, None)]
        for size in sizes:
            with Timer() as t:
                metrics = storage.open_table(silver.TABLE).optimize.z_order(
                    ZORDER_COLUMNS, target_size=size * 1024 * 1024,
                    commit_properties=storage.commit_note(None, f"{NOTE} (target {size} MiB)"))
            trials.append((f"Z-order, target file size {size} MiB", measure(), t.seconds))
            print(f"z_order(target {size:>2} MiB) ran in {t.seconds:.1f} s: {metrics['numFilesRemoved']} files removed, "
                  f"{metrics['numFilesAdded']} files added -> table version {storage.table_version(silver.TABLE)}")
        after = trials[-1][1]
        share = lambda part, whole: f"{100 * part / whole:.0f} %"  # noqa: E731
        print()
        print_table(["state of the table", "files", "table MB", "files touching the rectangle", "MB to read", "query time (median of 5)"], [
            (label, m["files"], f"{m['megabytes']:,.1f}",
             f"{m['overlap_files']} of {m['files']} ({share(m['overlap_files'], m['files'])})",
             f"{m['overlap_megabytes']:,.1f} ({share(m['overlap_megabytes'], m['megabytes'])})",
             f"{m['seconds'] * 1000:,.1f} ms") for label, m, _ in trials], max_width=48)
        print("'files touching the rectangle' = files whose min and max of latitude and longitude overlap the rectangle.")
        print(f"The Arrow scanner keeps the same files: {before['opened']} of {before['files']} before, {after['opened']} of {after['files']} after.")
        ratio = before["overlap_megabytes"] / after["overlap_megabytes"]
        effect = (f"{ratio:.1f} times less" if ratio >= 1
                  else f"{1 / ratio:.1f} times more: the table was already Z-ordered before this run")
        print(f"\nKept: {sizes[-1]} MiB. The query reads {after['overlap_megabytes']:,.1f} MB instead of "
              f"{before['overlap_megabytes']:,.1f} MB ({effect}), query time {before['seconds'] * 1000:,.1f} ms -> "
              f"{after['seconds'] * 1000:,.1f} ms.")
        print(f"Two effects add up: the rewritten table is smaller ({before['megabytes']:,.1f} -> {after['megabytes']:,.1f} MB; "
              f"we did not study why), and the reader")
        print(f"opens only the files that touch the rectangle ({after['overlap_files']} of {after['files']} files).")
        fastest = min(trials, key=lambda trial: trial[1]["seconds"])
        least = min(trials, key=lambda trial: trial[1]["overlap_megabytes"])
        print(f"Fastest state in this run: '{fastest[0]}'. State that reads the least data: '{least[0]}'.")
        print("What we learn: small files skip more data, but every file costs one more request to the storage.")
        print("On a small table, too many small files make the query slower. The file size is a setting to measure.")
        same = all(m["answer"] == before["answer"] and m["rows"] == before["rows"] for _, m, _ in trials)
        print(f"answer of the query in every state: {before['answer']} -> same: {same} | rows of the table: {after['rows']:,}")

        print("\nHow the files cover the map after the Z-order (first 6 files of one year):")
        facts = sorted(file_facts(silver.TABLE).to_pylist(), key=lambda f: f["path"])
        year = next(f["path"].split("/")[0] for f in facts if f["num_records"] > 100_000)
        print_table(["file", "rows", "MB", "latitude min", "latitude max", "longitude min", "longitude max"], [
            (f["path"].split("/")[0] + "/" + f["path"].split("/")[1][:10], f["num_records"], round(f["size_bytes"] / 1e6, 1),
             f["min.latitude"], f["max.latitude"], f["min.longitude"], f["max.longitude"])
            for f in [f for f in facts if f["path"].startswith(year)][:6]])
        print("Limit: the old files are still on the disk, for time travel. Only VACUUM frees the space (see demo 3).")
        ok = same
        print("\nDEMO 6 OK" if ok else "\nDEMO 6 NOT OK")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
