"""The golden run: rebuild EVERYTHING from an empty lakehouse, with one command, and check every step.

    python scripts/golden_run.py            asks for a confirmation (the lakehouse is emptied first)
    python scripts/golden_run.py --yes      no question

Why? It proves that the project can be reproduced from the raw files alone:
empty lakehouse -> pipeline -> six demos -> scenarios -> governance -> one lab test. Every step must end with its "OK" line.
The raw files of the landing zone are never touched. The storage server must be running
(python scripts/start_storage.py, in another terminal).

Output: outputs/golden_run/summary.txt and one log file per step in outputs/golden_run/
"""
from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse.config import settings  # noqa: E402
from lakehouse.proof import print_table, proof_file  # noqa: E402

# (name, script and arguments, text that the output must contain)
STEPS = [
    ("empty the lakehouse", ["reset_lakehouse.py", "--yes"], None),
    ("check the raw files", ["01_download_data.py", "--verify"], None),
    ("pipeline, all real batches", ["run_pipeline.py"], "PIPELINE OK"),
    ("pipeline again (idempotence)", ["run_pipeline.py"], "up to date"),
    ("check bronze", ["02_bronze_ingest.py"], None),
    ("check silver", ["03_silver_transform.py"], "SILVER OK"),
    ("check gold", ["04_gold_aggregate.py"], "GOLD OK"),
    ("gold: one month alone", ["04_gold_aggregate.py", "--month", "2025-02"], "Only the partition 2025-02 was rewritten: True"),
    ("demo 1 schema evolution", ["06_demo_1_schema_evolution.py"], "DEMO 1 OK"),
    ("build the SIMULATED correction", ["make_correction_batch.py"], None),
    ("demo 2 MERGE and audit", ["06_demo_2_merge_audit.py"], "DEMO 2 OK"),
    ("demo 4 CHECK constraint", ["06_demo_4_check_constraint.py"], "DEMO 4 OK"),
    ("demo 6 optimise", ["06_demo_6_optimize.py"], "DEMO 6 OK"),
    ("demo 3 erasure and VACUUM", ["06_demo_3_gdpr_erasure.py"], "DEMO 3 OK"),
    ("demo 5 history of silver", ["06_demo_5_history.py"], "DEMO 5 OK"),
    ("demo 5 history of bronze", ["06_demo_5_history.py", "--table", "bronze/fire_detections"], "DEMO 5 OK"),
    ("six scenarios", ["05_run_scenarios.py"], "SCENARIOS OK"),
    ("catalog", ["07_build_catalog.py"], "CATALOG OK"),
    ("quality report", ["08_quality_report.py"], "QUALITY REPORT OK"),
    ("lineage trace", ["09_trace_lineage.py"], "LINEAGE TRACE OK"),
    ("lab: concurrent writes", ["lab/concurrent_writes.py"], "CONCURRENCY LAB OK"),
]


def script_path(script: str) -> str:
    """A script of the folder scripts/, or a path from the project root when it names a folder (lab/...)."""
    return script if "/" in script else "scripts/" + script


def storage_is_up() -> bool:
    url = urlparse(settings().endpoint)
    try:
        with socket.create_connection((url.hostname, url.port or 80), timeout=3):
            return True
    except OSError:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--yes", action="store_true", help="do not ask for a confirmation")
    args = parser.parse_args()
    if not storage_is_up():
        print(f"The storage server does not answer at {settings().endpoint}.")
        print("Start it in another terminal:  python scripts/start_storage.py")
        return 1
    if not args.yes:
        answer = input("This EMPTIES the lakehouse and rebuilds it (about 5 minutes on our laptop). Raw files stay. Type yes to go on: ")
        if answer.strip().lower() != "yes":
            print("Stopped. Nothing was changed.")
            return 1
    logs = ROOT / "outputs" / "golden_run"
    logs.mkdir(parents=True, exist_ok=True)
    for old in logs.glob("*.log"):      # the logs of an earlier run would mix with the new ones
        old.unlink()
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    results, failed = [], False
    started = time.perf_counter()
    for number, (name, command, must_contain) in enumerate(STEPS, start=1):
        print(f"[{number:>2}/{len(STEPS)}] {name} ...", flush=True)
        t0 = time.perf_counter()
        run = subprocess.run([sys.executable, str(ROOT / script_path(command[0])), *command[1:]], cwd=ROOT, env=env,
                             capture_output=True, text=True, encoding="utf-8", errors="replace")
        seconds = time.perf_counter() - t0
        output = run.stdout + ("\n--- error output ---\n" + run.stderr if run.stderr.strip() else "")
        (logs / f"{number:02d}_{Path(command[0]).stem}{'_' + command[-1].replace('/', '_') if len(command) > 2 else ''}.log"
         ).write_text(output, encoding="utf-8", newline="\n")
        ok = run.returncode == 0 and (must_contain is None or must_contain in run.stdout)
        last_line = next((line for line in reversed(run.stdout.splitlines()) if line.strip() and not line.startswith("(saved")), "")
        results.append((number, name, "python " + " ".join([script_path(command[0]), *command[1:]]), f"{seconds:.1f}",
                        "OK" if ok else "FAILED", last_line[:60]))
        if not ok:
            failed = True
            print(f"     FAILED (exit code {run.returncode}). See outputs/golden_run/. Last lines:")
            print("\n".join("     " + line for line in output.splitlines()[-12:]))
            break
    total = time.perf_counter() - started
    with proof_file("outputs/golden_run/summary.txt"):
        print("GOLDEN RUN - rebuild everything from an empty lakehouse")
        print_table(["#", "step", "command", "seconds", "result", "last line of the step"], results, max_width=62)
        print(f"\n{len(results)} of {len(STEPS)} steps run in {total:.0f} seconds ({total / 60:.1f} minutes).")
        print("GOLDEN RUN NOT OK" if failed else "GOLDEN RUN OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
