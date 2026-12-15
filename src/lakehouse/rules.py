"""Quality rules of the silver layer. They are written once, here, as SQL.

A row that breaks at least one rule goes to the quarantine table, with the list of rules it broke.
Nothing is silently dropped: every rejected row is kept and counted.

The limits below were chosen after measuring the real files (three yearly files: 2023, 2024, 2025):
  - latitude -43.563 to -9.263, longitude 113.562 to 153.619
  - temperature I-4: 207.93 K to 367 K; temperature I-5: 221.73 K to 381.22 K (plus 78 rows at 0 K in 2024)
The rectangle and the temperature ranges are a little wider than these values, on purpose.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

# Mainland Australia, Tasmania and the Torres Strait islands. A rectangle is not a border (simplified).
BOX = {"lat_min": -44.0, "lat_max": -9.0, "lon_min": 112.0, "lon_max": 154.0}
TI4_MIN, TI4_MAX = 207.0, 368.0  # kelvin, range of the sensor channel I-4 (NASA user guide: about 208 to 367 K)
TI5_MIN, TI5_MAX = 150.0, 400.0  # kelvin, a temperature of 0 K is not physical
TI4_CEILING, TI4_FOLD_OVER = 367.0, 208.0  # saturated pixels show exactly 367 K, or "fold over" to 207.93 K
TROPIC_OF_CAPRICORN = -23.44


@dataclass(frozen=True)
class Rule:
    rule_id: str
    text: str  # what the rule checks, in plain words
    fails_when: str  # SQL condition that is TRUE when a row breaks the rule


RULES: list[Rule] = [
    Rule("R1", "one row per detection: the same satellite, date, time and place only once in a batch",
         "_rank > 1"),
    Rule("R2", "coordinates are present and inside the Australia rectangle",
         f"latitude IS NULL OR longitude IS NULL OR latitude NOT BETWEEN {BOX['lat_min']} AND {BOX['lat_max']} "
         f"OR longitude NOT BETWEEN {BOX['lon_min']} AND {BOX['lon_max']}"),
    Rule("R3", "the date belongs to the period of the batch",
         "acq_date IS NULL OR acq_date < DATE '{period_start}' OR acq_date > DATE '{period_end}'"),
    Rule("R4", "the time is a real time of day, HHMM from 0000 to 2359",
         "acq_time_4 IS NULL OR NOT regexp_full_match(acq_time_4, '([01][0-9]|2[0-3])[0-5][0-9]')"),
    Rule("R5", "confidence is low, nominal or high (after both codings are mapped)",
         "confidence_level IS NULL"),
    Rule("R6", "the satellite, and the type when present, exist in the reference tables",
         'satellite_known IS NULL OR ("type" IS NOT NULL AND type_known IS NULL)'),
    Rule("R7", "physical limits: fire power not negative, temperatures inside the range of the sensor",
         f"coalesce(frp < 0, FALSE) OR bright_ti4 IS NULL OR bright_ti4 NOT BETWEEN {TI4_MIN} AND {TI4_MAX} "
         f"OR bright_ti5 IS NULL OR bright_ti5 NOT BETWEEN {TI5_MIN} AND {TI5_MAX}"),
]

DETECTION_ID_SQL = (
    "md5(concat_ws('|', satellite, strftime(acq_date, '%Y-%m-%d'), lpad(acq_time, 4, '0'), "
    "printf('%.5f', latitude), printf('%.5f', longitude)))"
)


def staging_sql(period_start: date, period_end: date) -> str:
    """SQL that reads the bronze rows of one batch (view b) and adds: the technical ID,
    the mapped codes, one flag per rule and the list of broken rules.

    It needs three views: b (bronze rows of the batch), dim_sat and dim_type (reference tables).
    """
    other = [r for r in RULES if r.rule_id != "R1"]
    flags = ",\n            ".join(
        f"({r.fails_when.format(period_start=period_start, period_end=period_end)}) AS f_{r.rule_id.lower()}" for r in other)
    any_other = " OR ".join(f"f_{r.rule_id.lower()}" for r in other)
    failed = ", ".join(f"CASE WHEN f_{r.rule_id.lower()} THEN '{r.rule_id}' END" for r in RULES)
    return f"""
    WITH base AS (
        SELECT b.*,
               lpad(b.acq_time, 4, '0') AS acq_time_4,
               CASE lower(b.confidence)
                    WHEN 'l' THEN 'low'     WHEN 'low' THEN 'low'
                    WHEN 'n' THEN 'nominal' WHEN 'nominal' THEN 'nominal'
                    WHEN 'h' THEN 'high'    WHEN 'high' THEN 'high' END AS confidence_level,
               CASE WHEN upper(b.version) LIKE '%RT%' THEN 'NRT' ELSE 'standard' END AS data_quality,
               ds.satellite_code AS satellite_known,
               dt.type_code AS type_known,
               {DETECTION_ID_SQL} AS detection_id
        FROM b
        LEFT JOIN dim_sat AS ds ON b.satellite = ds.satellite_code
        LEFT JOIN dim_type AS dt ON b."type" = dt.type_code
    ),
    flagged AS (
        SELECT *,
            {flags}
        FROM base
    ),
    ranked AS (
        -- R1: among rows with the same ID, keep the valid row with the highest fire power
        SELECT *, row_number() OVER (
                   PARTITION BY detection_id
                   ORDER BY ({any_other}) ASC, frp DESC NULLS LAST, bright_ti4 DESC NULLS LAST, bright_ti5 DESC NULLS LAST
               ) AS _rank
        FROM flagged
    ),
    final AS (
        SELECT *, (_rank > 1) AS f_r1 FROM ranked
    )
    SELECT *, concat_ws(',', {failed}) AS failed_rules FROM final
    """
