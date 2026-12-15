"""The catalog: one description of every table and every column, generated from the lakehouse itself.

What is read from the lakehouse (never typed by hand): columns, types, partitions, version, files, size,
rows, constraints, last operation, the tables that feed each table (from the lineage log).
What is written by hand, once, here: the meaning of each column and the governance facts of each table.
If a table has a column with no description, the generator says so: the catalog cannot silently go stale.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pyarrow as pa

from . import storage
from .config import TABLES

# ---------------------------------------------------------------- governance facts per layer
LAYER_FACTS = {
    "bronze": {"owner": "data engineer (ingestion)", "refresh": "one append per new file",
               "sensitivity": "public open data (NASA). Coordinates can point to private land",
               "retention": "kept as long as the project lives; erased rows are removed for good by VACUUM"},
    "silver": {"owner": "data engineer (quality)", "refresh": "after each bronze batch: APPEND, or MERGE when rows overlap",
               "sensitivity": "public open data (NASA). Coordinates can point to private land",
               "retention": "old versions are removed by VACUUM after an erasure request"},
    "gold": {"owner": "data analyst", "refresh": "after each silver batch: only the months touched are rewritten",
             "sensitivity": "aggregates only: counts per day, per month, per map square of 1 degree",
             "retention": "old versions are kept: they are the audit trail (time travel)"},
    "meta": {"owner": "data engineer (governance)", "refresh": "one append per pipeline step",
             "sensitivity": "technical logs. No coordinate, no personal data", "retention": "kept: never vacuumed"},
}

# Facts of one table that differ from the facts of its layer.
_REFERENCE = {"refresh": "written once; rewritten only if we change the code list in the program",
              "sensitivity": "reference list. No coordinate, no personal data", "retention": "kept: never vacuumed"}
TABLE_FACTS = {
    "silver/detections_quarantine": {"refresh": "after each bronze batch: the rejected rows are appended"},
    "silver/dim_satellite": _REFERENCE,
    "silver/dim_detection_type": _REFERENCE,
    "meta/batch_tracking": {"refresh": "one append per batch and per layer"},
    "meta/quality_log": {"refresh": "one append per silver batch: one row per quality rule"},
    "meta/lineage_log": {"refresh": "one append per batch or per erasure request: one row per write"},
    "meta/erasure_register": {"refresh": "one append per erasure request"},
    "meta/catalog": {"refresh": "rewritten in full at each run of scripts/07_build_catalog.py"},
}

# ---------------------------------------------------------------- meaning of the columns
RAW = {
    "latitude": "Latitude of the centre of the pixel, in degrees. Negative = south",
    "longitude": "Longitude of the centre of the pixel, in degrees. Positive = east",
    "bright_ti4": "Brightness temperature of channel I-4 (3.74 micrometres), in kelvin. The channel that sees fires",
    "bright_ti5": "Brightness temperature of channel I-5 (11.45 micrometres), in kelvin. The background temperature",
    "scan": "Real width of the pixel across the satellite track, in km. Pixels are larger at the edge of the image",
    "track": "Real height of the pixel along the satellite track, in km",
    "acq_date": "Date of the satellite pass, in UTC",
    "acq_time": "Time of the satellite pass, in UTC, as text HHMM. Text keeps the zeros in front",
    "satellite": "Satellite code of NASA. N20 = NOAA-20 (called JPSS-1 before launch)",
    "instrument": "Name of the instrument: VIIRS. The live file has no such column",
    "confidence": "Confidence of the detection as NASA wrote it: low, nominal, high in the live file; l, n, h in yearly files",
    "version": "Processing version of NASA. 2.0NRT = live (near real time). 2 = checked (standard)",
    "frp": "Fire Radiative Power in megawatts (MW): the heat power that the pixel sends out",
    "daynight": "D = day pass, N = night pass",
    "type": "Kind of heat source, by NASA: 0 vegetation fire, 1 volcano, 2 other static land source, 3 offshore. "
            "Only in checked files",
}
TECHNICAL = {
    "_source_file": "TECHNICAL. Name of the raw file that brought the row",
    "_ingested_at": "TECHNICAL. Moment when the row entered bronze, in UTC",
    "_batch_id": "TECHNICAL. Name of the batch that brought the row. One batch = one raw file",
    "_silver_at": "TECHNICAL. Moment when the row was written in silver, in UTC",
    "_quarantined_at": "TECHNICAL. Moment when the row was put in quarantine, in UTC",
}
SILVER = {
    "detection_id": "TECHNICAL KEY. md5 of satellite | date | time | latitude | longitude (5 decimals). One detection = one ID",
    "acq_time": "Time of the satellite pass, in UTC, always 4 digits HHMM",
    "acq_ts_utc": "DERIVED. Date and time of the pass as one timestamp, in UTC",
    "cell_lat": "DERIVED. Map square of 1 degree: floor(latitude). The south edge of the square",
    "cell_lon": "DERIVED. Map square of 1 degree: floor(longitude). The west edge of the square",
    "is_tropics": "DERIVED. TRUE when the detection is north of the Tropic of Capricorn (23.44 S)",
    "frp_mw": "DERIVED. Fire power in MW. A raw value of 0 means 'not computed' and becomes NULL",
    "is_saturated": "DERIVED. TRUE when the sensor was saturated (I-4 at 367 K or folded under 208 K): power is less sure",
    "confidence_level": "DERIVED. Confidence with one coding for all files: low, nominal or high",
    "is_reliable": "DERIVED. TRUE when confidence is nominal or high",
    "detection_type": "Type code of NASA as text. NULL for live rows: not classified yet. Never replaced by 0",
    "data_quality": "DERIVED. NRT = live row, not checked by NASA yet. standard = checked row",
    "row_hash": "TECHNICAL. md5 of the values that can change. MERGE updates a row only when this hash changes",
    "acq_year": "DERIVED. Year of the pass. Partition column of silver",
    "month": "DERIVED. Month of the pass as text YYYY-MM",
    "failed_rules": "List of the quality rules that the row broke, for example R2 or R1,R7",
}
GOLD = {
    "month": "Month as text YYYY-MM. Partition column: one month can be rewritten alone",
    "acq_year": "Year of the satellite pass",
    "acq_date": "Day of the satellite pass, in UTC",
    "data_quality": "NRT = live rows, not checked by NASA yet. standard = checked rows. Never mixed in one row",
    "detections": "Number of valid detections. A detection is one hot pixel, not one fire",
    "reliable_detections": "Detections with confidence nominal or high",
    "vegetation_fire_detections": "Detections of type 0 (presumed vegetation fire)",
    "other_source_detections": "Detections of type 1, 2 or 3 (volcano, static land source, offshore)",
    "not_classified_detections": "Detections with no type yet (live rows)",
    "day_detections": "Detections made on a day pass",
    "night_detections": "Detections made on a night pass",
    "tropics_detections": "Detections north of the Tropic of Capricorn",
    "saturated_detections": "Detections where the sensor was saturated",
    "detections_with_power": "Detections that have a fire power value (not NULL)",
    "frp_total_mw": "Sum of fire power, in MW",
    "frp_mean_mw": "Mean fire power per detection, in MW. To combine rows, use frp_total_mw / detections_with_power",
    "frp_median_mw": "Median fire power, in MW. Cannot be combined across rows",
    "frp_p90_mw": "Fire power that 90 % of the detections stay under, in MW. Cannot be combined across rows",
    "frp_max_mw": "Highest fire power of one detection, in MW",
    "cell_lat": "Map square of 1 degree: south edge, floor(latitude)",
    "cell_lon": "Map square of 1 degree: west edge, floor(longitude)",
    "active_days": "Number of days of the month with at least one detection in the square",
    "type_code": "Type code of NASA (0, 1, 2, 3), or NA for 'not classified yet'",
    "type_label": "Name of the type, from the reference table",
    "daynight": "D = day pass, N = night pass",
    "confidence_level": "Confidence: low, nominal or high",
}
DIMENSIONS = {
    "satellite_code": "Code written by NASA in the column satellite",
    "satellite_name": "Usual name of the satellite",
    "name_before_launch": "Name of the satellite before its launch",
    "used_in_this_project": "TRUE for the satellite that this project loads",
    "source": "Where the reference values come from",
    "type_code": "Code written by NASA in the column type",
    "type_label": "Meaning of the code",
    "is_vegetation_fire": "TRUE only for type 0",
}
META = {
    "run_id": "Name of one run of one pipeline step",
    "batch_id": "Name of the batch, or of the request, that caused the write",
    "layer": "bronze, silver or gold",
    "source_file": "Raw file of the batch",
    "sha256": "Fingerprint of the raw file. The same file always gives the same value",
    "write_mode": "How the table was written: append, MERGE, overwrite of a partition",
    "table_name": "Table that was written",
    "table_version": "Version of the table after the write",
    "rows_in": "Rows read by the step",
    "rows_out": "Rows written by the step",
    "rows_rejected": "Rows sent to quarantine by the step",
    "details": "More facts about the step, as JSON text",
    "started_at": "Start of the step, in UTC",
    "finished_at": "End of the step, in UTC",
    "rule_id": "Quality rule: R1 to R7",
    "rule": "What the rule checks, in plain words",
    "rows_checked": "Rows that the rule looked at",
    "rows_failed": "Rows that broke the rule",
    "fail_rate_pct": "rows_failed / rows_checked, in percent",
    "checked_at": "Moment of the check, in UTC",
    "source_table": "Table (or raw file, or request) that was read",
    "source_version": "Version of the source table that was read",
    "target_table": "Table that was written",
    "target_version": "Version of the target table after the write",
    "operation": "Kind of write: APPEND, MERGE, OVERWRITE of one partition, DELETE",
    "rows_written": "Rows written (or deleted) by the operation",
    "written_at": "Moment of the write, in UTC",
    "request_id": "Name of the erasure request",
    "request_kind": "Kind of request. This project has only a SIMULATED one",
    "legal_basis": "Legal text behind the request",
    "subject_reference": "Who asked. Never a name, never a coordinate",
    "scope": "What had to be erased, in words",
    "requested_at": "Moment of the request, in UTC",
    "executed_at": "Moment of the delete, in UTC",
    "rows_deleted": "Rows deleted in each table, as JSON text",
    "versions_before": "Version of each table before the delete, as JSON text",
    "versions_after_delete": "Version of each table after the delete, as JSON text",
    "vacuum_at": "Moment when the old files were removed for good, in UTC",
    "files_removed": "Number of old data files removed by VACUUM",
    "old_version_readable_after": "FALSE = the proof: the version from before the delete cannot be read any more",
    "operator": "Who ran the erasure",
    "note": "Free text",
    "layer_name": "bronze, silver, gold or meta",
    "column_position": "Place of the column in the table, from 1",
    "column_name": "Name of the column",
    "data_type": "Type of the column",
    "nullable": "TRUE when the column accepts NULL",
    "is_partition_column": "TRUE when the table is split in folders by this column",
    "description": "Meaning of the column",
    "table_description": "What the table holds",
    "table_rows": "Rows in the table when the catalog was generated",
    "table_files": "Data files of the current version",
    "table_megabytes": "Size of the data files of the current version, in MB",
    "generated_at": "Moment when the catalog was generated, in UTC",
}
BY_LAYER = {"bronze": {**RAW, **TECHNICAL}, "silver": {**RAW, **TECHNICAL, **SILVER}, "gold": GOLD, "meta": META}


def describe_column(table: str, column: str) -> str | None:
    layer = TABLES[table][0]
    if table.startswith("silver/dim_"):
        return DIMENSIONS.get(column)
    return BY_LAYER[layer].get(column)


def clean_type(arrow_type) -> str:
    text = str(arrow_type)
    return {"date32[day]": "date", "timestamp[us, tz=UTC]": "timestamp (UTC)", "double": "double", "string": "text",
            "string_view": "text", "bool": "boolean", "int32": "integer (32 bits)", "int64": "integer (64 bits)"}.get(text, text)


def table_entry(table: str, feeds: dict[str, list[str]]) -> dict | None:
    """Everything the lakehouse knows about one table. None when the table does not exist yet."""
    if not storage.table_exists(table):
        return None
    layer, _, description = TABLES[table]
    dt = storage.open_table(table)
    metadata = dt.metadata()
    schema = storage.arrow_schema(table)
    files = pa.table(dt.get_add_actions(flatten=True)).to_pylist()  # one entry per data file of the current version
    history = dt.history()
    protocol = dt.protocol()
    con = storage.connect()
    storage.register(con, "t", table)
    counted = con.execute("SELECT count(*) FROM t").fetchall()[0][0]
    stamp = lambda ms: datetime.fromtimestamp(ms / 1000, tz=timezone.utc)  # noqa: E731
    columns = []
    for position, field in enumerate(schema, start=1):
        columns.append({
            "position": position, "name": field.name, "type": clean_type(field.type), "nullable": field.nullable,
            "partition": field.name in metadata.partition_columns, "description": describe_column(table, field.name),
        })
    return {
        "table": table, "layer": layer, "description": description, **LAYER_FACTS[layer], **TABLE_FACTS.get(table, {}),
        "version": dt.version(), "versions_in_log": len(history), "partition_columns": list(metadata.partition_columns),
        "files": len(files), "megabytes": sum(f["size_bytes"] for f in files) / 1e6,
        "rows_from_log": sum(f["num_records"] or 0 for f in files), "rows": counted,
        "created_at": stamp(metadata.created_time), "last_write_at": stamp(history[0]["timestamp"]),
        "last_operation": history[0]["operation"],
        "constraints": {k.replace("delta.constraints.", ""): v for k, v in sorted(metadata.configuration.items())
                        if k.startswith("delta.constraints.")},
        "protocol": f"reader {protocol.min_reader_version}, writer {protocol.min_writer_version}",
        "fed_by": feeds.get(table, []), "columns": columns,
    }


def feeds_from_lineage() -> dict[str, list[str]]:
    """target table -> the tables (or 'landing files', 'erasure requests') that were read to write it."""
    if not storage.table_exists("meta/lineage_log"):
        return {}
    con = storage.connect()
    storage.register(con, "l", "meta/lineage_log")
    rows = con.execute("""
        SELECT target_table,
               CASE WHEN source_table LIKE 'landing/%' THEN 'raw files in data/landing'
                    WHEN source_table LIKE 'erasure request%' THEN 'erasure requests'
                    ELSE source_table END AS source, count(*)
        FROM l GROUP BY ALL ORDER BY 1, 3 DESC""").fetchall()
    feeds: dict[str, list[str]] = {}
    for target, source, _ in rows:
        feeds.setdefault(target, []).append(source)
    return feeds
