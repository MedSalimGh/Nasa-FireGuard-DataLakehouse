"""Step 1.2 - Look at the raw files before trusting them.

    python scripts/01b_profile_data.py

It reads every file of the landing zone as plain text (no type guessing) and writes:
    outputs/profiling/profile_report.md   one section per raw file, then the real files together
    outputs/profiling/schema_diff.md      live file (13 columns) against yearly file (15 columns)
    outputs/profiling/live_compare.md     two live files compared (when we have two)

The numbers found here fix the limits of the silver quality rules. They are real, not guessed.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import duckdb  # noqa: E402

from lakehouse import batches as B  # noqa: E402
from lakehouse.config import settings  # noqa: E402
from lakehouse.proof import utc_now  # noqa: E402

NUMERIC = ["latitude", "longitude", "bright_ti4", "scan", "track", "bright_ti5", "frp"]
CODES = ["satellite", "instrument", "confidence", "version", "daynight", "type"]
BOX = {"lat_min": -44.0, "lat_max": -9.0, "lon_min": 112.0, "lon_max": 154.0}  # mainland Australia, Tasmania and the Torres Strait islands
KEY = "satellite || '|' || acq_date || '|' || lpad(acq_time, 4, '0') || '|' || printf('%.5f', latitude::DOUBLE) || '|' || printf('%.5f', longitude::DOUBLE)"
OUT = ROOT / "outputs" / "profiling"


def md_table(headers: list[str], rows: list[tuple]) -> str:
    def cell(v):
        if v is None:
            return "NULL"
        if isinstance(v, float):
            return f"{v:,.3f}".rstrip("0").rstrip(".")
        if isinstance(v, int):
            return f"{v:,}"
        return str(v)

    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows]
    return "\n".join(lines)


def view(con: duckdb.DuckDBPyConnection, name: str, path: Path) -> list[str]:
    con.execute(f"CREATE OR REPLACE VIEW {name} AS SELECT * FROM read_csv('{path.as_posix()}', header=true, all_varchar=true)")
    return [r[0] for r in con.execute(f"DESCRIBE {name}").fetchall()]


def profile_file(con: duckdb.DuckDBPyConnection, entry: dict, path: Path) -> tuple[str, dict]:
    columns = view(con, "raw", path)
    q = lambda sql: con.execute(sql).fetchall()  # noqa: E731
    total = q("SELECT count(*) FROM raw")[0][0]
    facts = {"rows": total, "columns": columns}
    out = [f"## {entry['batch_id']} · `{entry['file']}`", ""]
    out.append(f"- Rows: **{total:,}** (the manifest says {entry['rows']:,}). Columns: **{len(columns)}**. Size: {entry['bytes']:,} bytes.")
    first, last = q("SELECT min(acq_date), max(acq_date) FROM raw")[0]
    out.append(f"- Dates: from {first} to {last}. NASA file date: {entry['nasa_last_modified_utc']} UTC.")
    out.append("")

    rows = []
    for c in columns:
        nulls, distinct, low, high = q(f'SELECT count(*) - count("{c}"), count(DISTINCT "{c}"), min("{c}"), max("{c}") FROM raw')[0]
        not_number = low_n = high_n = None
        if c in NUMERIC:
            not_number, low_n, high_n = q(
                f'SELECT count(*) FILTER (WHERE "{c}" IS NOT NULL AND try_cast("{c}" AS DOUBLE) IS NULL), '
                f'min(try_cast("{c}" AS DOUBLE)), max(try_cast("{c}" AS DOUBLE)) FROM raw')[0]
        rows.append((c, nulls, distinct, not_number if c in NUMERIC else "-", low_n if c in NUMERIC else low, high_n if c in NUMERIC else high))
    out += ["### Columns", "", md_table(["column", "empty", "distinct values", "not a number", "minimum", "maximum"], rows), ""]

    out += ["### Codes", ""]
    for c in [c for c in CODES if c in columns]:
        counts = q(f'SELECT "{c}", count(*), round(100.0 * count(*) / {total}, 2) FROM raw GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 8')
        out += [f"`{c}`", "", md_table(["value", "rows", "% of rows"], counts), ""]
        facts[c] = {r[0]: r[1] for r in counts}

    lengths = q("SELECT length(acq_time), count(*) FROM raw GROUP BY 1 ORDER BY 1")
    bad_time = q("SELECT count(*) FROM raw WHERE NOT regexp_full_match(lpad(acq_time, 4, '0'), '([01][0-9]|2[0-3])[0-5][0-9]')")[0][0]
    duplicates = q(f"SELECT count(*) - count(DISTINCT {KEY}) FROM raw")[0][0]
    outside = q(f"SELECT count(*) FROM raw WHERE NOT (latitude::DOUBLE BETWEEN {BOX['lat_min']} AND {BOX['lat_max']} "
                f"AND longitude::DOUBLE BETWEEN {BOX['lon_min']} AND {BOX['lon_max']})")[0][0]
    where = q(f"""
        SELECT CASE
                 WHEN latitude::DOUBLE BETWEEN {BOX['lat_min']} AND {BOX['lat_max']} AND longitude::DOUBLE BETWEEN {BOX['lon_min']} AND {BOX['lon_max']} THEN '1 inside the rectangle (mainland, Tasmania, Torres Strait)'
                 WHEN longitude::DOUBLE > 160 THEN '4 east of 160 E (Pacific islands, New Zealand)'
                 WHEN latitude::DOUBLE > {BOX['lat_max']} THEN '2 north of 9 S'
                 WHEN latitude::DOUBLE < {BOX['lat_min']} THEN '3 south of 44 S'
                 ELSE '5 other places outside the rectangle' END AS place,
               count(*), round(min(latitude::DOUBLE), 3), round(max(latitude::DOUBLE), 3),
               round(min(longitude::DOUBLE), 3), round(max(longitude::DOUBLE), 3)
        FROM raw GROUP BY 1 ORDER BY 1""")
    frp_zero, frp_negative, saturated, cold, hot, ti5_zero = q(
        "SELECT count(*) FILTER (WHERE frp::DOUBLE = 0), count(*) FILTER (WHERE frp::DOUBLE < 0), "
        "count(*) FILTER (WHERE bright_ti4::DOUBLE = 367), count(*) FILTER (WHERE bright_ti4::DOUBLE < 208), "
        "count(*) FILTER (WHERE bright_ti4::DOUBLE > 367), count(*) FILTER (WHERE bright_ti5::DOUBLE = 0) FROM raw")[0]
    low_conf = q("SELECT count(*) FROM raw WHERE lower(confidence) IN ('l', 'low')")[0][0]
    pct = lambda n: f"{100.0 * n / total:.2f} %"  # noqa: E731
    out += ["### Checks that prepare the quality rules", "", md_table(["check", "rows", "share"], [
        ("R1 · same key twice (satellite, date, time, place)", duplicates, pct(duplicates)),
        ("R2 · outside the Australia rectangle", outside, pct(outside)),
        ("R4 · time that is not a real HHMM", bad_time, pct(bad_time)),
        ("R7 · fire power below 0", frp_negative, pct(frp_negative)),
        ("R7 · temperature I-4 above 367 K", hot, pct(hot)),
        ("R7 · temperature I-5 at 0 K (not physical)", ti5_zero, pct(ti5_zero)),
        ("flag · temperature I-4 below 208 K", cold, pct(cold)),
        ("flag · temperature I-4 exactly 367 K (sensor ceiling)", saturated, pct(saturated)),
        ("flag · fire power exactly 0 (not computed)", frp_zero, pct(frp_zero)),
        ("flag · low confidence", low_conf, pct(low_conf)),
    ]), ""]
    out += ["Length of the text in `acq_time`: " + ", ".join(f"{n:,} rows with {l} characters" for l, n in lengths) + ".", ""]
    out += ["### Where the rows are", "", md_table(["place", "rows", "lat min", "lat max", "lon min", "lon max"], where), ""]
    period = "substr(acq_date, 1, 7)" if entry["kind"] != "nrt" else "acq_date"
    per = q(f"SELECT {period}, count(*) FROM raw GROUP BY 1 ORDER BY 1")
    out += [f"### Rows per {'month' if entry['kind'] != 'nrt' else 'day'}", "", md_table(["period", "rows"], per), ""]
    facts.update(duplicates=duplicates, outside=outside, bad_time=bad_time, frp_zero=frp_zero, saturated=saturated,
                 low_conf=low_conf, cold=cold, hot=hot, first=first, last=last)
    return "\n".join(out), facts


def all_real_files(con: duckdb.DuckDBPyConnection, files: list[tuple[dict, Path]]) -> str:
    """One block for the real files together: the value ranges that the column dictionary quotes."""
    paths = ", ".join(f"'{path.as_posix()}'" for _, path in files)
    con.execute(f"CREATE OR REPLACE VIEW real_rows AS SELECT * FROM read_csv([{paths}], header=true, all_varchar=true, union_by_name=true)")
    q = lambda sql: con.execute(sql).fetchall()  # noqa: E731
    total = q("SELECT count(*) FROM real_rows")[0][0]
    ranges = []
    for c in NUMERIC:
        low, high, middle = q(f'SELECT min("{c}"::DOUBLE), max("{c}"::DOUBLE), median("{c}"::DOUBLE) FROM real_rows')[0]
        ranges.append((c, f"{low:,.2f}", f"{high:,.2f}", f"{middle:,.2f}"))
    first, last = q("SELECT min(acq_date), max(acq_date) FROM real_rows")[0]
    early, late = q("SELECT min(lpad(acq_time, 4, '0')), max(lpad(acq_time, 4, '0')) FROM real_rows")[0]
    day_night = q(f"SELECT daynight, count(*), round(100.0 * count(*) / {total}, 1) FROM real_rows GROUP BY 1 ORDER BY 1")
    frp_zero, ceiling, folded = q(
        "SELECT count(*) FILTER (WHERE frp::DOUBLE = 0), count(*) FILTER (WHERE bright_ti4::DOUBLE = 367), "
        "count(*) FILTER (WHERE bright_ti4::DOUBLE < 208) FROM real_rows")[0]
    sizes = [(e["batch_id"], f"`{e['file']}`", e["rows"], f"{e['bytes'] / 1e6:.1f}") for e, _ in files]
    sizes.append(("all real files", "", sum(e["rows"] for e, _ in files), f"{sum(e['bytes'] for e, _ in files) / 1e6:.1f}"))
    return "\n".join([
        "## All real files together", "",
        f"- Files: {len(files)} (the simulated correction file is not counted). Rows: **{total:,}**.",
        f"- Dates: from {first} to {last}. Times (UTC, HHMM): from {early} to {late}.", "",
        "### Files", "",
        md_table(["batch", "file", "rows (manifest)", "megabytes"], sizes), "",
        "One megabyte is 1,000,000 bytes here.", "",
        "### Value ranges", "",
        md_table(["column", "lowest value", "highest value", "median"], ranges), "",
        "### Day or night", "",
        md_table(["value", "rows", "% of rows"], day_night), "",
        "### Marks", "",
        md_table(["mark", "rows"], [
            ("fire power exactly 0 (not computed)", frp_zero),
            ("temperature I-4 exactly 367 K (sensor ceiling)", ceiling),
            ("temperature I-4 below 208 K (folded over)", folded),
            ("367 K or below 208 K, together", ceiling + folded),
        ]), "",
        "These rows are counted in the raw files, before the quality rules and before any erasure.",
        "The same marks counted in silver are in `outputs/governance/quality_report.txt`.", "",
    ])


def schema_diff(con: duckdb.DuckDBPyConnection, live: tuple[dict, Path], yearly: tuple[dict, Path]) -> str:
    live_cols = view(con, "live", live[1])
    year_cols = view(con, "yearly", yearly[1])
    rows = []
    for c in year_cols + [c for c in live_cols if c not in year_cols]:
        def sample(name, cols):
            if c not in cols:
                return "**column absent**"
            # the three most frequent values, ties in the order of the value: the same answer at every run
            values = con.execute(f'SELECT "{c}" FROM {name} WHERE "{c}" IS NOT NULL '
                                 f'GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 3').fetchall()
            return ", ".join(f"`{v[0]}`" for v in values)
        same = "same" if (c in live_cols and c in year_cols) else "**only in the yearly file**"
        rows.append((f"`{c}`", sample("live", live_cols), sample("yearly", year_cols), same))
    text = [
        "# Schema difference: live file against yearly file", "",
        f"Written by `scripts/01b_profile_data.py` on {utc_now():%Y-%m-%d %H:%M} UTC.", "",
        f"- Live file `{live[0]['file']}`: **{len(live_cols)} columns**.",
        f"- Yearly file `{yearly[0]['file']}`: **{len(year_cols)} columns**.",
        f"- Columns only in the yearly file: {', '.join('`' + c + '`' for c in year_cols if c not in live_cols)}.", "",
        md_table(["column", "live file (3 most frequent values)", "yearly file (3 most frequent values)", "status"], rows), "",
        "Same column, different codes:", "",
    ]
    for c in ("confidence", "version"):
        a = ", ".join(f"`{r[0]}`" for r in con.execute(f'SELECT DISTINCT "{c}" FROM live ORDER BY 1').fetchall())
        b = ", ".join(f"`{r[0]}`" for r in con.execute(f'SELECT DISTINCT "{c}" FROM yearly ORDER BY 1').fetchall())
        text.append(f"- `{c}`: live file {a}; yearly file {b}.")
    return "\n".join(text) + "\n"


def live_compare(con: duckdb.DuckDBPyConnection, first: tuple[dict, Path], second: tuple[dict, Path]) -> str:
    view(con, "a", first[1])
    view(con, "b", second[1])
    cols = [r[0] for r in con.execute("DESCRIBE a").fetchall()]
    row_text = " || '|' || ".join(f'coalesce("{c}", \'\')' for c in cols)
    con.execute(f"CREATE OR REPLACE TEMP TABLE ka AS SELECT {KEY} AS k, {row_text} AS r, acq_date FROM a")
    con.execute(f"CREATE OR REPLACE TEMP TABLE kb AS SELECT {KEY} AS k, {row_text} AS r, acq_date FROM b")
    only_a, only_b, same, changed = con.execute("""
        SELECT count(*) FILTER (WHERE kb.k IS NULL), count(*) FILTER (WHERE ka.k IS NULL),
               count(*) FILTER (WHERE ka.k IS NOT NULL AND kb.k IS NOT NULL AND ka.r = kb.r),
               count(*) FILTER (WHERE ka.k IS NOT NULL AND kb.k IS NOT NULL AND ka.r <> kb.r)
        FROM (SELECT DISTINCT ON (k) * FROM ka) ka FULL JOIN (SELECT DISTINCT ON (k) * FROM kb) kb ON ka.k = kb.k""").fetchall()[0]
    days = con.execute("""
        SELECT coalesce(x.d, y.d) AS day, coalesce(x.n, 0), coalesce(y.n, 0)
        FROM (SELECT acq_date d, count(*) n FROM ka GROUP BY 1) x
        FULL JOIN (SELECT acq_date d, count(*) n FROM kb GROUP BY 1) y ON x.d = y.d ORDER BY 1""").fetchall()
    return "\n".join([
        "# Two live files compared", "",
        f"Written by `scripts/01b_profile_data.py` on {utc_now():%Y-%m-%d %H:%M} UTC.", "",
        f"- First copy: `{first[0]['file']}` ({first[0]['rows']:,} rows).",
        f"- Second copy: `{second[0]['file']}` ({second[0]['rows']:,} rows).", "",
        md_table(["case", "detections"], [
            ("only in the first copy (left the 7-day window)", only_a),
            ("only in the second copy (new)", only_b),
            ("in both copies, same values", same),
            ("in both copies, values changed by NASA", changed),
        ]), "",
        "Rows per day:", "", md_table(["day", "first copy", "second copy"], days), "",
        "What it means: the two copies share most days. A plain APPEND would count the shared detections twice.",
        "So the second copy enters silver by MERGE on `detection_id`.", "",
    ]) + "\n"


def main() -> int:
    landing = settings().landing_dir
    entries = [e for e in B.load_manifest(landing) if B.landing_file(landing, e).exists()]
    if not entries:
        print("No raw file yet. Run: python scripts/01_download_data.py --live --yearly")
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    report = ["# Profile of the raw files", "",
              f"Written by `scripts/01b_profile_data.py` on {utc_now():%Y-%m-%d %H:%M} UTC.",
              "Every column is read as text first. Nothing is corrected here.", ""]
    print(f"{'batch':<22} {'rows':>10} {'cols':>4} {'dup keys':>8} {'outside':>8} {'bad time':>8} {'frp=0':>6} {'367 K':>8} {'low conf':>9}")
    for e in entries:
        text, f = profile_file(con, e, B.landing_file(landing, e))
        report.append(text)
        print(f"{e['batch_id']:<22} {f['rows']:>10,} {len(f['columns']):>4} {f['duplicates']:>8,} {f['outside']:>8,} "
              f"{f['bad_time']:>8,} {f['frp_zero']:>6,} {f['saturated']:>8,} {f['low_conf']:>9,}")
    live = [(e, B.landing_file(landing, e)) for e in entries if e["kind"] == "nrt"]
    yearly = [(e, B.landing_file(landing, e)) for e in entries if e["kind"] == "std"]
    if live or yearly:
        report.append(all_real_files(con, live + yearly))
    (OUT / "profile_report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    written = ["profile_report.md"]
    if live and yearly:
        (OUT / "schema_diff.md").write_text(schema_diff(con, live[0], yearly[0]), encoding="utf-8")
        written.append("schema_diff.md")
    if len(live) >= 2:
        (OUT / "live_compare.md").write_text(live_compare(con, live[-2], live[-1]), encoding="utf-8")
        written.append("live_compare.md")
    print("written in outputs/profiling/: " + ", ".join(written))
    return 0


if __name__ == "__main__":
    sys.exit(main())
