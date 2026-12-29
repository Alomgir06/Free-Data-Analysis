import numpy as np
from scipy import stats
from rda import Result, data, theme, util


def run(df, p):
    res = Result("Mann-Whitney U test (Wilcoxon rank-sum, two-sided)")
    g = data.groups(df, p["value"], p["group"], res, exactly=2, min_n=1)
    (k1, x), (k2, y) = g.items()
    a = util.alpha_of(p)
    both = np.concatenate([x, y])
    exact = len(x) < 50 and len(y) < 50
    u = stats.mannwhitneyu(x, y, alternative="two-sided", method="asymptotic")
    pv = util.exact_rank_sum_p(stats.rankdata(both), len(x)) if exact else u.pvalue
    n1, n2 = len(x), len(y)
    rbc = 2 * u.statistic / (n1 * n2) - 1
    res.step("Used the exact distribution of the rank sum, allowing for ties (both groups under 50)." if exact
             else "Used the normal approximation with tie and continuity corrections.")
    res.num(group1=k1, group2=k2, n1=n1, n2=n2, median1=np.median(x), median2=np.median(y), U=u.statistic,
            p=pv, hl=np.median(np.subtract.outer(x, y)), rank_biserial=rbc)
    res.flag(significant=pv < a, exact=exact)
    res.table("Descriptive statistics", util.summary(g))
    res.table("Mann-Whitney U test", util.one_row(**{"Comparison": f"{k1} - {k2}", "U": u.statistic, "p": pv,
              "Method": "exact" if exact else "normal approximation",
              "Hodges-Lehmann shift": res.numbers["hl"], "Rank-biserial r": rbc}))
    res.note("This test compares whole distributions. It is a test of medians only if both groups have the same shape.")
    res.figure("groups", "Distribution by group", theme.group_plot(g, p["value"], p["group"], "box"))
    return res
