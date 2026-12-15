"""Create the file .env from .env.example, with random local keys.

Usage:  python scripts/make_env.py

The keys protect the local SeaweedFS server only. They are random,
they stay on this laptop, and .env is never committed.
"""
from __future__ import annotations

import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    target = ROOT / ".env"
    if target.exists():
        print(".env already exists: nothing changed.")
        return 0
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    text = text.replace("AWS_ACCESS_KEY_ID=change-me", "AWS_ACCESS_KEY_ID=lake" + secrets.token_hex(8))
    text = text.replace("AWS_SECRET_ACCESS_KEY=change-me", "AWS_SECRET_ACCESS_KEY=" + secrets.token_hex(24))
    target.write_text(text, encoding="utf-8")
    print(".env created with random local keys (not shown, never committed).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
