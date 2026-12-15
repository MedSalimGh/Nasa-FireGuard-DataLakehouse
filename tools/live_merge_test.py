"""Live merge test: load a second live file of NASA in a separate copy of the project, and check the real MERGE.

    python tools/live_merge_test.py                    # about 6 minutes, with the file of data/live_check/
    python tools/live_merge_test.py path/to/file.csv   # another copy of the live file
    python tools/live_merge_test.py --keep             # do not delete the copy at the end (to look inside)

The second live file is in Git, in data/live_check/: NASA's file of 15 Dec 2026, 16:42 UTC. NASA keeps only 7 days and
the test needs days that are in both files. With our copy, the test can be repeated at any time. This folder is not
the landing zone: the pipeline of this project does not load the file.

Stop the storage of this project first (Ctrl+C in its terminal): two SeaweedFS servers cannot share
their internal ports. Start it again after the test.

The copy is a real "git clone" from GitHub, in .cache/live_merge/ (inside this folder, not in Git). It has its own
storage, so the tables and the numbers of this project do not move. What the test does in the copy:
  1. git clone from GitHub. The proof files that come with the clone are deleted at once
  2. a new .env with another S3 port (8334), the storage, the yearly files copied and checked (SHA-256)
     The Python environment is the one of this project. A new one is tested by tools/fresh_clone_test.py
  3. golden_run.py --yes: the copy reaches the state of the delivered lakehouse. The results are compared with ours
  4. the forecast of tools/compare_live_files.py, written BEFORE the file is loaded
  5. the second file enters the landing zone, with the code of 01_download_data.py --live. It is read from the disk:
     it was downloaded from NASA before
  6. run_pipeline.py: the real MERGE, compared with the forecast
  7. our own counts in the tables, before and after. Then the pipeline again: nothing is left to do
  8. the storage of the copy is stopped and the copy is deleted

The report is written in outputs/live_check/live_merge_test.txt.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import fresh_clone_test as fc  # the helpers of the fresh-clone test: run a command, compare results, delete a folder

ROOT = fc.ROOT
COPY = ROOT / ".cache" / "live_merge"
REPORT = ROOT / "outputs" / "live_check" / "live_merge_test.txt"
PORT = fc.CLONE_PORT
LIVE_FOLDER = ROOT / "data" / "live_check"
fc.CLONE = COPY
say, section = fc.say, fc.section
servers: list[subprocess.Popen] = []  # the storage of the copy, so that it is stopped even after an error

# freeze_live() as it is, except the network: the file is read from the disk and keeps NASA's date (it is in its name)
FREEZE = """
import importlib, sys
from datetime import datetime, timezone
from pathlib import Path
sys.path[:0] = ["scripts", "src"]
dl = importlib.import_module("01_download_data")
saved, fetch = Path(sys.argv[1]), dl._fetch
def from_disk(url, target):
    stamp = datetime.strptime(saved.stem.rsplit("__", 1)[1], "%Y%m%dT%H%MZ").replace(tzinfo=timezone.utc)
    return {**fetch(saved.as_uri(), target), "nasa_last_modified": stamp}
dl._fetch = from_disk
dl.freeze_live(dl.settings().landing_dir)
"""

# our own counts, read in the tables: they do not use the numbers printed by the pipeline
COUNTS = """
import json, sys
sys.path.insert(0, "src")
from lakehouse import storage
con = storage.connect()
for name, table in (("s", "silver/detections"), ("b", "bronze/fire_detections"), ("g", "gold/daily_activity")):
    storage.register(con, name, table)
def rows(sql):
    return con.execute(sql).fetchall()
print(json.dumps({
    "bronze rows": rows("SELECT count(*) FROM b")[0][0],
    "silver rows": rows("SELECT count(*) FROM s")[0][0],
    "silver IDs, each counted once": rows("SELECT count(DISTINCT detection_id) FROM s")[0][0],
    "silver": {m: n for m, n in rows("SELECT month, count(*) FROM s GROUP BY 1")},
    "gold": {m: int(n) for m, n in rows("SELECT month, sum(detections) FROM g GROUP BY 1")},
    "live": {b: n for b, n in rows("SELECT _batch_id, count(*) FROM s WHERE _batch_id LIKE 'nrt_%' GROUP BY 1 ORDER BY 1")},
}))
"""


def run(*args: str, timeout: int = 1800) -> tuple[int, str, float]:
    return fc.run([sys.executable, *args], cwd=COPY, timeout=timeout)


def numbers(pattern: str, text: str) -> list[int]:
    found = re.search(pattern, text)
    return [int(n.replace(",", "")) for n in found.groups()] if found else []


def counts() -> dict:
    code, output, _ = run("-c", COUNTS)
    if code:
        raise RuntimeError("our own counts failed: " + output[-800:])
    return json.loads(output.strip().splitlines()[-1])


def start_storage(log) -> bool:
    servers.append(subprocess.Popen([sys.executable, "scripts/start_storage.py"], cwd=COPY, stdout=log, stderr=subprocess.STDOUT,
                                    env=dict(os.environ, PYTHONIOENCODING="utf-8")))
    for _ in range(40):                       # the bucket is created a few seconds after the port opens
        time.sleep(3)
        if fc.port_answers(PORT) and run("scripts/00_check_env.py")[0] == 0:
            return True
    return False


def stop_storage(server) -> None:
    pid_file = COPY / "storage_data" / "weed.pid"
    weed = pid_file.read_text(encoding="utf-8").strip() if pid_file.exists() else ""
    if os.name == "nt":
        for pid in filter(str.isdigit, (str(server.pid), weed)):
            subprocess.run(["taskkill", "/PID", pid, "/T", "/F"], capture_output=True)
    else:
        server.terminate()
    try:
        server.wait(timeout=30)
    except subprocess.TimeoutExpired:
        server.kill()
    time.sleep(3)


def test(second: Path, log) -> bool:
    """The steps of the test. True when every check is right."""
    section("1. A real clone from GitHub")
    url = subprocess.run(["git", "remote", "get-url", "origin"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    code, output, seconds = fc.run(["git", "clone", "--quiet", url, str(COPY)], cwd=ROOT)
    say(f"repository: {re.sub(r'//[^/@]*@', '//', url)}")
    say(f"git clone from GitHub: {'OK' if code == 0 else 'FAILED'} in {seconds:.0f} s")
    if code:
        say(output[-800:])
        return False
    commit = subprocess.run(["git", "log", "-1", "--format=%h %s"], cwd=COPY, capture_output=True, text=True, encoding="utf-8")
    say(f"commit tested: {commit.stdout.strip()}")
    came_with = [f for f in (COPY / "outputs").rglob("*") if f.is_file()]
    for f in came_with:
        f.unlink()
    say(f"our proof files came with the clone: {len(came_with)} files, deleted in the copy now. The copy writes its own")

    section(f"2. A new .env with another S3 port ({PORT}), the storage, the raw files")
    say(f"make_env.py: {fc.last_line(run('scripts/make_env.py')[1])}")
    env_file = COPY / ".env"
    env_file.write_text(re.sub(r"(S3_ENDPOINT=http://localhost:)\d+", rf"\g<1>{PORT}", env_file.read_text(encoding="utf-8")), encoding="utf-8")
    ready = start_storage(log)
    say(f"storage of the copy answers on port {PORT}: {ready}")
    if not ready:
        return False
    target = COPY / "data" / "landing" / "std"
    target.mkdir(parents=True, exist_ok=True)
    yearly = sorted((ROOT / "data" / "landing" / "std").glob("*.csv"))
    for csv in yearly:
        shutil.copy2(csv, target / csv.name)
    code, output, _ = run("scripts/01_download_data.py", "--verify")
    say(f"{len(yearly)} yearly files copied from this project, NOT downloaded again: {fc.last_line(output)}")
    ok = code == 0 and "All files match the manifest" in output

    section("3. The golden run in the copy: is it the same lakehouse as ours?")
    code, output, _ = run("scripts/golden_run.py", "--yes", timeout=3600)
    say(next((x for x in output.splitlines() if re.match(r"\d+ of \d+ steps run", x)), "no summary line found"))
    say(fc.last_line(output))
    if code or "GOLDEN RUN OK" not in output:
        say(output[-2500:])
        return False
    ok = fc.compare_results() and ok

    section("4. The forecast, written before the second file is loaded (tools/compare_live_files.py)")
    code, output, _ = run("tools/compare_live_files.py", str(second))
    forecast = numbers(r"inserted ([\d,]+) \| updated ([\d,]+) \| unchanged ([\d,]+) \| rejected by the rules ([\d,]+)", output)
    say("forecast: " + " | ".join(f"{w} {n:,}" for w, n in zip(("inserted", "updated", "unchanged", "rejected"), forecast)))
    if len(forecast) != 4:
        say(output[-1200:])
        return False
    before = counts()

    section("5. The second live file enters the landing zone of the copy")
    folder = second.parent.relative_to(ROOT).as_posix() if second.is_relative_to(ROOT) else second.parent.name
    say(f"read from the disk ({folder}/), NOT downloaded again: it was downloaded from NASA before")
    code, output, _ = run("-c", FREEZE, str(second))
    for line in output.splitlines():
        if line.strip() and not re.search(r"asking NASA|MB of", line):      # the messages of a download
            say(line)
    verify = fc.last_line(run("scripts/01_download_data.py", "--verify")[1])
    say(f"01_download_data.py --verify: {verify}")
    ok = ok and code == 0 and "Frozen:" in output and "All files match" in verify

    section("6. The real MERGE: python scripts/run_pipeline.py")
    code, output, seconds = run("scripts/run_pipeline.py")
    for line in output.splitlines():
        if re.match(r"\[|  (rows|valid|check|months|gold/|table version)|BATCH|PIPELINE", line):
            say(line)
    real = numbers(r"valid rows: [\d,]+ \(inserted ([\d,]+), updated ([\d,]+), unchanged ([\d,]+)\) \| rows in quarantine: ([\d,]+)", output)
    merged = bool(re.search(r"\[silver\] batch \S+ .*->  MERGE", output))
    equal = real == forecast
    say()
    say(f"silver used MERGE: {merged} | time of the whole command: {seconds:.0f} s")
    say("real MERGE: " + " | ".join(f"{w} {n:,}" for w, n in zip(("inserted", "updated", "unchanged", "rejected"), real)))
    say(f"the real MERGE gives the numbers of the forecast: {equal}")
    if code:
        say(output[-2500:])
    ok = ok and code == 0 and "PIPELINE OK" in output and merged and equal
    if not ok:
        return False

    section("7. Our own counts in the tables, before and after")
    after = counts()
    say(f"{'':<32}{'before':>12}{'after':>12}{'difference':>12}")
    for name in ("bronze rows", "silver rows", "silver IDs, each counted once"):
        say(f"{name:<32}{before[name]:>12,}{after[name]:>12,}{after[name] - before[name]:>+12,}")
    touched = sorted(m for m in after["silver"] if after["silver"][m] != before["silver"].get(m))
    others = [m for m in after["gold"] if m not in touched]
    checks = {
        "silver holds each detection once": after["silver rows"] == after["silver IDs, each counted once"],
        "silver grew by the inserted rows only": after["silver rows"] - before["silver rows"] == real[0],
        "bronze keeps every row of both live files": after["bronze rows"] - before["bronze rows"] == sum(real),
        f"gold = silver for every month ({len(after['gold'])} months)": after["gold"] == after["silver"],
        f"the {len(others)} months that the file does not touch are the same as before":
            all(after["gold"][m] == before["gold"].get(m) for m in others),
    }
    for name, value in checks.items():
        say(f"{name}: {value}")
    say(f"month touched: {', '.join(touched)} | silver rows by live batch: " + " | ".join(f"{b} {n:,}" for b, n in after["live"].items()))
    again = fc.last_line(run("scripts/run_pipeline.py")[1])
    say(f"run_pipeline.py again: {again}")
    quality, lineage = run("scripts/08_quality_report.py"), run("scripts/09_trace_lineage.py")
    say(f"quality report with the new batch: {fc.last_line(quality[1])} | lineage trace: {fc.last_line(lineage[1])}")
    return ok and all(checks.values()) and "up to date" in again and quality[0] == 0 and lineage[0] == 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", nargs="?", help="the second live file (default: the newest one in data/live_check/)")
    parser.add_argument("--keep", action="store_true", help="do not delete the copy at the end")
    args = parser.parse_args()
    saved = sorted(LIVE_FOLDER.glob("J1_*Z.csv"))
    if not args.file and not saved:
        print("No file in data/live_check/. It is in Git: get it back with  git checkout -- data/live_check")
        return 2
    second = Path(args.file or saved[-1]).resolve()
    if not second.is_file() or not re.search(r"__\d{8}T\d{4}Z$", second.stem):
        print(f"Not a saved live file: {second.name}. Its name must end with NASA's date, as compare_live_files.py writes it.")
        return 2
    if fc.port_answers(8333) or fc.port_answers(PORT):
        print(f"A storage server answers on port 8333 or {PORT}. Stop it first (Ctrl+C in its terminal).")
        return 2
    if not fc.remove_tree(COPY):
        print("The old copy could not be deleted: .cache/live_merge/")
        return 2
    os.environ.update(GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")      # never wait for a password

    started, ok = time.perf_counter(), False
    say("LIVE MERGE TEST - a second live file of NASA, loaded in a separate copy of the project")
    say(f"# run on {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC | second file: {second.name}")
    COPY.parent.mkdir(parents=True, exist_ok=True)
    log = open(ROOT / ".cache" / "live_merge_storage.log", "w", encoding="utf-8")
    try:
        ok = test(second, log)
    except Exception as error:                # the report must say what stopped the test
        say(f"THE TEST STOPPED: {type(error).__name__}: {error}")
    finally:
        section("8. Clean up")
        for server in servers:
            stop_storage(server)
            say(f"storage of the copy stopped: {not fc.port_answers(PORT)}")
        log.close()
        say("copy kept in .cache/live_merge/ (option --keep)" if args.keep else f"copy deleted: {fc.remove_tree(COPY)}")
        say(f"\ntotal time of the test: {(time.perf_counter() - started) / 60:.1f} minutes")
        say("LIVE MERGE TEST OK" if ok else "LIVE MERGE TEST NOT OK")
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text("# tools/live_merge_test.py\n" + "\n".join(fc.lines) + "\n", encoding="utf-8", newline="\n")
        print(f"(saved in {REPORT.relative_to(ROOT).as_posix()})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
