import itertools
import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, reg, theme, util

NAMES = {"lsd": "Fisher's least significant difference", "duncan": "Duncan's multiple range test", "tukey": "Tukey's honestly significant difference"}


def compare(means, ms, df, r, method, a):
    """Pairs and letters for equally replicated means; `r` values stand behind each mean."""
    m = means.sort_values(ascending=False, kind="stable")
    v, k, se = m.to_numpy(), len(m), np.sqrt(ms / r)
    q = stats.studentized_range

    def limit(span):
        if method == "lsd":
            return stats.t.ppf(1 - a / 2, df) * np.sqrt(2) * se
        return se * (q.ppf(1 - a, k, df) if method == "tukey" else q.ppf((1 - a) ** (span - 1), span, df))
    lim = {s: limit(s) for s in range(2, k + 1)}
    # With equal replication, means that do not differ form unbroken runs in the sorted list.
    runs = []
    for i in range(k):
        j = max([i] + [e for e in range(i + 1, k) if v[i] - v[e] < lim[e - i + 1]])
        if not runs or j > runs[-1][1]:
            runs.append((i, j))
    letters = ["".join(chr(97 + n) if n < 26 else f"({n + 1})" for n, (s, e) in enumerate(runs) if s <= i <= e) for i in range(k)]
    rows = []
    for i, j in itertools.combinations(range(k), 2):
        d, s = v[i] - v[j], j - i + 1
        if method == "lsd":
            pv = 2 * stats.t.sf(d / (np.sqrt(2) * se), df)
        elif method == "tukey":
            pv = q.sf(d / se, k, df)
        else:
            pv = 1 - q.cdf(d / se, s, df) ** (1 / (s - 1))
        rows.append({"Higher": m.index[i], "Lower": m.index[j], "Difference": d, "Least difference needed": lim[s], "p": pv, "Different": "no" if any(s_ <= i and j <= e_ for s_, e_ in runs) else "yes"})
    return pd.DataFrame({"Mean": v, "Letters": letters}, index=m.index), pd.DataFrame(rows)


def run(df, p):
    y, blk, A, B, how, a = p["value"], p["block"], p["treatment"], p.get("sub") or None, p.get("method", "lsd"), util.alpha_of(p)
    res = Result("Split-plot analysis of variance" if B else "Analysis of variance, randomised complete block design")
    keys = [blk, A] + ([B] if B else [])
    d = data.complete(df, [y, *keys], res, [y])
    for c in keys:
        d[c] = reg.labels(d[c])
    size = [d[c].nunique() for c in keys]
    if min(size) < 2:
        raise AnalysisError("group_count", "At least two blocks and two levels of every treatment are needed.")
    if d.duplicated(keys).any() or len(d) != np.prod(size):
        raise AnalysisError("unbalanced", f"Every combination must occur exactly once in every block. That needs {int(np.prod(size))} complete rows; there are {len(d)}, or some combinations are repeated. Average repeated samples from one plot first.")
    r, ka = size[:2]
    v, gm = d[y].astype(float), d[y].mean()
    ss = lambda by: ((d.groupby(by)[y].transform("mean") - gm) ** 2).sum()
    tot, sb, sa = ((v - gm) ** 2).sum(), ss(blk), ss(A)
    rows = []

    def row(name, s, f, err=None):
        F = s / f / err[0] if err else None
        rows.append({"Source": name, "SS": s, "df": f, "MS": s / f, "F": F, "p": stats.f.sf(F, f, err[1]) if err else None})
        return rows[-1]
    if B:
        kb = size[2]
        ea = ss([blk, A]) - sb - sa
        sB, sab = ss(B), ss([A, B]) - sa - ss(B)
        eb = tot - sb - sa - ea - sB - sab
        dfa, dfb = (r - 1) * (ka - 1), ka * (r - 1) * (kb - 1)
        main, per = (ea / dfa, dfa), r * kb
    else:
        eb, dfb, per = tot - sb - sa, (r - 1) * (ka - 1), r
        main = (eb / dfb, dfb)
    if min(eb, main[0]) <= 1e-12 * tot:
        raise AnalysisError("no_variation", "There is no variation left after blocks and treatments, so nothing can be tested.")
    row(blk, sb, r - 1, main)
    ra = row(A, sa, ka - 1, main)
    if B:
        row("Main-plot error", ea, dfa)
        sub = (eb / dfb, dfb)
        rb, ri = row(B, sB, kb - 1, sub), row(f"{A} × {B}", sab, (ka - 1) * (kb - 1), sub)
    row("Sub-plot error" if B else "Error", eb, dfb)
    res.num(value=y, treatment=A, sub=B or "", blocks=r, method=NAMES[how], alpha=a, F=ra["F"], df1=ka - 1, df2=main[1], p=ra["p"], cv=100 * np.sqrt(main[0]) / abs(gm) if gm else None, mean=gm)
    if B:
        res.num(F_sub=rb["F"], df1_sub=kb - 1, df2_sub=dfb, p_sub=rb["p"], F_int=ri["F"], df1_int=(ka - 1) * (kb - 1), p_int=ri["p"], cv_sub=100 * np.sqrt(eb / dfb) / abs(gm) if gm else None)
    res.flag(significant=ra["p"] < a, split=bool(B), sub_significant=bool(B) and rb["p"] < a, interaction=bool(B) and ri["p"] < a)
    res.table("Analysis of variance", pd.DataFrame(rows))
    todo = [(A, main, per)] + ([(B, sub, r * ka)] if B else [])
    fig, axes = theme.new(max(3.6, 0.75 * sum(size[1:]) + 1.5 * len(todo)), 3.4, ncols=len(todo), squeeze=False, sharey=True)
    for i, (c, (ms, f), n) in enumerate(todo):
        lets, pairs = compare(d.groupby(c)[y].mean(), ms, f, n, how, a)
        g = d.groupby(c)[y]
        order = list(dict.fromkeys(reg.labels(df[c].dropna().sort_values())))
        m = lets.loc[order]
        res.table(f"Means of {c}", pd.DataFrame({c: lets.index, "n": n, "Mean": lets["Mean"], "SE": np.sqrt(ms / n), "Letters": lets["Letters"]}))
        res.table(f"Pairs of {c}", pairs)
        ax, se = axes[0, i], np.sqrt(ms / n)
        ax.bar(range(len(m)), m["Mean"], width=0.65, color=theme.COLORS[i], alpha=0.5, edgecolor=theme.COLORS[i])
        ax.errorbar(range(len(m)), m["Mean"], yerr=se, fmt="none", color="black", capsize=4)
        for j, (h, l) in enumerate(zip(m["Mean"], m["Letters"])):
            ax.text(j, max(h, 0) + se * 1.25, l, ha="center", va="bottom")
        ax.set_xticks(range(len(m)), list(m.index))
        ax.set_xlabel(c)
    axes[0, 0].set_ylabel(f"{y} (mean, SE)")
    lo, hi = axes[0, 0].get_ylim()
    axes[0, 0].set_ylim(lo, hi + 0.1 * (hi - lo))
    if B:
        res.table("Means of every combination", d.groupby([A, B])[y].agg(["mean", "std"]).reset_index().rename(columns={"mean": "Mean", "std": "SD"}))
    if how == "lsd" and max(size[1:]) > 3:
        res.note("LSD does not correct for the number of pairs. With many treatments, chance differences become likely; Tukey's HSD is stricter.")
    if how == "duncan":
        res.note("Duncan's test is common in agriculture but finds chance differences more often than Tukey's HSD.")
    e = v - (d.groupby([A, B] if B else A)[y].transform("mean") + d.groupby([blk, A] if B else blk)[y].transform("mean") - (d.groupby(A)[y].transform("mean") if B else gm))
    if len(e) <= 5000:
        w = stats.shapiro(e)
        res.table("Check: are the residuals normal?", util.one_row(W=w.statistic, p=w.pvalue))
    res.figure("means", "Means with letters", fig)
    return res
