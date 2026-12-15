"""Step 5 - The six analysis scenarios: one SQL file each, run on the GOLD tables only.

    python scripts/05_run_scenarios.py            all scenarios
    python scripts/05_run_scenarios.py --only S4  one scenario

For each scenario the script writes, in outputs/scenarios/:
    Sx_name.csv   the result of the query (the table behind the chart)
    Sx_name.png   one chart (texts in French, for the slides)
and it prints the numbers used in the interpretations (docs/scenarios.md).

Two scenarios show a lakehouse feature:
    S4  schema evolution: live rows have no 'type', they are 'not classified yet'
    S6  time travel: the same gold table read at two versions, before and after the correction batch
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lakehouse import charts as C  # noqa: E402
from lakehouse import storage  # noqa: E402
from lakehouse.demo_tools import lineage_versions, section  # noqa: E402
from lakehouse.proof import print_table, proof_file  # noqa: E402

OUT = ROOT / "outputs" / "scenarios"
GOLD = ["daily_activity", "cell_monthly", "type_monthly", "daynight_monthly"]
CORRECTION_BATCH = "corr_2025_SIMULATED"
SOURCE = "Source : NASA FIRMS, VIIRS 375 m, satellite NOAA-20 · tables gold du lakehouse · une détection n'est pas un feu"
plt = C.plt


# ----------------------------------------------------------------------------- charts

def chart_s1(rows: list[dict], context: dict, path: Path) -> list[str]:
    years = sorted({r["year"] for r in rows})
    fig, ax = C.new_figure("Quand brûle l'Australie ? Détections par mois",
                           f"Données vérifiées (standard), {years[0]} à {years[-1]} · le pic arrive en fin de saison sèche du nord")
    facts = []
    for i, year in enumerate(years):
        series = sorted((r for r in rows if r["year"] == year), key=lambda r: r["month_number"])
        x, y = [r["month_number"] for r in series], [r["detections"] for r in series]
        ax.plot(x, y, color=C.SERIES[i], linewidth=2, solid_capstyle="round", solid_joinstyle="round", label=str(year))
        peak = max(series, key=lambda r: r["detections"])
        ax.plot([peak["month_number"]], [peak["detections"]], marker="o", markersize=6.5, color=C.SERIES[i],
                markeredgecolor=C.SURFACE, markeredgewidth=1.6, zorder=5)
        ax.annotate(C.compact(peak["detections"]), (peak["month_number"], peak["detections"]), xytext=(0, 9),
                    textcoords="offset points", ha="center", va="bottom", fontsize=10, color=C.INK)  # the peak of each year
        total = sum(y)
        late = sum(r["detections"] for r in series if r["month_number"] in (8, 9, 10, 11))
        tropics = sum(r["tropics_detections"] for r in series)
        facts.append(f"{year}: {total:,} detections | peak {peak['month']} with {peak['detections']:,} ({peak['share_of_year_pct']} % of the year)"
                     f" | August to November {100 * late / total:.1f} % | north of the tropic {100 * tropics / total:.1f} %"
                     f" | fire power {sum(r['fire_power_gw'] for r in series):,.0f} GW")
    ax.set_xticks(range(1, 13), C.MONTHS_FR)
    ax.set_xlim(0.7, 12.3)
    ax.set_ylim(0, 1.12 * max(r["detections"] for r in rows))
    C.number_axis(ax)
    ax.set_ylabel("détections par mois")
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, 0.955), ncols=len(years), handlelength=1.4, borderaxespad=0.2)
    C.source_note(fig, SOURCE)
    C.save(fig, path)
    return facts


def chart_s2(rows: list[dict], context: dict, path: Path) -> list[str]:
    import numpy as np

    lat0, lat1, lon0, lon1 = -44, -9, 112, 154
    grid = np.full((lat1 - lat0, lon1 - lon0), np.nan)
    for r in rows:
        if lat0 <= r["cell_lat"] < lat1 and lon0 <= r["cell_lon"] < lon1:
            grid[r["cell_lat"] - lat0, r["cell_lon"] - lon0] = r["detections"]
    bounds = [1, 500, 2000, 8000, 16000, max(r["detections"] for r in rows) + 1]
    cmap, norm = C.blue_classes(bounds)
    total = sum(r["detections"] for r in rows)
    fig, ax = C.new_figure("Où se concentrent les détections ?",
                           f"Carrés de 1° × 1° (environ 100 km), données vérifiées · {C.fr(total)} détections dans {len(rows)} carrés",
                           width=9.6, height=6.4)
    fig.subplots_adjust(left=0.07, right=0.70, top=0.85, bottom=0.10)
    ax.pcolormesh(np.arange(lon0, lon1 + 1), np.arange(lat0, lat1 + 1), grid, cmap=cmap, norm=norm,
                  edgecolors=C.SURFACE, linewidth=0.6)
    ax.set_aspect("equal")
    ax.grid(False)
    ax.spines["bottom"].set_visible(False)
    ax.set_xticks(range(115, 155, 10), [f"{v}° E" for v in range(115, 155, 10)])
    ax.set_yticks(range(-40, -9, 10), [f"{-v}° S" for v in range(-40, -9, 10)])
    ax.axhline(-23.44, color=C.INK_SOFT, linewidth=1.5, linestyle=(0, (6, 4)))
    ax.annotate("tropique du Capricorne, 23,4° S", (lon1, -23.44), xytext=(6, 0), textcoords="offset points",
                va="center", fontsize=9, color=C.INK_SOFT, annotation_clip=False)
    for r in rows[:3]:  # the three busiest squares get their rank
        ax.text(r["cell_lon"] + 0.5, r["cell_lat"] + 0.5, str(r["rank"]), ha="center", va="center", fontsize=7.5,
                fontweight="bold", color="#ffffff")
    labels = [f"{C.fr(a)} à {C.fr(b - 1)}" for a, b in zip(bounds[:-2], bounds[1:-1])] + [f"{C.fr(bounds[-2])} et plus"]
    handles = [plt.Rectangle((0, 0), 1, 1, color=color) for color in C.BLUE_RAMP[: len(labels)]]
    fig.legend(handles, labels, title="détections par carré", loc="upper left", bbox_to_anchor=(0.725, 0.80), alignment="left",
               handlelength=1.1, handleheight=1.1)
    fig.text(0.725, 0.42, "Les 5 carrés les plus actifs", fontsize=10, fontweight="bold", color=C.INK)
    for i, r in enumerate(rows[:5]):
        fig.text(0.725, 0.375 - i * 0.045,
                 f"{r['rank']}.  {-r['cell_lat']}° S, {r['cell_lon']}° E  ·  {C.fr(r['detections'])}", fontsize=9.6, color=C.INK)
    fig.text(0.725, 0.135, "coin sud-ouest de chaque carré", fontsize=8.2, color=C.INK_SOFT)
    C.source_note(fig, SOURCE)
    C.save(fig, path)
    half = next(r["rank"] for r in rows if r["cumulated_share_pct"] >= 50)
    north = sum(r["detections"] for r in rows if r["cell_lat"] >= -23)
    return [f"{len(rows)} squares with detections, {total:,} detections",
            "top 5: " + "; ".join(f"#{r['rank']} ({r['cell_lat']}, {r['cell_lon']}) {r['detections']:,} = {r['share_pct']} %" for r in rows[:5]),
            f"the {half} busiest squares ({100 * half / len(rows):.0f} % of the squares) hold 50 % of the detections",
            f"squares fully north of 23 S hold {100 * north / total:.1f} % of the detections"]


def chart_s3(rows: list[dict], context: dict, path: Path) -> list[str]:
    months = sorted({r["month"] for r in rows})
    index = {m: i for i, m in enumerate(months)}
    fig, ax = C.new_figure("Les feux sont-ils plus puissants le jour ou la nuit ?",
                           "Puissance radiative moyenne par détection (FRP, en MW), par mois · données vérifiées")
    names = {"N": ("Nuit (vers 1 h 30)", C.BLUE), "D": ("Jour (vers 13 h 30)", C.ORANGE)}
    facts = []
    for code in ("N", "D"):
        series = sorted((r for r in rows if r["daynight"] == code), key=lambda r: r["month"])
        x, y = [index[r["month"]] for r in series], [r["frp_mean_mw"] for r in series]
        ax.plot(x, y, color=names[code][1], linewidth=2, solid_capstyle="round", solid_joinstyle="round")
        C.end_label(ax, x[-1], y[-1], names[code][0], names[code][1])
        for year in sorted({r["year"] for r in series}):
            part = [r for r in series if r["year"] == year]
            power = sum(r["frp_mean_mw"] * r["detections_with_power"] for r in part) / sum(r["detections_with_power"] for r in part)
            facts.append(f"{year} {'day' if code == 'D' else 'night'}: {sum(r['detections'] for r in part):,} detections, mean {power:.2f} MW, "
                         f"saturated {sum(r['saturated_pct'] * r['detections'] for r in part) / sum(r['detections'] for r in part):.1f} %")
    ticks = [i for i, m in enumerate(months) if m[5:] in ("01", "07")]
    ax.set_xticks(ticks, [f"{C.MONTHS_FR[int(months[i][5:]) - 1]} {months[i][:4]}" for i in ticks])
    ax.set_xlim(-0.5, len(months) + 5.5)
    ax.set_ylim(0, None)
    ax.set_ylabel("FRP moyenne par détection (MW)")
    C.source_note(fig, SOURCE + " · heures locales approximatives du passage")
    C.save(fig, path)
    day = sum(r["detections"] for r in rows if r["daynight"] == "D")
    facts.append(f"all checked years: {100 * day / sum(r['detections'] for r in rows):.1f} % of the detections are made by day")
    return facts


def chart_s4(rows: list[dict], context: dict, path: Path) -> list[str]:
    periods = sorted({r["period"] for r in rows})
    style = {"0": ("feu de végétation présumé (type 0)", C.BLUE, "#ffffff"), "1": ("volcan actif (type 1)", "#f2a600", "#0b0b0b"),
             "2": ("autre source terrestre fixe (type 2)", C.ORANGE, "#ffffff"), "3": ("détection en mer (type 3)", C.AQUA, "#ffffff"),
             "NA": ("pas encore classé (temps réel)", C.GRAY_LIGHT, "#0b0b0b")}
    fig, ax = C.new_figure("Feux de végétation, ou autres sources de chaleur ?",
                           "Part des détections par type · la colonne « type » n'existe que dans les fichiers vérifiés",
                           height=4.6)
    fig.subplots_adjust(left=0.20, right=0.80, top=0.70, bottom=0.20)
    facts, notes = [], []
    for row_index, period in enumerate(reversed(periods)):
        left = 0.0
        part = sorted((r for r in rows if r["period"] == period), key=lambda r: r["type_code"])
        total = sum(r["detections"] for r in part)
        for r in part:
            name, color, ink = style[r["type_code"]]
            ax.barh(row_index, r["share_pct"], left=left, height=0.42, color=color, edgecolor=C.SURFACE, linewidth=2)
            if r["share_pct"] >= 12:
                ax.text(left + 1.2, row_index, f"{C.fr(r['share_pct'], 1)} %", va="center", ha="left", fontsize=10, color=ink)
            left += r["share_pct"]
        ax.text(101.5, row_index, f"{C.fr(total)} détections", va="center", ha="left", fontsize=9.6, color=C.INK)
        other = sum(r["detections"] for r in part if r["type_code"] in ("1", "2", "3"))
        unknown = sum(r["detections"] for r in part if r["type_code"] == "NA")
        facts.append(f"{period}: {total:,} detections | " + ", ".join(f"type {r['type_code']} {r['detections']:,} ({r['share_pct']} %)" for r in part))
        if "checked" in period:
            notes.append(f"{period[:4]} : {C.fr(100 * other / total, 2)} %")
        else:
            facts.append(f"{period}: {unknown:,} live detections have no type. With 0 instead of NULL they would all count as vegetation fires.")
    ax.set_yticks(range(len(periods)), [p.replace(" checked", " · vérifié").replace(" live", " · temps réel") for p in reversed(periods)])
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100], ["0 %", "25 %", "50 %", "75 %", "100 %"])
    ax.grid(False)
    ax.spines["bottom"].set_visible(False)
    used = [code for code in style if any(r["type_code"] == code for r in rows)]
    fig.legend([plt.Rectangle((0, 0), 1, 1, color=style[c][1]) for c in used], [style[c][0] for c in used], loc="upper left",
               bbox_to_anchor=(0.03, 0.865), ncols=2, handlelength=1.1, handleheight=1.0, columnspacing=1.6)
    fig.text(0.03, 0.085, "Part des sources autres que la végétation (types 1, 2, 3) :  " + "  ·  ".join(notes), fontsize=9.6, color=C.INK)
    C.source_note(fig, SOURCE)
    C.save(fig, path)
    return facts


def chart_s5(rows: list[dict], context: dict, path: Path) -> list[str]:
    days = sorted({r["month_day"] for r in rows})
    years = sorted({r["year"] for r in rows})
    live = max(r["year"] for r in rows if r["data_quality"] == "NRT")
    index = {d: i for i, d in enumerate(days)}
    fig, ax = C.new_figure(f"La semaine en cours face aux mêmes jours des années passées",
                           f"Détections par jour, du {int(days[0][3:])} au {int(days[-1][3:])} décembre (jours complets) · {live} : données temps réel, non vérifiées")
    fig.subplots_adjust(left=0.13)
    totals = defaultdict(int)
    for year in years:
        series = sorted((r for r in rows if r["year"] == year), key=lambda r: r["month_day"])
        x, y = [index[r["month_day"]] for r in series], [r["detections"] for r in series]
        totals[year] = sum(y)
        color = C.BLUE if year == live else C.GRAY
        ax.plot(x, y, color=color, linewidth=2.6 if year == live else 1.8, solid_capstyle="round", solid_joinstyle="round",
                zorder=4 if year == live else 2)
        ax.plot([x[0]], [y[0]], marker="o", markersize=6.5, color=color, markeredgecolor=C.SURFACE, markeredgewidth=1.6, zorder=5)
        ax.annotate(f"{year}" + (" (temps réel)" if year == live else ""), (x[0], y[0]), xytext=(-9, 0), textcoords="offset points",
                    va="center", ha="right", fontsize=10, color=C.INK, fontweight="bold" if year == live else "normal",
                    annotation_clip=False)
    ax.set_xticks(range(len(days)), [f"{int(d[3:])} déc." for d in days])
    ax.set_xlim(-0.2, len(days) - 0.7)
    ax.set_ylim(0, None)
    C.number_axis(ax)
    ax.yaxis.tick_right()
    ax.set_ylabel("détections par jour")
    ax.yaxis.set_label_position("right")
    C.source_note(fig, SOURCE + " · le jour le plus récent du fichier temps réel est écarté (incomplet)")
    C.save(fig, path)
    past = [totals[y] for y in years if y != live]
    return [", ".join(f"{y}: {totals[y]:,}" for y in years) + f" detections on the {len(days)} days",
            f"{live} against the mean of {len(past)} past years ({sum(past) / len(past):,.0f}): {100 * totals[live] / (sum(past) / len(past)) - 100:+.0f} %",
            f"{live} against {years[-2]}: {100 * totals[live] / totals[years[-2]] - 100:+.0f} %"]


def chart_s6(rows: list[dict], context: dict, path: Path) -> list[str]:
    static = sorted((r for r in rows if r["type_code"] == "2"), key=lambda r: r["month"])
    fig, ax = C.new_figure("Audit par voyage dans le temps : un chiffre avant et après correction",
                           f"Détections de type 2 (source terrestre fixe) en 2025 · table gold/type_monthly, versions {context['before']} et {context['after']}",
                           height=5.8)
    for i, r in enumerate(static):
        y = len(static) - 1 - i
        ax.plot([r["detections_before"], r["detections_after"]], [y, y], color=C.GRAY_LIGHT, linewidth=2, solid_capstyle="round", zorder=2)
        ax.plot([r["detections_before"]], [y], marker="o", markersize=8, color=C.BLUE_LIGHT, markeredgecolor=C.SURFACE, markeredgewidth=1.6, zorder=3)
        ax.plot([r["detections_after"]], [y], marker="o", markersize=8, color=C.BLUE_DARK, markeredgecolor=C.SURFACE, markeredgewidth=1.6, zorder=4)
        ax.annotate(f"{r['change']:+d}", (max(r["detections_before"], r["detections_after"]), y), xytext=(10, 0),
                    textcoords="offset points", va="center", fontsize=9.6, color=C.INK)
    ax.set_yticks(range(len(static)), [f"{C.MONTHS_FR[int(r['month'][5:]) - 1]}" for r in reversed(static)])
    ax.set_xlim(0, None)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=C.GRID, linewidth=0.8)
    ax.spines["bottom"].set_visible(False)
    C.number_axis(ax, "x")
    ax.set_xlabel("détections de type 2 par mois")
    handles = [plt.Line2D([], [], marker="o", linestyle="", markersize=8, color=C.BLUE_LIGHT),
               plt.Line2D([], [], marker="o", linestyle="", markersize=8, color=C.BLUE_DARK)]
    ax.legend(handles, [f"avant la correction (version {context['before']})", f"après la correction (version {context['after']})"],
              loc="lower left", borderaxespad=0.6)
    C.source_note(fig, SOURCE + " · lot de correction SIMULÉ et annoncé")
    C.save(fig, path)
    sums = {code: (sum(r["detections_before"] or 0 for r in rows if r["type_code"] == code),
                   sum(r["detections_after"] or 0 for r in rows if r["type_code"] == code)) for code in ("0", "2", "3")}
    return [f"type {code}: {b:,} before -> {a:,} after ({a - b:+,})" for code, (b, a) in sums.items()] + [
        f"total of 2025 before {sum(b for b, _ in sums.values()):,} = after {sum(a for _, a in sums.values()):,}",
        f"gold/type_monthly version {context['before']} (before the batch {CORRECTION_BATCH}) and version {context['after']} (after)"]


SCENARIOS = [
    ("S1", "S1_fire_season", "When is the fire season, and how does the activity change from year to year?", None, chart_s1),
    ("S2", "S2_active_places", "Where are the most active places?", None, chart_s2),
    ("S3", "S3_day_night_power", "How strong are the fires, by day and by night?", None, chart_s3),
    ("S4", "S4_detection_types", "Which detections are vegetation fires, and which are other heat sources?", "schema evolution", chart_s4),
    ("S5", "S5_week_vs_past_years", "How does the current week compare with the same days of past years?", None, chart_s5),
    ("S6", "S6_audit_time_travel", "What did we publish before the correction, and what do we publish after it?", "time travel", chart_s6),
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", help="run one scenario, for example S4")
    args = parser.parse_args()
    todo = [s for s in SCENARIOS if not args.only or s[0] == args.only.upper()]
    with proof_file("outputs/scenarios/scenarios_run.txt" if not args.only else f"outputs/scenarios/scenarios_run_{args.only.upper()}.txt"):
        con = storage.connect()
        versions = {}
        for name in GOLD:  # the scenarios see the GOLD tables only
            storage.register(con, name, f"gold/{name}")
            versions[name] = storage.table_version(f"gold/{name}")
        print("ANALYSIS SCENARIOS - every query reads gold tables only")
        print("gold versions read: " + ", ".join(f"{n} v{v}" for n, v in versions.items()))
        context = {}
        travel = lineage_versions(CORRECTION_BATCH, "gold/type_monthly")
        if travel:
            context["before"], context["after"] = travel
            storage.register(con, "type_monthly_before", "gold/type_monthly", travel[0])
            storage.register(con, "type_monthly_after", "gold/type_monthly", travel[1])
        done = 0
        for code, name, question, feature, chart in todo:
            section(f"{code}. {question}" + (f"   [lakehouse feature: {feature}]" if feature else ""))
            if code == "S6" and not travel:
                print("skipped: the correction batch is not processed yet. Run demo 2 first.")
                continue
            sql = (ROOT / "sql" / "scenarios" / f"{name}.sql").read_text(encoding="utf-8")
            result = con.execute(sql)
            columns = [d[0] for d in result.description]
            data = result.fetchall()
            OUT.mkdir(parents=True, exist_ok=True)
            with open(OUT / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(columns)
                writer.writerows(data)
            rows = [dict(zip(columns, r)) for r in data]
            facts = chart(rows, context, OUT / f"{name}.png")
            print(f"query sql/scenarios/{name}.sql -> {len(rows)} rows -> outputs/scenarios/{name}.csv and .png")
            print_table(columns, data[:8], max_width=34)
            if len(data) > 8:
                print(f"... ({len(data) - 8} more rows in the CSV file)")
            print("numbers for the interpretation:")
            for fact in facts:
                print(f"  - {fact}")
            done += 1
        print(f"\n{done} scenario(s) done. SCENARIOS OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
