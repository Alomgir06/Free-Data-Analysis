import numpy as np
from scipy import stats
from rda import Result, AnalysisError, data, theme, util


def run(df, p):
    welch = p.get("variant", "welch") == "welch"
    res = Result(("Welch's" if welch else "Student's") + " unpaired t-test (two-sided)")
    g = data.groups(df, p["value"], p["group"], res, exactly=2)
    (k1, x), (k2, y) = g.items()
    if np.std(x) == 0 and np.std(y) == 0:
        raise AnalysisError("no_variation", "Neither group has any variation, so a t-test cannot be calculated.")
    a = util.alpha_of(p)
    t = stats.ttest_ind(x, y, equal_var=not welch)
    ci = t.confidence_interval(1 - a)
    n1, n2 = len(x), len(y)
    sp = np.sqrt(((n1 - 1) * x.var(ddof=1) + (n2 - 1) * y.var(ddof=1)) / (n1 + n2 - 2))
    d = (x.mean() - y.mean()) / sp
    res.num(group1=k1, group2=k2, n1=n1, n2=n2, mean1=x.mean(), mean2=y.mean(), sd1=x.std(ddof=1), sd2=y.std(ddof=1),
            t=t.statistic, df=t.df, p=t.pvalue, diff=x.mean() - y.mean(), ci_low=ci.low, ci_high=ci.high,
            d=d, hedges_g=d * (1 - 3 / (4 * (n1 + n2) - 9)), conf=100 * (1 - a))
    res.flag(significant=t.pvalue < a, welch=welch)
    res.table("Descriptive statistics", util.summary(g))
    res.table(res.test, util.one_row(**{"Comparison": f"{k1} - {k2}", "t": t.statistic, "df": t.df, "p": t.pvalue,
              "Mean difference": x.mean() - y.mean(), "CI low": ci.low, "CI high": ci.high, "Cohen's d": d}))
    res.figure("groups", "Group means with individual values", theme.group_plot(g, p["value"], p["group"]))
    return res
