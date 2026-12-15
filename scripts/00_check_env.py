"""Step 0 - Check the environment: versions, settings, object storage, one Delta round trip.

    python scripts/00_check_env.py              all checks (prints ENV OK at the end)
    python scripts/00_check_env.py --versions   only the versions
    python scripts/00_check_env.py --settings   only the settings (secrets hidden)
    python scripts/00_check_env.py --storage    only the object storage
"""
from __future__ import annotations

import argparse
import importlib.metadata as metadata
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse import config  # noqa: E402
from lakehouse.proof import proof_file  # noqa: E402

IMPOSED = {"deltalake": "1.6.6", "duckdb": "2.0.0", "pyarrow": "26.0.1", "seaweedfs-bin": "4.48"}


def check_versions() -> bool:
    ok = True
    version = sys.version.split()[0]
    python_ok = (3, 11) <= sys.version_info[:2] <= (3, 13)
    print(f"python         {version:<10} {'OK' if python_ok else 'NOT 3.11 to 3.13'}")
    ok &= python_ok
    for package, wanted in IMPOSED.items():
        try:
            found = metadata.version(package)
        except metadata.PackageNotFoundError:
            found = "missing"
        good = found == wanted
        ok &= good
        print(f"{package:<14} {found:<10} {'OK' if good else 'WANTED ' + wanted}")
    try:
        from start_storage import find_weed  # the same search as the start script

        text = subprocess.run([find_weed(), "version"], capture_output=True, text=True, timeout=30).stdout.strip()
        print(f"weed           {text.splitlines()[0] if text else '(no answer)'}")
    except (SystemExit, OSError, subprocess.SubprocessError) as error:
        print(f"weed           not found ({error})")
        ok = False
    print("VERSIONS OK" if ok else "VERSIONS NOT OK")
    return ok


def check_settings() -> bool:
    print(config.describe())
    s = config.settings()
    ok = bool(s.access_key and s.secret_key and s.access_key != "change-me")
    print("SETTINGS OK" if ok else "SETTINGS NOT OK: create .env with  python scripts/make_env.py")
    return ok


def check_storage() -> bool:
    import pyarrow.fs as pafs

    from lakehouse.storage import s3_filesystem

    s = config.settings(require_keys=True)
    fs = s3_filesystem()
    info = None
    for attempt in range(30):  # the server needs a few seconds to start
        try:
            info = fs.get_file_info(s.bucket)
            break
        except OSError:
            time.sleep(1)
    if info is None:
        print(f"STORAGE NOT OK: no answer from {s.endpoint}. Start it:  python scripts/start_storage.py")
        return False
    if info.type == pafs.FileType.NotFound:
        fs.create_dir(s.bucket)
        print(f"bucket '{s.bucket}' created")
    key = f"{s.bucket}/_check/hello.txt"
    with fs.open_output_stream(key) as out:  # PUT
        out.write(b"hello lakehouse")
    with fs.open_input_stream(key) as stream:  # GET
        content = stream.read()
    listed = [f.path for f in fs.get_file_info(pafs.FileSelector(f"{s.bucket}/_check"))]  # LIST
    fs.delete_file(key)  # DELETE
    gone = fs.get_file_info(key).type == pafs.FileType.NotFound
    print(f"endpoint {s.endpoint} | bucket '{s.bucket}'")
    print(f"PUT ok | GET ok ({content.decode()!r}) | LIST ok ({len(listed)} object) | DELETE ok ({gone})")

    # A wrong key must be refused: the storage is protected by the keys of .env
    from urllib.parse import urlparse

    url = urlparse(s.endpoint)
    stranger = pafs.S3FileSystem(access_key="wrong-key", secret_key="wrong-secret", endpoint_override=url.netloc,
                                 scheme=url.scheme, region=s.region)
    try:
        with stranger.open_output_stream(f"{s.bucket}/_check/stranger.txt") as out:
            out.write(b"x")
        refused = False
    except OSError:
        refused = True
    print(f"a wrong key is refused: {refused}")
    ok = content == b"hello lakehouse" and gone and refused
    print("STORAGE OK" if ok else "STORAGE NOT OK")
    return ok


def check_delta_round_trip() -> bool:
    import pyarrow as pa

    from lakehouse import storage

    table = "_check/delta_round_trip"
    data = pa.table({"id": [1, 2, 3], "label": ["bronze", "silver", "gold"]})
    version = storage.write_table(table, data, mode="overwrite")
    con = storage.connect()
    storage.register(con, "t", table)
    rows = storage.query(con, "SELECT count(*), max(label) FROM t")
    fs = storage.s3_filesystem()
    fs.delete_dir(f"{config.settings().bucket}/{table}")
    ok = rows == [(3, "silver")]
    print(f"Delta table written (version {version}), read by DuckDB through Arrow: {rows} | cleaned up")
    print("DELTA ROUND TRIP OK" if ok else "DELTA ROUND TRIP NOT OK")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for flag in ("versions", "settings", "storage"):
        parser.add_argument(f"--{flag}", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT / "scripts"))
    if args.versions:
        return 0 if check_versions() else 1
    if args.settings:
        return 0 if check_settings() else 1
    if args.storage:
        return 0 if check_storage() else 1
    with proof_file("outputs/setup/check_env.txt"):
        results = []
        for title, check in (("1. Versions", check_versions), ("2. Settings", check_settings),
                             ("3. Object storage", check_storage), ("4. Delta round trip", check_delta_round_trip)):
            print(f"\n== {title}")
            results.append(check())
        ok = all(results)
        print("\nENV OK" if ok else "\nENV NOT OK")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
