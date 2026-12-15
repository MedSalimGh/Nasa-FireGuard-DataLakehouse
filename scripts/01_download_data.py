"""Step 1.1 - Bring the raw NASA files into the landing zone.

    python scripts/01_download_data.py --live              freeze a copy of the live file (last 7 days)
    python scripts/01_download_data.py --yearly            download the checked years (default: 2025 2024 2023)
    python scripts/01_download_data.py --yearly --years 2025
    python scripts/01_download_data.py --yearly --accept-new   NASA republished a file: accept it in the manifest
    python scripts/01_download_data.py --verify            check every file against the manifest

Why "freeze"? NASA rebuilds the live file every 60 minutes and keeps 7 days only.
So we save our own copy. Its name holds NASA's date. The manifest keeps its size,
its SHA-256 checksum (a fingerprint of the file) and its row count.

The files need no account and no key. Source: NASA FIRMS (firms.modaps.eosdis.nasa.gov).
"""
from __future__ import annotations

import argparse
import hashlib
import ssl
import sys
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse import batches as B  # noqa: E402
from lakehouse.config import settings  # noqa: E402

USER_AGENT = "data-lakehouse-student-project/1.0 (python-urllib)"
CHUNK = 1024 * 1024


def _ssl_context() -> ssl.SSLContext:
    """Certificate checks stay ON. We only use the certifi list of trusted authorities."""
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _fetch(url: str, target: Path) -> dict:
    """Download url into target. Return size, checksum, row count, columns and NASA's date."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    sha = hashlib.sha256()
    size = 0
    newlines = 0
    first_line = b""
    last_byte = b""
    with urllib.request.urlopen(request, context=_ssl_context(), timeout=120) as response:
        last_modified = response.headers.get("Last-Modified")
        total = int(response.headers.get("Content-Length") or 0)
        with open(target, "wb") as out:
            while True:
                chunk = response.read(CHUNK)
                if not chunk:
                    break
                if size == 0:
                    first_line = chunk.split(b"\n", 1)[0]
                out.write(chunk)
                sha.update(chunk)
                size += len(chunk)
                newlines += chunk.count(b"\n")
                last_byte = chunk[-1:]
                if total:
                    print(f"\r  {size / 1e6:7.1f} MB of {total / 1e6:.1f} MB", end="", flush=True)
    print()
    lines = newlines + (0 if last_byte == b"\n" else 1)
    columns = first_line.decode("utf-8").strip().split(",")
    return {
        "bytes": size,
        "sha256": sha.hexdigest(),
        "rows": lines - 1,  # minus the header line
        "columns": columns,
        "n_columns": len(columns),
        "nasa_last_modified": parsedate_to_datetime(last_modified).astimezone(timezone.utc) if last_modified else None,
    }


def _file_facts(path: Path) -> tuple[int, str]:
    sha = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK), b""):
            sha.update(chunk)
    return path.stat().st_size, sha.hexdigest()


def _entry(batch: B.Batch, url: str, facts: dict, load_order: int) -> dict:
    return {
        "load_order": load_order,
        "batch_id": batch.batch_id,
        "kind": batch.kind,
        "file": batch.file_name,
        "url": url,
        "bytes": facts["bytes"],
        "sha256": facts["sha256"],
        "rows": facts["rows"],
        "n_columns": facts["n_columns"],
        "columns": facts["columns"],
        "nasa_last_modified_utc": facts["nasa_last_modified"].strftime("%Y-%m-%d %H:%M:%S") if facts["nasa_last_modified"] else None,
        "downloaded_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "real_or_simulated": "real",
    }


def freeze_live(landing: Path) -> None:
    entries = B.load_manifest(landing)
    folder = landing / "nrt"
    folder.mkdir(parents=True, exist_ok=True)
    temp = folder / "_download.part"
    print("Live file: asking NASA ...")
    facts = _fetch(B.LIVE_URL, temp)
    if any(e["sha256"] == facts["sha256"] for e in entries):
        temp.unlink()
        print("Nothing new: NASA's file is the same as a copy we already have. Nothing saved.")
        return
    if facts["nasa_last_modified"] is None:
        facts["nasa_last_modified"] = datetime.now(timezone.utc)
    name = B.live_file_name(facts["nasa_last_modified"])
    target = folder / name
    if target.exists():
        temp.unlink()
        print(f"Nothing new: {name} already exists. Nothing saved.")
        return
    temp.rename(target)
    batch = B.batch_from_file_name(name)
    entries.append(_entry(batch, B.LIVE_URL, facts, B.next_load_order(entries)))
    B.save_manifest(landing, entries)
    print(f"Frozen: {name}")
    print(f"  batch {batch.batch_id} | {facts['rows']:,} rows | {facts['n_columns']} columns | {facts['bytes']:,} bytes")
    print(f"  NASA date {facts['nasa_last_modified']:%Y-%m-%d %H:%M} UTC | sha256 {facts['sha256'][:16]}...")


def download_yearly(landing: Path, years: list[int], accept_new: bool = False) -> None:
    folder = landing / "std"
    folder.mkdir(parents=True, exist_ok=True)
    for year in years:
        entries = B.load_manifest(landing)
        url = B.YEARLY_URL.format(year=year)
        name = url.rsplit("/", 1)[1]
        batch = B.batch_from_file_name(name)
        known = next((e for e in entries if e["file"] == name), None)
        target = folder / name
        if target.exists() and known:
            size, sha = _file_facts(target)
            if sha == known["sha256"] or not accept_new:
                state = "checksum OK" if sha == known["sha256"] else "CHECKSUM DIFFERS from the manifest (see --accept-new)"
                print(f"{name}: already here ({size / 1e6:.1f} MB), {state}. Not downloaded again.")
                continue
        print(f"{name}: downloading from NASA ...")
        temp = folder / "_download.part"
        facts = _fetch(url, temp)
        temp.replace(target)
        if known:
            if facts["sha256"] == known["sha256"]:
                print("  checksum OK: this is the same file as in the manifest.")
                continue
            print("  WARNING: NASA republished this file. Its checksum differs from the manifest.")
            print(f"  manifest: {known['sha256'][:16]}... {known['rows']:,} rows | now: {facts['sha256'][:16]}... {facts['rows']:,} rows")
            if not accept_new:
                print("  The pipeline refuses a file that differs from the manifest. To use NASA's new file, run:")
                print("      python scripts/01_download_data.py --yearly --accept-new")
                print("  The numbers will then differ a little from the ones in our slides.")
                continue  # the manifest keeps the file of our first run
            fresh = _entry(batch, url, facts, known["load_order"])
            entries[entries.index(known)] = fresh
            B.save_manifest(landing, entries)
            print("  accepted: the manifest now describes NASA's new file.")
            continue
        entries.append(_entry(batch, url, facts, B.next_load_order(entries)))
        B.save_manifest(landing, entries)
        print(f"  batch {batch.batch_id} | {facts['rows']:,} rows | {facts['n_columns']} columns | {facts['bytes']:,} bytes")
        print(f"  NASA date {facts['nasa_last_modified']:%Y-%m-%d %H:%M} UTC | sha256 {facts['sha256'][:16]}...")


def verify(landing: Path) -> int:
    problems = 0
    for e in B.load_manifest(landing):
        path = B.landing_file(landing, e)
        if not path.exists():
            print(f"MISSING   {e['batch_id']:<22} {e['file']}")
            problems += 1
            continue
        size, sha = _file_facts(path)
        ok = sha == e["sha256"]
        problems += 0 if ok else 1
        print(f"{'OK       ' if ok else 'DIFFERENT'} {e['batch_id']:<22} {size:>12,} bytes  {e['rows']:>9,} rows  {e['file']}")
    print("All files match the manifest." if problems == 0 else f"{problems} problem(s).")
    return 1 if problems else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--live", action="store_true", help="freeze a copy of the live file")
    parser.add_argument("--yearly", action="store_true", help="download the checked yearly files")
    parser.add_argument("--years", type=int, nargs="+", default=[2025, 2024, 2023], help="years for --yearly")
    parser.add_argument("--accept-new", action="store_true",
                        help="with --yearly: when NASA republished a file, write its new facts in the manifest")
    parser.add_argument("--verify", action="store_true", help="check the files against the manifest")
    args = parser.parse_args()
    landing = settings().landing_dir
    landing.mkdir(parents=True, exist_ok=True)
    if not (args.live or args.yearly or args.verify):
        parser.print_help()
        return 1
    if args.live:
        freeze_live(landing)
    if args.yearly:
        download_yearly(landing, args.years, args.accept_new)
    if args.verify:
        return verify(landing)
    return 0


if __name__ == "__main__":
    sys.exit(main())
