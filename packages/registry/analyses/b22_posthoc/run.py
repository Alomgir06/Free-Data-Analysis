import itertools
import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, theme, util

NAMES = {"tukey": "Tukey-Kramer HSD", "games_howell": "Games-Howell", "holm": "Pairwise t-tests with pooled SD (Holm-adjusted)", "dunnett": "Dunnett's comparisons with a control"}


def run(df, p):
    m, a = p.get("method", "tukey"), util.alpha_of(p)
    res = Result(NAMES[m])
    g = data.groups(df, p["value"], p["group"], res)
    names, v = list(g), list(g.values())
    k, n = len(v), np.array([len(x) for x in v])
    mean, var = np.array([x.mean() for x in v]), np.array([x.var(ddof=1) for x in v])
    dfe = n.sum() - k
    mse = ((n - 1) * var).sum() / dfe
    if mse == 0 or (m == "games_howell" and (var == 0).any()):
        raise AnalysisError("no_variation", "A group has no variation, so these comparisons cannot be calculated.")
    rows = []
    if m == "dunnett":
        ctrl = str(p.get("control") or "")
        if ctrl not in names:
            raise AnalysisError("control", f"Type the control group's name exactly as it appears: {', '.join(names)}.")
        c = names.index(ctrl)
        o = [i for i in range(k) if i != c]
        d = stats.dunnett(*[v[i] for i in o], control=v[c], rng=np.random.default_rng(20260101))
        ci = d.confidence_interval(1 - a)
        for r, i in enumerate(o):
            rows.append({"Comparison": f"{names[i]} - {ctrl}", "Mean difference": mean[i] - mean[c], "CI low": ci.low[r], "CI high": ci.high[r], "Statistic": d.statistic[r], "Adjusted p": d.pvalue[r]})
        res.step("Dunnett p-values come from a seeded numerical integration, so repeat runs give the same answer.")
    else:
        for i, j in itertools.combinations(range(k), 2):
            diff = mean[i] - mean[j]
            if m == "games_howell":
                e = var[i] / n[i] + var[j] / n[j]
                dd = e**2 / ((var[i] / n[i]) ** 2 / (n[i] - 1) + (var[j] / n[j]) ** 2 / (n[j] - 1))
            else:
                e, dd = mse * (1 / n[i] + 1 / n[j]), dfe
            t = diff / np.sqrt(e)
            row = {"Comparison": f"{names[i]} - {names[j]}", "Mean difference": diff}
            if m == "holm":
                row.update({"Statistic": t, "df": dd, "Adjusted p": 2 * stats.t.sf(abs(t), dd)})
            else:
                h = stats.studentized_range.ppf(1 - a, k, dd) * np.sqrt(e / 2)
                row.update({"CI low": diff - h, "CI high": diff + h, "Statistic": t, "df": dd, "Adjusted p": stats.studentized_range.sf(abs(t) * 2**0.5, k, dd)})
            rows.append(row)
    t = pd.DataFrame(rows)
    if m == "holm":
        t["Adjusted p"] = util.adjust(t["Adjusted p"], "holm")
    sig = t["Adjusted p"] < a
    res.num(method=NAMES[m], k=k, n_pairs=len(t), n_sig=int(sig.sum()), smallest=t.loc[t["Adjusted p"].idxmin(), "Comparison"], p_min=t["Adjusted p"].min(), alpha=a)
    res.flag(any=sig.any())
    res.table("Descriptive statistics", util.summary(g))
    res.table(NAMES[m], t)
    fig, ax = theme.new(4.8, max(2.4, 0.38 * len(t) + 1.2))
    y = np.arange(len(t))[::-1]
    err = [t["Mean difference"] - t["CI low"], t["CI high"] - t["Mean difference"]] if "CI low" in t else None
    ax.errorbar(t["Mean difference"], y, xerr=err, fmt="o", capsize=3)
    ax.axvline(0, color="black", ls="--", lw=1)
    ax.set_yticks(y, t["Comparison"])
    ax.set_xlabel("Mean difference" + ("" if err is None else f" ({100 * (1 - a):g}% simultaneous CI)"))
    res.figure("differences", "Pairwise differences", fig)
    return res
