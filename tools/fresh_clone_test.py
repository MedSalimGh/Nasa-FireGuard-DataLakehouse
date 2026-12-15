"""Fresh clone test: can another person rebuild the project from the repository alone?

    python tools/fresh_clone_test.py            # about 9 minutes
    python tools/fresh_clone_test.py --keep     # do not delete the clone at the end (to look inside)

Stop the storage of this project first (Ctrl+C in its terminal): two SeaweedFS servers cannot share
their internal ports. Start it again after the test.

What it does, in a second copy of the project made with "git clone" in .cache/fresh_clone/ (inside this folder):
  1. git clone of the last commit. The proof files of outputs/ come with the clone (they are committed):
     they are deleted in the clone at once, so every file compared in step 7 is written by the clone itself
  2. a new Python environment, then pip install -r requirements.txt (the packages are downloaded again)
  3. a new .env (other random keys) with ANOTHER S3 port, 8334: it also tests the port setting
  4. the storage server of the clone, then 00_check_env.py
  5. the three yearly files are COPIED from this project (336 MB), not downloaded again, then checked
     against the manifest of the clone (SHA-256). So the download itself is not tested here.
  6. golden_run.py --yes
  7. the results of the clone are compared with the results of this project: the 7 result files, the
     tables of the catalog, then every proof file (.txt and .md) line by line, with every differing line shown
  8. three commands of the runbook (docs/RUNBOOK.md) that the golden run does not use
  9. the commands of the video script (docs/video_script.md): first the shots on the full lakehouse,
     then the lakehouse is emptied and the "new batch" shot is replayed
 10. the storage of the clone is stopped and the clone is deleted

The report is written in outputs/fresh_clone/fresh_clone_test.txt.
"""
from __future__ import annotations

import argparse
import difflib
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLONE = ROOT / ".cache" / "fresh_clone"
REPORT = ROOT / "outputs" / "fresh_clone" / "fresh_clone_test.txt"
CLONE_PORT = 8334
LIVE_BATCH = "nrt_20261214T0042"

lines: list[str] = []


def say(text: str = "") -> None:
    print(text, flush=True)
    lines.append(text)


def section(title: str) -> None:
    say()
    say(f"--- {title} " + "-" * max(3, 96 - len(title)))


def port_answers(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(1.0)
        return s.connect_ex(("127.0.0.1", port)) == 0


def clone_python() -> Path:
    return CLONE / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(command: list[str], cwd: Path = CLONE, timeout: int = 1800) -> tuple[int, str, float]:
    """Run one command. Return the exit code, the output and the seconds."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PIP_DISABLE_PIP_VERSION_CHECK="1")
    env.pop("VIRTUAL_ENV", None)
    start = time.perf_counter()
    done = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout)
    return done.returncode, (done.stdout or "") + (done.stderr or ""), time.perf_counter() - start


def last_line(text: str) -> str:
    kept = [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("(saved in")]
    return kept[-1][:110] if kept else ""


def script(*args: str) -> list[str]:
    return [str(clone_python()), *args]


def remove_tree(path: Path) -> bool:
    def writable(function, name, _error):          # Git marks its object files read-only
        try:
            os.chmod(name, stat.S_IWRITE)
            function(name)
        except OSError:
            pass                                   # still in use: the next try will take it
    handler = {"onexc": writable} if sys.version_info >= (3, 12) else {"onerror": writable}
    for _ in range(8):
        if not path.exists():
            return True
        shutil.rmtree(path, **handler)
        time.sleep(2)
    return not path.exists()


def megabytes(path: Path) -> int:
    total = 0
    for folder, _, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(folder, name))
            except OSError:
                pass
    return round(total / 1_000_000)


def normal(line: str) -> str:
    """One proof line without what changes at every run: times, dates, file names, sizes."""
    line = re.sub(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2})?(\.\d+)?( UTC|Z|\+00:00)?", "<time>", line)
    line = re.sub(r"\b\d{2}-\d{2} \d{2}:\d{2}:\d{2}\b", "<time>", line)
    line = re.sub(r"part-\d+-[0-9a-f-]{8,}[\w.\-]*", "<file>", line)
    line = re.sub(r"\b\d[\d,]*(\.\d+)? ?(ms|s|seconds|minutes)\b", "<duration>", line)
    line = re.sub(r"\b(\w*_time_ms) +[\d,]+", r"\1 <duration>", line)
    line = re.sub(r'"(timestamp|\w*_time_ms|\w*TimeMs)": ?\d+', r'"\1": <n>', line)
    line = re.sub(r"\b\d{8}T\d{6}\w*", "<run>", line)
    return re.sub(r"\s+", " ", line).strip()


def catalog_facts(folder: Path) -> dict[str, tuple[str, ...]]:
    """table -> (rows, files, version, columns), read in the table "Tables found" of catalog_run.txt."""
    facts = {}
    for line in (folder / "catalog" / "catalog_run.txt").read_text(encoding="utf-8").splitlines():
        cells = line.split()
        if len(cells) == 8 and cells[0] in ("bronze", "silver", "gold", "meta"):
            facts[cells[1]] = (cells[2], cells[4], cells[6], cells[7])
    return facts


def compare_results() -> bool:
    mine, theirs = ROOT / "outputs", CLONE / "outputs"
    same_csv = total_csv = 0
    for csv in sorted((mine / "scenarios").glob("S*.csv")) + [mine / "governance" / "quality_matrix.csv"]:
        total_csv += 1
        other = theirs / csv.relative_to(mine)
        equal = other.exists() and csv.read_text(encoding="utf-8").split() == other.read_text(encoding="utf-8").split()
        same_csv += equal
        if not equal:
            say(f"   {'DIFFERENT' if other.exists() else 'NOT WRITTEN BY THE CLONE'}: {csv.relative_to(mine).as_posix()}")
    say(f"result files with the same content (6 scenario CSV files + the quality matrix): {same_csv} of {total_csv}")

    a, b = catalog_facts(mine), catalog_facts(theirs)
    same_tables = sum(a[t] == b.get(t) for t in a)
    for table in a:
        if a[table] != b.get(table):
            say(f"   DIFFERENT: {table}: here {a[table]}, clone {b.get(table)}")
    say(f"tables with the same rows, files, version and columns in the catalog: {same_tables} of {len(a)}")

    files = changed = 0
    examples: list[str] = []
    not_written: list[str] = []
    for proof in sorted(list(mine.rglob("*.txt")) + list(mine.rglob("*.md"))):
        rel = proof.relative_to(mine).as_posix()
        other = theirs / rel
        if rel.startswith(("setup/", "fresh_clone/", "golden_run/", "pipeline/", "run/")):
            continue        # logs with the times of each step; the pipeline files and the memory log grow at each run
        if not other.exists():
            not_written.append(rel)     # our copy was deleted in the clone, and the golden run does not write this file
            continue
        files += 1
        left = [normal(x) for x in proof.read_text(encoding="utf-8", errors="replace").splitlines()]
        right = [normal(x) for x in other.read_text(encoding="utf-8", errors="replace").splitlines()]
        diff = [d for d in difflib.unified_diff(left, right, lineterm="", n=0) if d[:1] in "+-" and d[:3] not in ("+++", "---")]
        changed += len(diff)
        examples += [f"   {rel}: {d[:150]}" for d in diff]
    say(f"proof files compared line by line (times, dates and file names ignored): {files} files, {changed} lines differ")
    say(f"proof files of this project that the golden run does not write, so not compared: {len(not_written)}"
        + (" (" + ", ".join(not_written) + ")" if not_written else ""))
    if examples:
        say("every line that differs is listed here (cut at 150 characters). Expected kinds: sizes in MB (a Parquet")
        say("file is not byte for byte the same at each write), the name of a file in an error message, and in")
        say("demo 6 the name of the fastest state, because it follows the measured times:")
        for example in examples:
            say(example)
    return same_csv == total_csv and same_tables == len(a)


def try_runbook() -> bool:
    """Three commands of docs/RUNBOOK.md that the golden run does not use. They only read."""
    good = True
    say(f"{'command':<78} {'seconds':>7}  result  last line")
    for command in (["scripts/inspect_table.py", "--list"],
                    ["scripts/inspect_table.py", "gold/type_monthly", "--version", "37", "--rows", "5"],
                    ["scripts/09_trace_lineage.py", "--month", "2024-10", "--type", "0"]):
        code, output, seconds = run(script(*command))
        good = good and code == 0
        say(f"{'python ' + ' '.join(command):<78} {seconds:>7.1f}  {'OK' if code == 0 else 'FAILED':<6}  {last_line(output)}")
        if code:
            say(output[-800:])
    return good


def rehearse_video() -> bool:
    """Replay the commands of docs/video_script.md: first the shots on the full lakehouse, then the 'new batch' shot."""
    steps = [
        ("shot 4", ["scripts/05_run_scenarios.py", "--only", "S1"], "SCENARIOS OK"),
        ("shot 5", ["scripts/05_run_scenarios.py", "--only", "S6"], "SCENARIOS OK"),
        ("shot 5", ["scripts/06_demo_5_history.py"], "DEMO 5 OK"),
        ("shot 6", ["scripts/08_quality_report.py"], "QUALITY REPORT OK"),
        ("shot 6", ["scripts/09_trace_lineage.py"], "LINEAGE TRACE OK"),
        ("before shot 3", ["scripts/reset_lakehouse.py", "--yes"], None),
        ("before shot 3", ["scripts/run_pipeline.py", "--batch", LIVE_BATCH], "PIPELINE OK"),
        ("shot 3", ["scripts/run_pipeline.py", "--list"], None),
        ("shot 3", ["scripts/run_pipeline.py", "--batch", "std_2025"], "PIPELINE OK"),
        ("shot 3", ["scripts/06_demo_1_schema_evolution.py"], "DEMO 1 OK"),
    ]
    good = True
    say(f"{'shot':<14} {'command':<56} {'seconds':>7}  result  last line")
    for shot, command, must_contain in steps:
        code, output, seconds = run(script(*command))
        ok = code == 0 and (must_contain is None or must_contain in output)
        good = good and ok
        say(f"{shot:<14} {'python ' + ' '.join(command):<56} {seconds:>7.1f}  {'OK' if ok else 'FAILED':<6}  {last_line(output)}")
        if "--batch" in command and "std_2025" in command:
            for wanted in ("NEW columns added to the table", "columns of the table now"):
                found = [x.strip() for x in output.splitlines() if wanted in x]
                say(f"{'':<14}   the line to show: {found[0][:120] if found else 'NOT FOUND: ' + wanted}")
                good = good and bool(found)
    return good


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--keep", action="store_true", help="do not delete the clone at the end")
    args = parser.parse_args()
    started = time.perf_counter()
    ok = True
    storage = log = None

    say("FRESH CLONE TEST - a second copy of the project, rebuilt from the repository alone")
    say(f"# run on {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC | {sys.platform} | Python {sys.version.split()[0]}")

    main_port = 8333
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines() if (ROOT / ".env").exists() else []:
        if line.startswith("S3_ENDPOINT=") and line.rsplit(":", 1)[-1].isdigit():
            main_port = int(line.rsplit(":", 1)[-1])
    if port_answers(main_port):
        print(f"The storage of this project still answers on port {main_port}. Stop it first (Ctrl+C in its terminal).")
        return 2
    if port_answers(CLONE_PORT):
        print(f"Port {CLONE_PORT} is already used by another program. The test needs it.")
        return 2

    try:
        section("1. git clone of the last commit")
        commit = subprocess.run(["git", "log", "-1", "--format=%h %s"], cwd=ROOT, capture_output=True, text=True,
                                encoding="utf-8").stdout.strip()
        dirty = [x for x in subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True,
                                           encoding="utf-8").stdout.splitlines() if x.strip()]
        say(f"commit tested: {commit}")
        say(f"files changed in this project and not committed (they are NOT in the clone): {len(dirty)}")
        if not remove_tree(CLONE):
            say("The old clone folder could not be deleted.")
            return 2
        CLONE.parent.mkdir(parents=True, exist_ok=True)
        code, output, seconds = run(["git", "clone", "--quiet", "--no-hardlinks", str(ROOT), str(CLONE)], cwd=ROOT)
        tracked = subprocess.run(["git", "ls-files"], cwd=CLONE, capture_output=True, text=True, encoding="utf-8").stdout.split("\n")
        say(f"git clone: {'OK' if code == 0 else 'FAILED'} in {seconds:.0f} s | {len([t for t in tracked if t])} files in the clone")
        say(f"not in the clone, as planned: .env, .venv, storage_data, the 3 yearly files -> "
            f"{not any((CLONE / p).exists() for p in ('.env', '.venv', 'storage_data', 'data/landing/std'))}")
        if code:
            say(output[-800:])
            return 1
        came_with = [f for f in (CLONE / "outputs").rglob("*") if f.is_file()]
        for f in came_with:
            f.unlink()
        left = sum(1 for f in (CLONE / "outputs").rglob("*") if f.is_file())
        say(f"our proof files came with the clone (outputs/ is committed): {len(came_with)} files, deleted in the clone "
            f"now -> {left} left")
        say("so every result or proof file compared in section 7 is written by the clone itself")
        if left:
            return 1

        section("2. A new Python environment, then pip install -r requirements.txt")
        code, output, seconds = run([sys.executable, "-m", "venv", str(CLONE / ".venv")], cwd=ROOT)
        say(f"python -m venv .venv: {'OK' if code == 0 else 'FAILED'} in {seconds:.0f} s")
        code, output, seconds = run(script("-m", "pip", "install", "--no-cache-dir", "-r", "requirements.txt"))
        say(f"pip install --no-cache-dir -r requirements.txt: {'OK' if code == 0 else 'FAILED'} in {seconds:.0f} s "
            f"(packages downloaded again from pypi.org)")
        if code:
            say(output[-1500:])
            return 1

        section(f"3. A new .env, with another S3 port ({CLONE_PORT})")
        code, output, _ = run(script("scripts/make_env.py"))
        env_file = CLONE / ".env"
        text = env_file.read_text(encoding="utf-8")
        env_file.write_text(re.sub(r"(S3_ENDPOINT=http://localhost:)\d+", rf"\g<1>{CLONE_PORT}", text), encoding="utf-8")
        say(f"make_env.py: {last_line(output)}")
        say(f"S3_ENDPOINT changed by hand to http://localhost:{CLONE_PORT} (the keys are not shown)")

        section("4. The storage server of the clone, then the environment check")
        log = open(CLONE / "storage_server.log", "w", encoding="utf-8")
        storage = subprocess.Popen(script("scripts/start_storage.py"), cwd=CLONE, stdout=log, stderr=subprocess.STDOUT,
                                   env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        answered = False
        for _ in range(40):
            time.sleep(3)
            if port_answers(CLONE_PORT):
                answered = True
                break
        say(f"storage of the clone answers on port {CLONE_PORT}: {answered}")
        code, output = 1, ""
        for _ in range(10):                      # the bucket is created a few seconds after the port opens
            code, output, _ = run(script("scripts/00_check_env.py"))
            if code == 0:
                break
            time.sleep(4)
        say(f"00_check_env.py: {last_line(output)}")
        if code:
            say(output[-1500:])
            return 1

        section("5. The three yearly files: copied, then checked against the manifest of the clone")
        target = CLONE / "data" / "landing" / "std"
        target.mkdir(parents=True, exist_ok=True)
        copied = 0
        for csv in sorted((ROOT / "data" / "landing" / "std").glob("*.csv")):
            shutil.copy2(csv, target / csv.name)
            copied += 1
        say(f"{copied} files copied from this project ({megabytes(target)} MB). They were NOT downloaded again:")
        say("the download step itself (python scripts/01_download_data.py --yearly) is not tested by this run.")
        code, output, _ = run(script("scripts/01_download_data.py", "--verify"))
        say(f"01_download_data.py --verify: {last_line(output)}")
        say("(the frozen live file and the manifest come from Git: their checksums survive the clone)")
        ok = ok and code == 0 and "All files match the manifest" in output

        section("6. The golden run in the clone")
        code, output, seconds = run(script("scripts/golden_run.py", "--yes"), timeout=3600)
        summary = [x for x in output.splitlines() if re.match(r"\d+ of \d+ steps run", x)]
        say(summary[0] if summary else "no summary line found")
        say(last_line(output))
        ok = ok and code == 0 and "GOLDEN RUN OK" in output
        if code:
            say(output[-2500:])
            return 1
        memory = (CLONE / "outputs" / "run" / "memory.txt").read_text(encoding="utf-8").strip().splitlines()[-1]
        say("memory line of the pipeline in the clone: " + memory.split("|", 1)[-1].strip())
        say(f"folder sizes of the clone after one full rebuild, in MB: .venv {megabytes(CLONE / '.venv'):,} | "
            f"data {megabytes(CLONE / 'data'):,} | storage_data {megabytes(CLONE / 'storage_data'):,} | "
            f"whole clone {megabytes(CLONE):,}")
        say(f"storage_data of this project, after several rebuilds, in MB: {megabytes(ROOT / 'storage_data'):,} "
            f"(the storage server gives the space of deleted files back later, with no command from us; we did not study when)")

        section("7. Same results as this project?")
        ok = compare_results() and ok

        section("8. Three commands of the runbook that the golden run does not use")
        runbook = try_runbook()
        say(f"every one of these commands ran without error: {runbook}")
        ok = ok and runbook

        section("9. The commands of the video script, replayed in the clone")
        video = rehearse_video()
        say(f"every command of the video script ran without error: {video}")
        ok = ok and video
    finally:
        section("10. Clean up")
        if storage is not None:
            pid_file = CLONE / "storage_data" / "weed.pid"
            weed = pid_file.read_text(encoding="utf-8").strip() if pid_file.exists() else None
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(storage.pid), "/T", "/F"], capture_output=True)
                if weed and weed.isdigit():
                    subprocess.run(["taskkill", "/PID", weed, "/T", "/F"], capture_output=True)
            else:
                storage.terminate()
            try:
                storage.wait(timeout=30)
            except subprocess.TimeoutExpired:
                storage.kill()
            time.sleep(3)
            say(f"storage of the clone stopped: {not port_answers(CLONE_PORT)}")
        if log is not None:
            log.close()                            # Windows cannot delete a file that this program still holds open
        if args.keep:
            say(f"clone kept in {CLONE.relative_to(ROOT).as_posix()}/ (option --keep)")
        else:
            deleted = remove_tree(CLONE)
            say(f"clone deleted: {deleted}" + ("" if deleted else f" -> delete the folder {CLONE.relative_to(ROOT).as_posix()}/ by hand"))
        say()
        say(f"total time of the test: {(time.perf_counter() - started) / 60:.1f} minutes")
        say("FRESH CLONE TEST OK" if ok else "FRESH CLONE TEST NOT OK")
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text("# tools/fresh_clone_test.py\n" + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        print(f"(saved in {REPORT.relative_to(ROOT).as_posix()})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
