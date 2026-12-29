import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, theme, util


def run(df, p):
    mc = p.get("method", "fisher") == "mcnemar"
    res = Result("McNemar's test" if mc else "Fisher's exact test (two-sided)")
    r, c, a = p["row"], p["column"], util.alpha_of(p)
    d = data.complete(df, [r, c], res)
    x, y = d[r].astype(str), d[c].astype(str)
    lev = sorted(set(x) | set(y)) if mc else None
    if (mc and len(lev) != 2) or (not mc and (x.nunique() != 2 or y.nunique() != 2)):
        raise AnalysisError("not_2x2", "This test needs exactly two categories" + (", with the same labels in both columns." if mc else " in each column."))
    t = pd.crosstab(x, y)
    if mc:
        t = t.reindex(index=lev, columns=lev, fill_value=0)
    m = t.to_numpy()
    res.num(row=r, column=c, n=int(m.sum()), conf=100 * (1 - a))
    res.table("Observed counts", t.reset_index(names=r))
    if mc:
        b, k = int(m[0, 1]), int(m[1, 0])
        if b + k == 0:
            raise AnalysisError("no_variation", "No pair changed category, so there is nothing to test.")
        chi = max(abs(b - k) - 1, 0) ** 2 / (b + k)
        ex, ap = stats.binomtest(b, b + k).pvalue, stats.chi2.sf(chi, 1)
        res.num(b=b, c=k, discordant=b + k, chi2=chi, p=ex, p_chi2=ap)
        res.table("McNemar's test", pd.DataFrame([{"Method": "Exact binomial", "Statistic": None, "df": None, "p": ex},
                                                  {"Method": "Chi-square with continuity correction", "Statistic": chi, "df": 1, "p": ap}]))
        pv = ex
    else:
        f = stats.fisher_exact(m)
        o = stats.contingency.odds_ratio(m, kind="conditional")
        ci = o.confidence_interval(1 - a)
        pv = f.pvalue
        res.num(p=pv, odds_ratio=o.statistic, ci_low=ci.low, ci_high=ci.high)
        res.table("Fisher's exact test", util.one_row(**{"p": pv, "Odds ratio (conditional MLE)": o.statistic, "CI low": ci.low, "CI high": ci.high}))
    res.flag(significant=pv < a, mcnemar=mc)
    fig, ax = theme.new(3.6)
    ax.imshow(m, cmap="Blues", vmin=0)
    for i in range(2):
        for j in range(2):
            ax.text(j, i, str(m[i, j]), ha="center", va="center", color="white" if m[i, j] > 0.6 * m.max() else "black")
    ax.set_xticks([0, 1], t.columns)
    ax.set_yticks([0, 1], t.index)
    ax.set_xlabel(c)
    ax.set_ylabel(r)
    res.figure("table", "2 x 2 table", fig)
    return res
