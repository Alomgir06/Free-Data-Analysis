import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, reg, text, theme, util


def run(df, p):
    res = Result("Correspondence analysis")
    r = p["rows"]
    if p.get("layout", "cases") == "table":
        vs = reg.names(p, "values", "count")
        d = data.complete(df, [r] + vs, res, vs)
        if d[r].astype(str).duplicated().any():
            raise AnalysisError("repeated", f"'{r}' names the same row twice. Every row of a finished table needs its own name.")
        t, cname = pd.DataFrame(d[vs].to_numpy(float), index=d[r].astype(str), columns=vs), "Column"
    else:
        c, w = p["cols"], p.get("count") or None
        d = data.complete(df, [r, c] + ([w] if w else []), res, [w] if w else [])
        for x in (r, c):
            if d[x].nunique() > 100:
                raise AnalysisError("too_many_levels", f"'{x}' has {d[x].nunique()} different values; at most 100 can be mapped.")
        if w and (d[w] < 0).any():
            raise AnalysisError("negative", f"'{w}' contains negative numbers, so it cannot hold counts.")
        t, cname = pd.crosstab(d[r].astype(str), d[c].astype(str), values=d[w] if w else None, aggfunc="sum" if w else None).fillna(0), c
    if (t.to_numpy() < 0).any():
        raise AnalysisError("negative", "The table contains negative numbers, so it cannot hold counts.")
    keep = t.loc[t.sum(axis=1) > 0, t.sum() > 0]
    if keep.shape != t.shape:
        res.step(f"Left out {t.shape[0] - keep.shape[0]} rows and {t.shape[1] - keep.shape[1]} columns without any count.")
    t = keep
    if min(t.shape) < 2:
        raise AnalysisError("too_small", "At least two row categories and two column categories with counts are needed.")
    if max(t.shape) > 100:
        raise AnalysisError("too_many_levels", "At most 100 rows and 100 columns can be mapped.")
    N = t.to_numpy(float)
    n = N.sum()
    P = N / n
    rm, cm = P.sum(1), P.sum(0)
    E = np.outer(rm, cm)
    u, s, vt = np.linalg.svd((P - E) / np.sqrt(E), full_matrices=False)
    m = min(N.shape) - 1
    ev = s[:m] ** 2
    total = ev.sum()
    if total < 1e-12:
        raise AnalysisError("no_relation", "Every row has exactly the same proportions, so there is no relation to map.")
    F, G = u[:, :m] * s[:m] / np.sqrt(rm)[:, None], vt[:m].T * s[:m] / np.sqrt(cm)[:, None]
    # The direction of an axis is arbitrary; the row point farthest from the centre is put on the positive side.
    turn = np.sign(F[np.abs(F).argmax(0), range(m)])
    turn[turn == 0] = 1
    F, G = F * turn, G * turn
    chi, dof = n * total, (N.shape[0] - 1) * (N.shape[1] - 1)
    pv = stats.chi2.sf(chi, dof)
    pct = 100 * ev / total
    plane = m > 1 and pct[1] > 1e-8
    res.num(chi2=chi, df=dof, p=pv, n=int(n) if n == round(n) else n, inertia=total, dim1=pct[0], shown=pct[:2].sum(), axes=m)
    if plane:
        res.num(dim2=pct[1])
    res.flag(significant=pv < util.alpha_of(p), plane=plane)
    low = (n * E < 5).mean()
    if low > 0.2:
        res.note(f"{100 * low:.0f}% of the expected counts are below 5, so the chi-square p value is only approximate. The map does not depend on it.")
    if not np.allclose(N, np.round(N)):
        res.note("The table holds numbers that are not whole. The chi-square test is only valid for counts.")
    res.table("Inertia of the axes", pd.DataFrame({"Axis": range(1, m + 1), "Eigenvalue": ev, "% of inertia": pct, "Cumulative %": pct.cumsum()}))
    res.table("Counts", t.reset_index(names=r))
    q = min(m, 2)
    for names, X, mass, title in ((t.index, F, rm, "Rows"), (t.columns, G, cm, "Columns")):
        d2 = (X ** 2).sum(1)
        o = pd.DataFrame({r if title == "Rows" else cname: list(names), "Mass": mass, "Share of inertia %": 100 * mass * d2 / total})
        for j in range(q):
            o[f"Axis {j + 1}"] = X[:, j]
            o[f"Contribution to axis {j + 1} %"] = 100 * mass * X[:, j] ** 2 / ev[j] if ev[j] > 1e-14 else np.nan
            o[f"Quality on axis {j + 1} (cos²)"] = X[:, j] ** 2 / np.where(d2 > 0, d2, np.nan)
        res.table(title, o)
    names = [text.drawable(list(map(str, t.index)), res), text.drawable(list(map(str, t.columns)), res)]
    fig, ax = theme.new(6.6, 4.6 if plane else 2.6)
    ax.axhline(0, color="#999999", linewidth=0.7)
    ax.axvline(0, color="#999999", linewidth=0.7)
    for X, ns, mark, l, col in zip((F, G), names, "o^", (r, cname if cname != "Column" else "Columns"), theme.COLORS):
        y = X[:, 1] if plane else np.zeros(len(X))
        ax.scatter(X[:, 0], y, marker=mark, s=30, color=col, label=l, zorder=3, linewidths=0)
        for i, (x_, y_, w_) in enumerate(zip(X[:, 0], y, ns)):
            ax.annotate(w_, (x_, y_), xytext=(4, 4) if plane else (0, 7 if mark == "o" else -9), textcoords="offset points", fontsize="small", **({} if plane else {"rotation": 45, "ha": "left" if mark == "o" else "right", "va": "bottom" if mark == "o" else "top"}))
    ax.margins(0.12)
    ax.set_xlabel(f"Axis 1 ({pct[0]:.1f}%)")
    if plane:
        ax.set_ylabel(f"Axis 2 ({pct[1]:.1f}%)")
        # A square map with the same scale on both axes, so that distances can be read.
        lims = [ax.get_xlim(), ax.get_ylim()]
        half = max(hi - lo for lo, hi in lims) / 2
        ax.set_xlim(sum(lims[0]) / 2 - half, sum(lims[0]) / 2 + half)
        ax.set_ylim(sum(lims[1]) / 2 - half, sum(lims[1]) / 2 + half)
        ax.set_aspect("equal")
    else:
        ax.set_yticks([])
        ax.set_ylim(-1, 1)
    ax.legend(loc="center left", bbox_to_anchor=(1, 0.5))
    res.figure("map", "Map", fig)
    fig, ax = theme.new()
    k = min(m, 15)
    ax.bar(range(1, k + 1), pct[:k], color=theme.COLORS[0], alpha=0.6)
    ax.set_xticks(range(1, k + 1))
    ax.set_xlabel("Axis")
    ax.set_ylabel("% of inertia")
    res.figure("scree", "Inertia", fig)
    return res
