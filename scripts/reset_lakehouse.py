"""Empty the lakehouse: delete every table of the bucket. The raw files of the landing zone stay.

    python scripts/reset_lakehouse.py          asks for a confirmation
    python scripts/reset_lakehouse.py --yes    no question

Use it before a clean rebuild (the "golden run"), or before the live demo of the video.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pyarrow.fs as pafs  # noqa: E402

from lakehouse.config import settings  # noqa: E402
from lakehouse.storage import s3_filesystem  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--yes", action="store_true", help="do not ask for a confirmation")
    args = parser.parse_args()
    bucket = settings(require_keys=True).bucket
    fs = s3_filesystem()
    folders = [f for f in fs.get_file_info(pafs.FileSelector(bucket)) if f.type == pafs.FileType.Directory]
    if not folders:
        print(f"The bucket '{bucket}' is already empty.")
        return 0
    print(f"This deletes every table of the bucket '{bucket}': " + ", ".join(f.base_name for f in folders))
    if not args.yes and input("Type yes to confirm: ").strip().lower() != "yes":
        print("Nothing deleted.")
        return 1
    for folder in folders:
        fs.delete_dir(folder.path)
        print(f"  deleted {folder.base_name}/")
    print("The lakehouse is empty. The raw files in the landing zone are untouched.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
