"""Proof files: what a script prints is also saved under outputs/.

    with proof_file("outputs/pipeline/bronze.txt"):
        print("this line goes to the screen and into the file")
"""
from __future__ import annotations

import ctypes
import os
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .config import ROOT


class _Tee:
    def __init__(self, *streams):
        self.streams = streams

    def write(self, text):
        for stream in self.streams:
            stream.write(text)
        return len(text)

    def flush(self):
        for stream in self.streams:
            stream.flush()


@contextmanager
def proof_file(relative_path: str, append: bool = False):
    """Print to the screen and save the same text in a file under the project folder."""
    path = ROOT / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    with open(path, "a" if append else "w", encoding="utf-8", newline="\n") as f:
        original = sys.stdout
        sys.stdout = _Tee(original, f)
        try:
            print(f"# {Path(sys.argv[0]).name} {' '.join(sys.argv[1:])}".rstrip())
            print(f"# run on {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC")
            yield path
        finally:
            sys.stdout = original
    print(f"(saved in {relative_path})")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Timer:
    """with Timer() as t: ...   then t.seconds"""

    def __enter__(self):
        self.start = time.perf_counter()
        self.seconds = 0.0
        return self

    def __exit__(self, *exc):
        self.seconds = time.perf_counter() - self.start


def peak_memory_mb() -> float:
    """Highest memory used by this Python process so far, in megabytes."""
    if os.name == "nt":
        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong]
        if psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            return counters.PeakWorkingSetSize / 1e6
        return float("nan")
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / 1e6 if sys.platform == "darwin" else peak / 1e3


def print_table(headers: list[str], rows: list[tuple], max_width: int = 60) -> None:
    """Print rows as a small text table."""
    labels = {i for i, h in enumerate(headers) if h in ("year", "acq_year")}  # a year is a label: 2023, never 2,023

    def cell(value, is_label: bool = False) -> str:
        if value is None:
            text = "NULL"
        elif isinstance(value, float):
            text = f"{value:,.2f}"
        elif isinstance(value, int) and not isinstance(value, bool):
            text = str(value) if is_label else f"{value:,}"
        else:
            text = str(value)
        return text if len(text) <= max_width else text[: max_width - 3] + "..."

    cells = [[cell(v, i in labels) for i, v in enumerate(row)] for row in rows]
    widths = [max([len(h)] + [len(r[i]) for r in cells]) for i, h in enumerate(headers)]
    print("  ".join(h.ljust(w) for h, w in zip(headers, widths)))
    print("  ".join("-" * w for w in widths))
    for r in cells:
        print("  ".join(v.ljust(w) for v, w in zip(r, widths)))
