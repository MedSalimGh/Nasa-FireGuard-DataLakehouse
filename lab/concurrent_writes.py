"""Lab - Several programs write to the same Delta table at the same time. What happens?

    python lab/concurrent_writes.py

The subject asks us to name the risk of concurrent writes. We measure it instead of guessing.
Two small test tables live under s3://lakehouse/lab/. They are deleted at each start.
The tables of the lakehouse are not touched.

Test A - 4 writers, 10 appends each, started together.
         An append only ADDS files. In theory two appends never conflict: both must be kept.
Test B - 2 writers change THE SAME row with MERGE at the same moment, 10 rounds.
         In theory the table must never lose an update: a writer either wins, or is told that it lost.
"""
from __future__ import annotations

import multiprocessing as mp
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pyarrow as pa  # noqa: E402
import pyarrow.fs as pafs  # noqa: E402
from deltalake import DeltaTable, write_deltalake  # noqa: E402

from lakehouse import storage  # noqa: E402
from lakehouse.config import settings, storage_options, table_uri  # noqa: E402
from lakehouse.proof import print_table, proof_file  # noqa: E402

APPEND_TABLE = "lab/concurrency_append"
MERGE_TABLE = "lab/concurrency_merge"
WRITERS, APPENDS, ROWS_PER_APPEND = 4, 10, 5
MERGE_WRITERS, ROUNDS = 2, 10


def short(error: Exception, width: int = 330) -> str:
    text = f"{type(error).__name__}: {error}".replace("\n", " ")
    return text if len(text) <= width else text[: width - 3] + "..."


def append_worker(writer: int, barrier, results) -> None:
    uri, options = table_uri(APPEND_TABLE), storage_options()
    barrier.wait(timeout=120)                       # every writer starts at the same moment
    for seq in range(APPENDS):
        rows = pa.table({
            "writer": pa.array([writer] * ROWS_PER_APPEND, pa.int32()),
            "seq": pa.array([seq] * ROWS_PER_APPEND, pa.int32()),
            "row": pa.array(list(range(ROWS_PER_APPEND)), pa.int32()),
        })
        started = time.perf_counter()
        try:
            write_deltalake(uri, rows, mode="append", storage_options=options)
            results.put(("append", writer, seq, True, "", time.perf_counter() - started))
        except Exception as error:  # noqa: BLE001 - the point of the lab is to see the error
            results.put(("append", writer, seq, False, short(error), time.perf_counter() - started))


def merge_worker(writer: int, barrier, results) -> None:
    uri, options = table_uri(MERGE_TABLE), storage_options()
    source = pa.table({"id": pa.array([1], pa.int32())})
    for round_number in range(ROUNDS):
        table = DeltaTable(uri, storage_options=options)      # both writers read the same version ...
        read_version = table.version()
        try:
            barrier.wait(timeout=120)                          # ... then both write at the same moment
        except Exception as error:  # noqa: BLE001
            results.put(("merge", writer, round_number, False, "barrier: " + short(error), 0.0, read_version))
            return
        started = time.perf_counter()
        try:
            (table.merge(source, predicate="t.id = s.id", source_alias="s", target_alias="t")
                  .when_matched_update(updates={"counter": "t.counter + 1"})
                  .execute())
            results.put(("merge", writer, round_number, True, "", time.perf_counter() - started, read_version))
        except Exception as error:  # noqa: BLE001
            results.put(("merge", writer, round_number, False, short(error), time.perf_counter() - started, read_version))


def drain(queue) -> list[tuple]:
    items = []
    while not queue.empty():
        items.append(queue.get())
    return items


def run(workers: list[mp.Process]) -> None:
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=600)


def main() -> int:
    fs, bucket = storage.s3_filesystem(), settings().bucket
    for table in (APPEND_TABLE, MERGE_TABLE):
        if fs.get_file_info(f"{bucket}/{table}").type != pafs.FileType.NotFound:
            fs.delete_dir(f"{bucket}/{table}")
    options = storage_options()
    context = mp.get_context("spawn")

    with proof_file("outputs/lab/concurrent_writes.txt"):
        print("LAB - CONCURRENT WRITES ON ONE DELTA TABLE")
        print("storage: SeaweedFS (S3 API) | writer library: deltalake 1.6.6 | no extra lock service configured")

        # ------------------------------------------------------------------ A
        print(f"\n--- A. {WRITERS} writers, {APPENDS} appends each, started together ---")
        write_deltalake(table_uri(APPEND_TABLE), pa.table({
            "writer": pa.array([0], pa.int32()), "seq": pa.array([0], pa.int32()), "row": pa.array([0], pa.int32())}),
            mode="append", storage_options=options)                       # version 0: the table exists before the race
        queue, barrier = context.Queue(), context.Barrier(WRITERS)
        started = time.perf_counter()
        run([context.Process(target=append_worker, args=(w, barrier, queue)) for w in range(1, WRITERS + 1)])
        seconds = time.perf_counter() - started
        results = drain(queue)
        succeeded = [r for r in results if r[3]]
        failed = [r for r in results if not r[3]]
        table = DeltaTable(table_uri(APPEND_TABLE), storage_options=options)
        con = storage.connect()
        con.register("t", table.to_pyarrow_dataset())
        rows, groups = con.execute("SELECT count(*), count(DISTINCT (writer, seq)) FROM t WHERE writer > 0").fetchall()[0]
        expected_rows = len(succeeded) * ROWS_PER_APPEND
        print_table(["measure", "value"], [
            ("appends tried", WRITERS * APPENDS),
            ("appends that reported success", len(succeeded)),
            ("appends that reported an error", len(failed)),
            ("rows expected = successes x rows per append", f"{expected_rows:,}"),
            ("rows really in the table", f"{rows:,}"),
            ("distinct (writer, append) groups in the table", groups),
            ("table version at the end (0 = creation)", table.version()),
            ("time", f"{seconds:.1f} s"),
        ])
        ok_a = rows == expected_rows and groups == len(succeeded) and table.version() == len(succeeded)
        appends_kept = groups
        print(f"every append that reported success is in the table, once, and each one has its own version: {ok_a}")
        for error in sorted({r[4] for r in failed}):
            print(f"  error seen: {error}")
        versions = sorted(h["version"] for h in table.history())
        print(f"versions in the log: {versions[0]} to {versions[-1]}, {len(versions)} entries, no hole: "
              f"{versions == list(range(len(versions)))}")

        # ------------------------------------------------------------------ B
        print(f"\n--- B. {MERGE_WRITERS} writers update THE SAME row with MERGE at the same moment, {ROUNDS} rounds ---")
        write_deltalake(table_uri(MERGE_TABLE), pa.table({"id": pa.array([1], pa.int32()), "counter": pa.array([0], pa.int64())}),
                        mode="append", storage_options=options)
        queue, barrier = context.Queue(), context.Barrier(MERGE_WRITERS)
        started = time.perf_counter()
        run([context.Process(target=merge_worker, args=(w, barrier, queue)) for w in range(1, MERGE_WRITERS + 1)])
        seconds = time.perf_counter() - started
        results = drain(queue)
        succeeded = [r for r in results if r[3]]
        failed = [r for r in results if not r[3]]
        table = DeltaTable(table_uri(MERGE_TABLE), storage_options=options)
        con.register("m", table.to_pyarrow_dataset())
        counter = con.execute("SELECT counter FROM m WHERE id = 1").fetchall()[0][0]
        same_read = sum(1 for n in range(ROUNDS)
                        if len({r[6] for r in results if r[2] == n}) == 1 and len([r for r in results if r[2] == n]) == MERGE_WRITERS)
        print_table(["measure", "value"], [
            ("MERGE tried", MERGE_WRITERS * ROUNDS),
            ("rounds where both writers had read the same version", f"{same_read} of {ROUNDS}"),
            ("MERGE that reported success", len(succeeded)),
            ("MERGE that reported an error", len(failed)),
            ("value of the counter at the end", counter),
            ("table version at the end (0 = creation)", table.version()),
            ("time", f"{seconds:.1f} s"),
        ])
        ok_b = counter == len(succeeded)
        print(f"counter = number of MERGE that reported success (no update lost, none counted twice): {ok_b}")
        for error in sorted({r[4] for r in failed}):
            print(f"  error seen: {error}")

        print("\n--- What we learn ---")
        print(f"- Appends from {WRITERS} writers at the same time: {appends_kept} of {WRITERS * APPENDS} kept, each with its own version."
              if ok_a else "- Appends from several writers: NOT all kept. See test A.")
        print(f"- Two writers on the same row: {len(succeeded)} MERGE won, {len(failed)} were refused with an error. "
              f"The counter is {counter}: {'no update was lost' if ok_b else 'AN UPDATE WAS LOST'}.")
        print("  The writer that loses is told so (CommitFailedError). It must read the table again and run again.")
        print("- Our pipeline has ONE writer at a time. It does not retry a lost MERGE by itself:")
        print("  with two pipelines at the same time, a batch could fail and would have to be run again.")
        print("- This test is small (seconds, one laptop). It is a measure, not a proof for a production load.")
        print(f"\nCONCURRENCY LAB {'OK' if ok_a and ok_b else 'NOT OK'}")
    return 0 if ok_a and ok_b else 1


if __name__ == "__main__":
    sys.exit(main())
