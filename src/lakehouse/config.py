"""Settings of the project. Every value comes from the file .env (never committed)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Every Delta table of the lakehouse: name -> (layer, partition columns, description)
TABLES: dict[str, tuple[str, list[str], str]] = {
    "bronze/fire_detections": ("bronze", ["_batch_id"], "Fire detections as NASA wrote them, plus 3 technical columns"),
    "silver/detections": ("silver", ["acq_year"], "Valid, unique detections with derived columns"),
    "silver/detections_quarantine": ("silver", ["_batch_id"], "Rejected rows and the quality rules they broke"),
    "silver/dim_satellite": ("silver", [], "Reference: satellite codes of NASA FIRMS"),
    "silver/dim_detection_type": ("silver", [], "Reference: the four detection type codes of NASA FIRMS"),
    "gold/daily_activity": ("gold", ["month"], "Per day: detections, reliable detections, vegetation fires, fire power"),
    "gold/cell_monthly": ("gold", ["month"], "Per month and map square of 1 degree: detections and fire power"),
    "gold/type_monthly": ("gold", ["month"], "Per month and detection type, with 'not classified yet'"),
    "gold/daynight_monthly": ("gold", ["month"], "Per month, day or night, and confidence level"),
    "meta/batch_tracking": ("meta", [], "Which batch was processed, in which layer, with which result"),
    "meta/quality_log": ("meta", [], "One row per quality rule and per batch: rows checked and rejected"),
    "meta/lineage_log": ("meta", [], "Which version of which table produced which version of which table"),
    "meta/erasure_register": ("meta", [], "Erasure requests (GDPR art. 17) and proof of their execution"),
    "meta/catalog": ("meta", [], "Generated list of every table: schema, version, rows, files"),
}


@dataclass(frozen=True)
class Settings:
    endpoint: str
    bucket: str
    region: str
    access_key: str
    secret_key: str
    storage_dir: Path
    landing_dir: Path


def _read_env_file(path: Path) -> dict[str, str]:
    """Read KEY=VALUE lines. Lines that start with # are comments."""
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def settings(require_keys: bool = False) -> Settings:
    """Settings from .env. A variable of the shell wins over the file."""
    env = _read_env_file(ROOT / ".env")

    def get(name: str, default: str = "") -> str:
        return os.environ.get(name) or env.get(name) or default

    s = Settings(
        endpoint=get("S3_ENDPOINT", "http://localhost:8333"),
        bucket=get("S3_BUCKET", "lakehouse"),
        region=get("AWS_REGION", "us-east-1"),
        access_key=get("AWS_ACCESS_KEY_ID"),
        secret_key=get("AWS_SECRET_ACCESS_KEY"),
        storage_dir=ROOT / get("STORAGE_DIR", "storage_data"),
        landing_dir=ROOT / get("LANDING_DIR", "data/landing"),
    )
    if require_keys and (not s.access_key or not s.secret_key or s.access_key == "change-me"):
        raise SystemExit("No storage keys. Create the file .env first:  python scripts/make_env.py")
    return s


def storage_options() -> dict[str, str]:
    """Options that the library deltalake needs to reach our S3 storage."""
    s = settings(require_keys=True)
    return {
        "AWS_ENDPOINT_URL": s.endpoint,
        "AWS_ACCESS_KEY_ID": s.access_key,
        "AWS_SECRET_ACCESS_KEY": s.secret_key,
        "AWS_REGION": s.region,
        "AWS_ALLOW_HTTP": "true",  # local server, plain http on localhost
    }


def table_uri(table: str) -> str:
    """Address of a Delta table, for example s3://lakehouse/bronze/fire_detections."""
    return f"s3://{settings().bucket}/{table}"


def describe() -> str:
    """The settings as text, with the secrets hidden."""
    s = settings()
    hidden = lambda v: (v[:4] + "..." + f" ({len(v)} characters)") if v else "(missing)"  # noqa: E731

    def shown(path: Path) -> str:
        """A folder of the project is shown from the project root: the proof file holds no personal path."""
        try:
            return path.relative_to(ROOT).as_posix() + "/   (inside the project folder)"
        except ValueError:
            return str(path)

    return "\n".join(
        [
            f"S3_ENDPOINT            {s.endpoint}",
            f"S3_BUCKET              {s.bucket}",
            f"AWS_REGION             {s.region}",
            f"AWS_ACCESS_KEY_ID      {hidden(s.access_key)}",
            f"AWS_SECRET_ACCESS_KEY  {'(set, hidden)' if s.secret_key else '(missing)'}",
            f"STORAGE_DIR            {shown(s.storage_dir)}",
            f"LANDING_DIR            {shown(s.landing_dir)}",
        ]
    )
