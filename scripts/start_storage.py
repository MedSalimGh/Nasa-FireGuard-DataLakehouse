"""Step 0.3 - Start the local object storage: SeaweedFS 4.48, mode "mini" (one process).

    python scripts/start_storage.py

Keep this terminal open. Stop the server with Ctrl+C.
The data stays in the folder STORAGE_DIR (storage_data/), so it survives a restart.

The command of the course is:   weed mini -dir=./data -bucket=lakehouse
We add a few options, for safety:
    -ip=127.0.0.1 -ip.bind=127.0.0.1   answer this laptop only, not the network
    -master.telemetry=false            send no usage statistics to the outside
    -admin.ui=false -webdav=false      no extra services that we do not use
    -s3.port.iceberg=0 -s3.port.lance=0
The S3 keys come from .env, through the variables AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse.config import settings  # noqa: E402


def find_weed() -> str:
    name = "weed.exe" if os.name == "nt" else "weed"
    beside_python = Path(sys.executable).parent / name
    if beside_python.exists():
        return str(beside_python)
    found = shutil.which("weed")
    if found:
        return found
    raise SystemExit("Program 'weed' not found. Install it:  pip install seaweedfs-bin==4.48")


def main() -> int:
    s = settings(require_keys=True)
    s.storage_dir.mkdir(parents=True, exist_ok=True)
    port = urlparse(s.endpoint).port or 8333
    command = [
        find_weed(),
        "mini",
        f"-dir={s.storage_dir.relative_to(ROOT)}",
        f"-bucket={s.bucket}",
        f"-s3.port={port}",
        "-ip=127.0.0.1",
        "-ip.bind=127.0.0.1",
        "-master.telemetry=false",
        "-admin.ui=false",
        "-webdav=false",
        "-s3.port.iceberg=0",
        "-s3.port.lance=0",
    ]
    env = dict(os.environ, AWS_ACCESS_KEY_ID=s.access_key, AWS_SECRET_ACCESS_KEY=s.secret_key)
    print("Starting:", " ".join(["weed"] + command[1:]))
    print(f"S3 endpoint: {s.endpoint}   (stop with Ctrl+C)")
    process = subprocess.Popen(command, cwd=ROOT, env=env)
    (s.storage_dir / "weed.pid").write_text(str(process.pid), encoding="utf-8")
    try:
        return process.wait()
    except KeyboardInterrupt:
        process.terminate()
        process.wait(timeout=30)
        print("Storage stopped.")
        return 0
    finally:
        try:
            (s.storage_dir / "weed.pid").unlink()
        except OSError:
            pass


if __name__ == "__main__":
    sys.exit(main())
