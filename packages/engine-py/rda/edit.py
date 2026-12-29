"""Changing how a finished figure looks: names, colours, sizes, axis limits.

The data drawn never change here. `describe` returns everything that can be
edited, and `apply` always takes that complete description, so applying the
first description again gives the original figure back."""
import math
from matplotlib import rcParams
from matplotlib.collections import Collection
from matplotlib.colors import to_hex, to_rgba
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.text import Text
from matplotlib.ticker import FixedFormatter, FuncFormatter
from .result import AnalysisError
from .theme import COLORS

PALETTE = [c.lower() for c in COLORS if c != "#000000"]
LEGEND = {"best": "Best place inside", "upper right": "Top right", "upper left": "Top left", "lower right": "Bottom right",
          "lower left": "Bottom left", "outside": "Outside, right", "none": "Hidden"}
MAX_PIXELS = 60e6


def _names(axis):
    """Tick names when the axis shows categories; None when it shows numbers."""
    f = axis.get_major_formatter()
    # set_xticks(places, names) stores the names in a FuncFormatter.
    if isinstance(f, (FixedFormatter, FuncFormatter)) or type(f).__name__ == "StrCategoryFormatter":
        return [t.get_text() for t in axis.get_ticklabels()] or None
    return None


def _paints(fig):
    """Every coloured part of the data drawing, with the colours it started with."""
    out = []
    for ax in fig.axes:
        leg = ax.get_legend()
        arts = [*ax.lines, *ax.patches, *ax.collections]
        if leg:
            arts += [a for a in leg.findobj() if isinstance(a, (Line2D, Patch, Collection)) and a is not leg.legendPatch]
        for a in arts:
            props = ("color", "markerfacecolor", "markeredgecolor") if isinstance(a, Line2D) else ("facecolor", "edgecolor")
            for k in props:
                v = getattr(a, f"get_{k}")()
                if isinstance(a, Collection):
                    if len(v) == 1:
                        out.append((a, k, tuple(v[0])))
                elif not isinstance(v, str) or v not in ("auto", "none"):
                    out.append((a, k, to_rgba(v)))
    return [(a, k, v) for a, k, v in out if to_hex(v) in PALETTE]


def _settle(fig):
    """Lay the figure out until nothing moves; square panels need several passes."""
    old = None
    for _ in range(12):
        fig.draw_without_rendering()
        now = [v for ax in fig.axes for v in ax.get_position().bounds]
        if old and max(abs(a - b) for a, b in zip(now, old)) < 1e-6:
            break
        old = now


def _start(fig):
    if hasattr(fig, "_rda"):
        return fig._rda
    _settle(fig)
    axes = []
    for ax in fig.axes:
        leg = ax.get_legend()
        names = [_names(ax.xaxis), _names(ax.yaxis)]
        axes.append({"names": names, "ticks": [ax.get_xticks(), ax.get_yticks()], "lim": [ax.get_xlim(), ax.get_ylim()],
                     "sizes": [(t, t.get_fontsize()) for t in [ax.title, ax.xaxis.label, ax.yaxis.label, *ax.texts,
                                                              *([*leg.get_texts(), leg.get_title()] if leg else [])]]})
    paints = _paints(fig)
    used = [c for c in PALETTE if any(to_hex(v) == c for _, _, v in paints)]
    fig._rda = {"axes": axes, "paints": paints, "used": used, "font": float(rcParams["font.size"])}
    return fig._rda


def describe(fig):
    s = _start(fig)
    labels = {}
    panels = []
    for ax, o in zip(fig.axes, s["axes"]):
        leg = ax.get_legend()
        if leg:
            for h, t in zip(leg.legend_handles, leg.get_texts()):
                for a in h.findobj():
                    for b, _, v in s["paints"]:
                        if b is a:
                            labels.setdefault(to_hex(v), t.get_text())
        numeric = [n is None and not ax.images and len(o["ticks"][i]) > 0 for i, n in enumerate(o["names"])]
        panels.append({"title": ax.get_title(), "xlabel": ax.get_xlabel(), "ylabel": ax.get_ylabel(),
                       "xnames": o["names"][0], "ynames": o["names"][1],
                       "xlim": [None, None] if numeric[0] else None, "ylim": [None, None] if numeric[1] else None,
                       "legend": [t.get_text() for t in leg.get_texts()] if leg else None,
                       "legendTitle": leg.get_title().get_text() if leg else None,
                       "legendPlace": ("outside" if leg._bbox_to_anchor is not None else "best") if leg else None})
    w, h = fig.get_size_inches()
    return {"width": float(w), "height": float(h), "font": s["font"], "panels": panels,
            "colors": [{"from": c, "to": c, "label": labels.get(c, "")} for c in s["used"]]}


def _number(v, what, lo, hi):
    if not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
        raise AnalysisError("figure_edit", f"{what} must be between {lo:g} and {hi:g}.")
    return float(v)


def _limits(want, lim, what):
    lo, hi = (o if w is None else float(w) for w, o in zip(want, lim))
    if lo == hi or (hi < lo) != (lim[1] < lim[0]):
        raise AnalysisError("figure_edit", f"On the {what} axis, the start must be smaller than the end.")
    return lo, hi


def apply(fig, e):
    s = _start(fig)
    # Check everything first, so a refused edit leaves the figure as it was.
    w, h = _number(e["width"], "The width in inches", 1.5, 14), _number(e["height"], "The height in inches", 1.5, 14)
    scale = _number(e["font"], "The text size", 4, 30) / s["font"]
    lims = [[_limits(p[k], o["lim"][i], k[0]) if p[k] else None for i, k in enumerate(("xlim", "ylim"))]
            for p, o in zip(e["panels"], s["axes"])]
    new = {c["from"]: to_rgba(c["to"]) for c in e["colors"]}

    fig.set_size_inches(w, h)
    for ax, p, o, lim in zip(fig.axes, e["panels"], s["axes"], lims):
        ax.set_title(p["title"])
        ax.set_xlabel(p["xlabel"])
        ax.set_ylabel(p["ylabel"])
        for i, (axis, k) in enumerate(((ax.xaxis, "xnames"), (ax.yaxis, "ynames"))):
            if p[k] is not None:
                axis.set_ticks(o["ticks"][i], labels=[str(n) for n in p[k]])
            (ax.set_xlim if i == 0 else ax.set_ylim)(lim[i] or o["lim"][i], auto=False)
        ax.tick_params(axis="both", labelsize=s["font"] * scale)
        leg = ax.get_legend()
        if leg:
            for t, n in zip(leg.get_texts(), p["legend"]):
                t.set_text(n)
            leg.set_title(p["legendTitle"])
            place = p["legendPlace"]
            if place not in LEGEND:
                raise AnalysisError("figure_edit", "Unknown legend position.")
            leg.set_visible(place != "none")
            leg.set_in_layout(place != "none")
            leg.set_bbox_to_anchor((1, 0.5) if place == "outside" else None)
            leg.set_loc({"outside": "center left", "none": "best"}.get(place, place))
        for t, size in o["sizes"]:
            t.set_fontsize(size * scale)
        # Names are plain text: a "$" typed by the user must not start a formula.
        for t in ax.findobj(Text):
            t.set_parse_math(False)
    for a, k, v in s["paints"]:
        getattr(a, f"set_{k}")((*new[to_hex(v)][:3], v[3]))
    _settle(fig)


def check_size(fig, fmt, dpi):
    w, h = fig.get_size_inches()
    if fmt in ("png", "tiff") and w * h * dpi * dpi > MAX_PIXELS:
        raise AnalysisError("figure_size", f"This picture would be {w * dpi:.0f} × {h * dpi:.0f} pixels, which is too large for a browser. "
                            "Please lower the resolution or the size, or use PDF or SVG, which stay sharp at any size.")
