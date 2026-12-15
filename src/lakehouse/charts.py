"""One look for every chart of the project (static PNG files, for the slides).

Rules we follow (from a data-visualisation checklist, see docs/ai_usage.md):
  - the job of the data picks the form: lines for a trend, a grid for a map, one accent for "this one matters"
  - colours: 3 fixed colours for series (checked for colour-blind readers), one blue ramp for quantities,
    gray for "context" and for "unknown"
  - thin marks, light solid grid, labels written next to the marks, text always in dark ink
  - one y-axis per chart. The numbers behind each chart are in the CSV file next to it.
Chart texts are in French: the charts go into the French slides.
"""
from __future__ import annotations

import os
from pathlib import Path

from .config import ROOT

os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache" / "matplotlib"))  # keep matplotlib's cache inside the project
Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)

import matplotlib  # noqa: E402

matplotlib.use("Agg")  # draw into files, no window
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.colors import BoundaryNorm, ListedColormap  # noqa: E402

# Series colours, in a fixed order (validated: colour-blind separation and contrast on white)
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
SERIES = [BLUE, ORANGE, AQUA]
GRAY, GRAY_LIGHT = "#9c9c9c", "#c2c2c2"            # context, unknown
INK, INK_SOFT = "#191919", "#666666"                # text
GRID, AXIS, SURFACE = "#e7e7e7", "#c2c2c2", "#ffffff"
BLUE_LIGHT, BLUE_DARK = "#84b9f3", "#1757ac"        # two steps of one hue: before / after
BLUE_RAMP = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]  # light = few, dark = many

MONTHS_FR = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def fr(number: float, decimals: int = 0) -> str:
    """A number written the French way: 1 234 567,8"""
    text = f"{number:,.{decimals}f}".replace(",", " ").replace(".", ",")
    return text


def compact(number: float) -> str:
    """Axis ticks: 0, 100 k, 1,2 M"""
    if abs(number) >= 1_000_000:
        return f"{number / 1_000_000:.1f}".replace(".", ",").replace(",0", "") + " M"
    if abs(number) >= 10_000:
        return f"{number / 1000:.0f} k"
    return fr(number)


def number_axis(ax, axis: str = "y") -> None:
    """One style for all the ticks of an axis: full numbers under 10 000, else all in k, or all in M."""
    top = max(abs(v) for v in (ax.get_ylim() if axis == "y" else ax.get_xlim()))
    if top >= 2_000_000:
        fmt = lambda v, _: "0" if v == 0 else f"{v / 1_000_000:.1f}".replace(".", ",") + "\u00a0M"
    elif top >= 10_000:
        fmt = lambda v, _: "0" if v == 0 else f"{v / 1000:.0f}\u00a0k"
    else:
        fmt = lambda v, _: fr(v)
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


def installed_fonts() -> list[str]:
    """Our font wishes, in order, without the ones this computer does not have (matplotlib warns for each missing one)."""
    here = {font.name for font in font_manager.fontManager.ttflist}
    return [name for name in ("Segoe UI", "Helvetica Neue", "Arial", "DejaVu Sans") if name in here] or ["DejaVu Sans"]


def new_figure(title: str, subtitle: str, width: float = 9.6, height: float = 5.4):
    plt.rcParams.update({
        "font.family": installed_fonts(),
        "font.size": 10.5, "axes.edgecolor": AXIS, "axes.linewidth": 0.8, "axes.labelcolor": INK_SOFT,
        "xtick.color": INK_SOFT, "ytick.color": INK_SOFT, "text.color": INK, "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "legend.frameon": False,
    })
    fig, ax = plt.subplots(figsize=(width, height))
    fig.subplots_adjust(left=0.085, right=0.9, top=0.83, bottom=0.12)
    fig.text(0.03, 0.955, title, fontsize=14.5, fontweight="bold", color=INK, ha="left", va="center")
    fig.text(0.03, 0.905, subtitle, fontsize=9.8, color=INK_SOFT, ha="left", va="center")
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    return fig, ax


def end_label(ax, x, y, text: str, color: str, dx: float = 6, dy: float = 0) -> None:
    """A name written at the end of a line: a coloured dot next to dark text (text never wears the series colour)."""
    ax.plot([x], [y], marker="o", markersize=6.5, color=color, markeredgecolor=SURFACE, markeredgewidth=1.6, zorder=5,
            clip_on=False)
    ax.annotate(text, (x, y), xytext=(dx + 4, dy), textcoords="offset points", va="center", ha="left", fontsize=10,
                color=INK, annotation_clip=False)


def source_note(fig, text: str) -> None:
    fig.text(0.03, 0.02, text, fontsize=8.2, color=INK_SOFT, ha="left", va="bottom")


def save(fig, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200)
    plt.close(fig)


def blue_classes(bounds: list[float]):
    """A colour map with one blue step per class of values."""
    return ListedColormap(BLUE_RAMP[: len(bounds) - 1]), BoundaryNorm(bounds, len(bounds) - 1)
