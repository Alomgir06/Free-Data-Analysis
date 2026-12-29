import numpy as np
import pandas as pd
from matplotlib import colormaps
from matplotlib.colors import to_hex
from rda import Result, AnalysisError, data, reg, theme


def run(df, p):
    cs = reg.names(p, "items", "question")
    res = Result("Summary of Likert-type answers")
    data.need(df, *cs)
    if len(cs) > 40:
        raise AnalysisError("too_many", "Please choose at most 40 questions at a time.")
    text = {c: reg.labels(df[c].dropna()) for c in cs}
    empty = [c for c in cs if len(text[c]) == 0]
    if empty:
        raise AnalysisError("empty_column", f"Nobody answered '{empty[0]}'.")
    seen = set().union(*(t.unique() for t in text.values()))
    typed = [v.strip() for v in str(p.get("order") or "").split(",") if v.strip()]
    if typed:
        if len(set(typed)) != len(typed) or not seen <= set(typed):
            raise AnalysisError("order", f"Every answer in the data must be listed once. The answers are: {', '.join(sorted(seen)[:15])}.")
        levels = typed
    elif all(pd.api.types.is_numeric_dtype(df[c]) for c in cs):
        lo, hi = min(df[c].min() for c in cs), max(df[c].max() for c in cs)
        if any((df[c].dropna() % 1 != 0).any() for c in cs) or hi - lo > 10:
            raise AnalysisError("not_scale", "These columns do not look like answers on a scale of whole numbers.")
        levels = [str(int(v)) for v in range(int(lo), int(hi) + 1)]
    else:
        levels = sorted(seen)
        res.note("The answers are text and no order was given, so they were put in alphabetical order. Please type the order of your scale.")
    k = len(levels)
    if not 2 <= k <= 11:
        raise AnalysisError("level_count", f"A scale of 2 to 11 answers is needed; {k} were found.")
    n = {c: np.array([(text[c] == v).sum() for v in levels]) for c in cs}
    res.step("; ".join(f"{c}: {len(df) - n[c].sum()} without an answer" for c in cs if len(df) > n[c].sum()) or f"All {len(df)} people answered every question chosen.")
    pct = np.array([100 * n[c] / n[c].sum() for c in cs])
    score = {c: np.repeat(np.arange(1, k + 1), n[c].astype(np.intp)) for c in cs}
    top, low = pct[:, (k + 1) // 2:].sum(1), pct[:, :k // 2].sum(1)
    b, w = int(np.argmax(top)), int(np.argmin(top))
    res.num(k=len(cs), n=len(df), levels=k, best=cs[b], best_pct=top[b], worst=cs[w], worst_pct=top[w])
    res.table("Answers, %", pd.DataFrame(pct, columns=levels).assign(Question=cs, n=[int(n[c].sum()) for c in cs])[["Question", "n", *levels]])
    res.table("Summary", pd.DataFrame([{"Question": c, "n": len(s), "Lower half %": low[i], **({"Middle %": pct[i, k // 2]} if k % 2 else {}), "Upper half %": top[i], "Median (position)": np.median(s), "Q1": np.percentile(s, 25), "Q3": np.percentile(s, 75),
                                         "Mean (position)": s.mean(), "SD": s.std(ddof=1) if len(s) > 1 else None} for i, (c, s) in enumerate(score.items())]))
    res.note("Positions count from 1 at the lowest answer. Report the median for single questions; means treat the steps as equal, which is better defended for a sum of several items.")
    fig, ax = theme.new(6.4, max(2.4, 0.42 * len(cs) + 1.3))
    mid = pct[:, k // 2] / 2 if k % 2 else 0
    left, y = -(low + mid), np.arange(len(cs))[::-1]
    shades = [to_hex(colormaps["RdBu"](v)) for v in np.linspace(0.1, 0.9, k)]
    for j, v in enumerate(levels):
        ax.barh(y, pct[:, j], left=left, color=shades[j], height=0.7, label=v)
        left = left + pct[:, j]
    ax.axvline(0, color="black", linewidth=0.8)
    end = 25 * np.ceil(max(np.abs(left).max(), (low + mid).max()) / 25)
    at = np.arange(-end, end + 1, 25)
    ax.set_xticks(at, [f"{abs(v):g}" for v in at])
    ax.set_xlim(-end, end)
    ax.set_yticks(y, cs)
    ax.set_xlabel("% of answers")
    ax.legend(loc="center left", bbox_to_anchor=(1, 0.5))
    res.figure("bars", "Diverging bar chart", fig)
    return res
