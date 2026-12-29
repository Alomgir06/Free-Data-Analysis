import numpy as np
from scipy import stats
from rda import Result, AnalysisError, data, theme, util


def run(df, p):
    res = Result("Wilcoxon signed-rank test (two-sided)")
    c1, c2 = p["first"], p["second"]
    d_ = data.complete(df, [c1, c2], res, [c1, c2]).astype(float)
    x, y = d_[c1].to_numpy(), d_[c2].to_numpy()
    d = x - y
    nz = d[d != 0]
    if len(nz) < 1:
        raise AnalysisError("no_variation", "Every pair is identical, so there is nothing to test.")
    zeros, exact = len(d) - len(nz), len(d) < 50
    # Same rules as R 4.6 wilcox.test: Pratt's treatment of zeros in the exact test,
    # zeros dropped before ranking in the normal approximation.
    if exact:
        ranks = stats.rankdata(np.abs(d))[d != 0]
        V = ranks[nz > 0].sum()
        pv = util.exact_signed_rank_p(ranks, V)
        res.step("Used the exact distribution, allowing for ties (under 50 pairs).")
        if zeros:
            res.step(f"{zeros} pairs had no difference; they were counted when ranking but carry no sign (Pratt's method).")
    else:
        ranks = stats.rankdata(np.abs(nz))
        V = ranks[nz > 0].sum()
        pv = stats.wilcoxon(nz, method="asymptotic", correction=True).pvalue
        res.step("Used the normal approximation with tie and continuity corrections.")
        if zeros:
            res.step(f"Left out {zeros} pairs with no difference before ranking.")
    total = ranks.sum()
    res.num(name1=c1, name2=c2, n=len(d), n_used=len(nz), median1=np.median(x), median2=np.median(y), V=V,
            p=pv, median_diff=np.median(d), rank_biserial=(2 * V - total) / total)
    res.flag(significant=pv < util.alpha_of(p), exact=exact)
    res.table("Descriptive statistics", util.summary({c1: x, c2: y, "Difference": d}, "Variable"))
    res.table("Wilcoxon signed-rank test", util.one_row(**{"V": V, "p": pv, "Pairs used": len(nz),
              "Method": "exact" if exact else "normal approximation", "Median difference": np.median(d),
              "Matched-pairs rank-biserial r": (2 * V - total) / total}))
    fig, ax = theme.new(3.2)
    ax.plot([0, 1], np.vstack([x, y]), color="#999999", lw=0.8)
    ax.boxplot([x, y], positions=[0, 1], widths=0.4, showfliers=False, medianprops={"color": "black"})
    ax.set_xticks([0, 1], [c1, c2])
    ax.set_ylabel("Value")
    res.figure("pairs", "Paired values", fig)
    return res
