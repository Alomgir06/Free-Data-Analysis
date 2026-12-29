"""Graphs of values an MD program has already calculated, against time.

Frames of one simulation are not independent, so nothing here reports a p-value
or a confidence interval."""
import re
import numpy as np
import pandas as pd
from . import data, theme
from .result import AnalysisError, Result

_UNITS = {"nm": "nm", "nm²": "nm²", "nm^2": "nm²", "nm2": "nm²", "å": "Å", "a": "Å", "angstrom": "Å",
          "å²": "Å²", "a²": "Å²", "å^2": "Å²", "a^2": "Å²", "å2": "Å²", "a2": "Å²"}


def _unit(name):
    m = re.search(r"\(([^()]*)\)\s*$", name)
    return m[1].strip().lower() if m else ""


def _label(name):
    return re.sub(r"\s*\([^()]*\)\s*$", "", name) or name


def time_series(df, p, quantity, axis, area=False):
    res = Result(f"{quantity} against time (graph and summary)")
    tcol, cols = p["time"], p["values"]
    if not cols:
        raise AnalysisError("column", "Please choose at least one column to draw.")
    if tcol in cols:
        raise AnalysisError("same_column", "The time column cannot also be drawn as a value.")
    if len(cols) > len(theme.COLORS):
        raise AnalysisError("too_many", f"Please choose at most {len(theme.COLORS)} lines for one graph.")
    t = data.numeric(df, tcol)

    tu = p.get("time_unit", "auto")
    if tu == "auto":
        tu = _unit(tcol)
        if tu not in ("ps", "ns"):
            raise AnalysisError("units", f"The name '{tcol}' does not say whether time is in ps or ns. Please choose the time unit.")
    if tu == "ps":
        t = t / 1000
        res.step("Converted time from ps to ns (divided by 1000).")
    xname = "Frame" if tu == "frame" else "ns"

    sq = "²" if area else ""
    want = p.get("show", "nm") + sq
    factor = 100 if area else 10
    start, window = p.get("start"), p.get("window")
    start = float(t.min()) if start in ("", None) else float(start)
    window = 0.0 if window in ("", None) else float(window)
    if window < 0:
        raise AnalysisError("window", "The running-average window cannot be negative.")

    rows, drawn = [], []
    for c in cols:
        v, u = data.numeric(df, c), p.get("value_unit", "auto")
        u = _UNITS.get(_unit(c)) if u == "auto" else u + sq
        if u not in ("nm" + sq, "Å" + sq):
            raise AnalysisError("units", f"The name '{c}' does not give a unit of nm{sq} or Å{sq}. Please choose the unit of the values.")
        if u != want:
            v = v * factor if want.startswith("Å") else v / factor
            res.step(f"Converted '{c}' from {u} to {want}.")
        d = pd.DataFrame({"t": t, "v": v}).dropna()
        if len(d) < len(df):
            res.step(f"'{c}' has no value at {len(df) - len(d)} of {len(df)} rows; these were left out.")
        if not d["t"].is_monotonic_increasing:
            d = d.sort_values("t", kind="stable")
            res.step(f"The rows of '{c}' were not in time order, so they were sorted by time.")
        use = d[d["t"] >= start]
        if len(use) < 2:
            raise AnalysisError("start", f"'{c}' has fewer than 2 values from {start:g} onwards. Please choose an earlier start.")
        row = {"Line": _label(c), f"From ({xname})": use["t"].iloc[0], f"To ({xname})": use["t"].iloc[-1], "Frames": len(use),
               f"Mean ({want})": use["v"].mean(), f"SD ({want})": use["v"].std(ddof=1), f"Min ({want})": use["v"].min(),
               f"Max ({want})": use["v"].max()}
        smooth = None
        if window:
            gap = np.diff(d["t"])
            if gap.min() <= 0 or gap.max() - gap.min() > 0.01 * np.median(gap):
                raise AnalysisError("spacing", f"The frames of '{c}' are not evenly spaced, so a running average cannot be drawn. Set the window to 0.")
            k = int(round(window / np.median(gap)))
            k += 1 - k % 2
            if k < 3 or k > len(d):
                raise AnalysisError("window", f"The running-average window must cover at least 2 and at most {len(d)} frames of '{c}'.")
            smooth = d["v"].rolling(k, center=True).mean()
            row[f"Highest running average ({want})"] = smooth.max()
            res.step(f"Running average of '{c}': centred, {k} frames. It is only drawn; the summary uses the original values.")
        rows.append(row)
        drawn.append((_label(c), d, use, smooth))
    res.step(f"The summary uses frames from {start:g} {xname} onwards.")
    names = [r["Line"] for r in rows]
    if len(set(names)) < len(names):
        for r, c in zip(rows, cols):
            r["Line"] = c
        drawn = [(c, *d[1:]) for c, d in zip(cols, drawn)]

    fig, ax = theme.new(6.2, 3.4)
    for i, (n, d, _, s) in enumerate(drawn):
        col = theme.COLORS[i]
        ax.plot(d["t"], d["v"], color=col, lw=0.7, alpha=0.3 if s is not None else 0.9, label=None if s is not None else n)
        if s is not None:
            ax.plot(d["t"], s, color=col, label=n)
    if start > drawn[0][1]["t"].min():
        ax.axvline(start, color="black", lw=0.8, ls=":")
    ax.set_xlabel("Frame" if tu == "frame" else "Time (ns)")
    ax.set_ylabel(f"{axis} ({want})")
    ax.margins(x=0.01)
    if len(drawn) > 1:
        ax.legend(loc="best")
    res.figure("time", f"{quantity} against time", fig)

    fig, ax = theme.new()
    lo, hi = min(u["v"].min() for _, _, u, _ in drawn), max(u["v"].max() for _, _, u, _ in drawn)
    edges = np.linspace(lo, hi, 41) if hi > lo else 10
    for i, (n, _, u, _) in enumerate(drawn):
        ax.hist(u["v"], bins=edges, density=True, color=theme.COLORS[i], alpha=0.5, label=n)
    ax.set_xlabel(f"{axis} ({want})")
    ax.set_ylabel("Probability density")
    if len(drawn) > 1:
        ax.legend(loc="best")
    res.figure("distribution", f"Distribution of {quantity}", fig)

    f = list(rows[0].values())
    res.num(name=f[0], begin=f[1], end=f[2], frames=f[3], mean=f[4], sd=f[5], low=f[6], high=f[7], unit=want, tunit="frame" if tu == "frame" else "ns", lines=len(rows))
    res.flag(several=len(rows) > 1, smoothed=window > 0, timed=tu != "frame")
    res.table("Summary", pd.DataFrame(rows))
    res.note("Frames of one simulation depend on each other, so the SD describes fluctuation within the run and no p-value is given. To compare systems, repeat each simulation.")
    return res
