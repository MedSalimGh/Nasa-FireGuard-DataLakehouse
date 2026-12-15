"""Silver layer: valid, unique detections with derived columns.

For each new bronze batch:
  1. compute the technical ID (detection_id) and one flag per quality rule
  2. rows that break a rule go to silver/detections_quarantine, with the rules they broke
  3. valid rows go to silver/detections:
       APPEND when the batch brings a new period,
       MERGE on detection_id when silver already holds days of this batch
  4. write the quality log, the tracking row and the lineage rows
"""
from __future__ import annotations

from . import batches as B
from . import bronze, meta, reference, rules, storage

TABLE = "silver/detections"
QUARANTINE = "silver/detections_quarantine"

SILVER_SELECT = f"""
    SELECT detection_id,
           satellite,
           -- the live file has no column 'instrument': its file name says VIIRS (announced)
           coalesce(instrument, CASE WHEN _source_file LIKE '%VIIRS%' THEN 'VIIRS' END) AS instrument,
           acq_date,
           acq_time_4 AS acq_time,
           CAST(make_timestamp(year(acq_date), month(acq_date), day(acq_date),
                               CAST(substr(acq_time_4, 1, 2) AS INTEGER), CAST(substr(acq_time_4, 3, 2) AS INTEGER), 0.0)
                AS TIMESTAMPTZ) AS acq_ts_utc,
           latitude,
           longitude,
           CAST(floor(latitude) AS INTEGER) AS cell_lat,
           CAST(floor(longitude) AS INTEGER) AS cell_lon,
           latitude > {rules.TROPIC_OF_CAPRICORN} AS is_tropics,
           bright_ti4,
           bright_ti5,
           scan,
           track,
           nullif(frp, 0) AS frp_mw,          -- NASA writes 0 when the power could not be computed
           (bright_ti4 >= {rules.TI4_CEILING} OR bright_ti4 < {rules.TI4_FOLD_OVER}) AS is_saturated,
           daynight,
           confidence_level,
           confidence_level IN ('nominal', 'high') AS is_reliable,
           "type" AS detection_type,          -- NULL for live rows: not classified yet. Never 0.
           version,
           data_quality,
           md5(concat_ws('|', coalesce(CAST(frp AS VARCHAR), ''), bright_ti4, bright_ti5, scan, track, confidence_level,
                         daynight, version, coalesce("type", ''), coalesce(instrument, ''))) AS row_hash,
           CAST(year(acq_date) AS INTEGER) AS acq_year,
           strftime(acq_date, '%Y-%m') AS month,
           _batch_id,
           _source_file,
           _ingested_at,
           now() AS _silver_at
    FROM stage
    WHERE failed_rules = ''
"""

QUARANTINE_SELECT = """
    SELECT latitude, longitude, bright_ti4, scan, track, acq_date, acq_time, satellite, instrument, confidence,
           version, bright_ti5, frp, daynight, "type", _source_file, _ingested_at, _batch_id,
           detection_id, failed_rules, now() AS _quarantined_at
    FROM stage
    WHERE failed_rules <> ''
"""


def pending_batches() -> list[dict]:
    """Batches that are in bronze but not in silver yet, in the order they entered bronze."""
    done = meta.done_batches("silver")
    return [row for batch_id, row in meta.done_batches("bronze").items() if batch_id not in done]


def _stage(con, batch: B.Batch) -> int:
    """Build the temporary table 'stage' for one batch and return the bronze version that was read."""
    bronze_table = storage.open_table(bronze.TABLE)
    # only the files of this batch are opened: bronze is partitioned by batch
    storage.register(con, "bronze_batch", bronze.TABLE, files_where=f"_batch_id = '{batch.batch_id}'")
    present = {f.name for f in bronze_table.schema().fields}
    columns = [f'"{c}"' if c in present else f'CAST(NULL AS {kind}) AS "{c}"' for c, kind in bronze.RAW_TYPES.items()]
    con.execute(f"CREATE OR REPLACE TEMP VIEW b AS SELECT {', '.join(columns)}, _source_file, _ingested_at, _batch_id FROM bronze_batch").fetchall()
    storage.register(con, "dim_sat", "silver/dim_satellite")
    storage.register(con, "dim_type", "silver/dim_detection_type")
    con.execute("CREATE OR REPLACE TEMP TABLE stage AS " + rules.staging_sql(batch.period_start, batch.period_end)).fetchall()
    return bronze_table.version()


def _overlaps(valid) -> bool:
    """True when silver already holds detections on the days of this batch."""
    if not storage.table_exists(TABLE) or valid.num_rows == 0:
        return False
    con = storage.connect()
    con.register("v", valid)
    first, last, years = con.execute("SELECT min(acq_date), max(acq_date), list(DISTINCT acq_year) FROM v").fetchall()[0]
    storage.register(con, "s", TABLE, files_where=f"acq_year IN ({', '.join(str(y) for y in years)})")
    return con.execute("SELECT count(*) FROM s WHERE acq_date BETWEEN ? AND ?", [first, last]).fetchall()[0][0] > 0


def transform(tracking_row: dict, run: meta.Run) -> dict:
    """Process one bronze batch into silver. Returns the facts of the run."""
    started = meta.now()
    batch = B.batch_from_file_name(tracking_row["source_file"])
    reference.ensure_dimensions(run)
    con = storage.connect()
    bronze_version = _stage(con, batch)

    total = con.execute("SELECT count(*) FROM stage").fetchall()[0][0]
    failed = dict(zip([r.rule_id for r in rules.RULES], con.execute(
        "SELECT " + ", ".join(f"count(*) FILTER (WHERE f_{r.rule_id.lower()})" for r in rules.RULES) + " FROM stage").fetchall()[0]))
    valid = con.sql(SILVER_SELECT).to_arrow_table()
    rejected = con.sql(QUARANTINE_SELECT).to_arrow_table()
    months = sorted(set(valid.column("month").to_pylist())) if valid.num_rows else []
    years = sorted(set(valid.column("acq_year").to_pylist())) if valid.num_rows else []

    # ---- valid rows: APPEND for a new period, MERGE when silver already holds these days
    inserted = updated = unchanged = 0
    if valid.num_rows == 0:
        mode, version = "nothing to write", storage.table_version(TABLE)
    elif not _overlaps(valid):
        mode = "APPEND"
        version = storage.write_table(TABLE, valid, mode="append", batch_id=batch.batch_id,
                                      note=f"silver append of batch {batch.batch_id}")
        inserted = valid.num_rows
    else:
        mode = "MERGE"
        year_list = ", ".join(str(y) for y in years)
        metrics = (
            storage.open_table(TABLE)
            .merge(source=valid, source_alias="s", target_alias="t",
                   predicate=f"t.detection_id = s.detection_id AND t.acq_year = s.acq_year AND t.acq_year IN ({year_list})",
                   commit_properties=storage.commit_note(batch.batch_id, f"silver merge of batch {batch.batch_id}"))
            .when_matched_update_all(predicate="s.row_hash <> t.row_hash")  # update only the rows that changed
            .when_not_matched_insert_all()
            .execute()
        )
        inserted = metrics["num_target_rows_inserted"]
        updated = metrics["num_target_rows_updated"]
        unchanged = valid.num_rows - inserted - updated
        version = storage.open_table(TABLE).version()

    # ---- rejected rows: one partition per batch, replaced if the batch is processed again
    quarantine_version = storage.table_version(QUARANTINE)
    if rejected.num_rows:
        if quarantine_version is None:
            quarantine_version = storage.write_table(QUARANTINE, rejected, mode="append", batch_id=batch.batch_id)
        else:
            quarantine_version = storage.write_table(QUARANTINE, rejected, mode="overwrite", batch_id=batch.batch_id,
                                                     predicate=f"_batch_id = '{batch.batch_id}'")

    # ---- governance: quality log, tracking, lineage
    checked_at = meta.now()
    meta.append("meta/quality_log", [{
        "run_id": run.run_id, "batch_id": batch.batch_id, "rule_id": r.rule_id, "rule": r.text, "rows_checked": total,
        "rows_failed": failed[r.rule_id], "fail_rate_pct": round(100.0 * failed[r.rule_id] / total, 4) if total else 0.0,
        "checked_at": checked_at,
    } for r in rules.RULES])
    balanced = total == inserted + updated + unchanged + rejected.num_rows
    run.track("silver", source_file=tracking_row["source_file"], sha256=tracking_row["sha256"], write_mode=mode,
              table_name=TABLE, table_version=version, rows_in=total, rows_out=valid.num_rows,
              rows_rejected=rejected.num_rows, started_at=started,
              details={"months": months, "inserted": inserted, "updated": updated, "unchanged": unchanged,
                       "failed_per_rule": failed, "bronze_version": bronze_version})
    run.lineage(bronze.TABLE, bronze_version, TABLE, version, mode, valid.num_rows)
    if rejected.num_rows:
        run.lineage(bronze.TABLE, bronze_version, QUARANTINE, quarantine_version, "OVERWRITE batch partition", rejected.num_rows)
    return {
        "batch_id": batch.batch_id, "mode": mode, "rows_in": total, "valid": valid.num_rows, "rejected": rejected.num_rows,
        "inserted": inserted, "updated": updated, "unchanged": unchanged, "failed": failed, "months": months,
        "bronze_version": bronze_version, "version": version, "balanced": balanced,
    }


def unique_ids() -> tuple[int, int]:
    """(rows, distinct detection_id) of the silver table: the two numbers must be equal."""
    con = storage.connect()
    storage.register(con, "silver", TABLE)
    return con.execute("SELECT count(*), count(DISTINCT detection_id) FROM silver").fetchall()[0]
