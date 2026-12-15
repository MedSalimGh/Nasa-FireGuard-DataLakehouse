"""Raw files and batches: one place for the naming rules.

A *batch* is one raw file that enters the lakehouse.

    file name                                              batch id            kind
    J1_VIIRS_C2_Australia_NewZealand_7d__20261214T0042Z    nrt_20261214T0042   nrt        (live, 13 columns)
    viirs-jpss1_2025_Australia.csv                         std_2025            std        (checked, 15 columns)
    SIMULATED_correction_2025_type.csv                     corr_2025_SIMULATED correction (simulated, announced)

This module uses the standard library only, so every script can import it.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

LIVE_URL = (
    "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/"
    "J1_VIIRS_C2_Australia_NewZealand_7d.csv"
)
YEARLY_URL = "https://firms.modaps.eosdis.nasa.gov/data/country/viirs-jpss1/{year}/viirs-jpss1_{year}_Australia.csv"

LIVE_RE = re.compile(r"^J1_VIIRS_C2_Australia_NewZealand_7d__(\d{4})(\d{2})(\d{2})T(\d{4})Z\.csv$")
YEARLY_RE = re.compile(r"^viirs-jpss1_(\d{4})_Australia\.csv$")
CORRECTION_RE = re.compile(r"^SIMULATED_correction_(\d{4})_[A-Za-z0-9_]+\.csv$")

SUBFOLDER = {"nrt": "nrt", "std": "std", "correction": "corrections"}
MANIFEST_NAME = "_manifest.json"


@dataclass(frozen=True)
class Batch:
    """What we know about a raw file from its name alone."""

    batch_id: str
    kind: str  # "nrt" (live), "std" (checked year) or "correction" (simulated)
    file_name: str
    period_start: date  # first day that rows of this batch may have
    period_end: date  # last day that rows of this batch may have


def batch_from_file_name(file_name: str) -> Batch:
    """Read the batch id, the kind and the allowed period from a file name."""
    m = LIVE_RE.match(file_name)
    if m:
        year, month, day, hhmm = m.groups()
        stamp = date(int(year), int(month), int(day))
        # The "7 days" file holds the last 8 calendar dates (measured on 13 Dec 2026).
        return Batch(f"nrt_{year}{month}{day}T{hhmm}", "nrt", file_name, stamp - timedelta(days=8), stamp)
    m = YEARLY_RE.match(file_name)
    if m:
        year = int(m.group(1))
        return Batch(f"std_{year}", "std", file_name, date(year, 1, 1), date(year, 12, 31))
    m = CORRECTION_RE.match(file_name)
    if m:
        year = int(m.group(1))
        return Batch(f"corr_{year}_SIMULATED", "correction", file_name, date(year, 1, 1), date(year, 12, 31))
    raise ValueError(f"Unknown raw file name: {file_name}")


def live_file_name(last_modified_utc) -> str:
    """Name of a frozen copy of the live file. The name holds NASA's own date."""
    return f"J1_VIIRS_C2_Australia_NewZealand_7d__{last_modified_utc:%Y%m%dT%H%M}Z.csv"


# --------------------------------------------------------------------------- manifest

def manifest_path(landing_dir: Path) -> Path:
    return Path(landing_dir) / MANIFEST_NAME


def load_manifest(landing_dir: Path) -> list[dict]:
    """The manifest is the list of every raw file we received, in arrival order."""
    path = manifest_path(landing_dir)
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["files"]


def save_manifest(landing_dir: Path, entries: list[dict]) -> None:
    entries = sorted(entries, key=lambda e: e["load_order"])
    text = json.dumps({"files": entries}, indent=2, ensure_ascii=False)
    manifest_path(landing_dir).write_text(text + "\n", encoding="utf-8")


def next_load_order(entries: list[dict]) -> int:
    return max((e["load_order"] for e in entries), default=0) + 1


def landing_file(landing_dir: Path, entry: dict) -> Path:
    return Path(landing_dir) / SUBFOLDER[entry["kind"]] / entry["file"]
