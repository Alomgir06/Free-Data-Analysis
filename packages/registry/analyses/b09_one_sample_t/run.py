import numpy as np
from scipy import stats
from rda import Result, AnalysisError, data, theme, util


def run(df, p):
    res = Result("One-sample t-test (two-sided)")
    x = data.complete(df, [p["value"]], res, [p["value"]])[p["value"]].astype(float).to_numpy()
    if len(x) < 2 or np.std(x) == 0:
        raise AnalysisError("no_variation", "The column needs at least two different values.")
    mu, a = float(p["mu"]), util.alpha_of(p)
    t = stats.ttest_1samp(x, mu)
    ci = t.confidence_interval(1 - a)
    d = (x.mean() - mu) / x.std(ddof=1)
    res.num(n=len(x), mean=x.mean(), sd=x.std(ddof=1), mu=mu, t=t.statistic, df=t.df, p=t.pvalue,
            diff=x.mean() - mu, ci_low=ci.low, ci_high=ci.high, d=d, conf=100 * (1 - a))
    res.flag(significant=t.pvalue < a)
    res.table("Descriptive statistics", util.summary({p["value"]: x}, "Variable"))
    res.table("One-sample t-test", util.one_row(**{"t": t.statistic, "df": t.df, "p": t.pvalue,
              "Mean difference": x.mean() - mu, "CI of mean, low": ci.low, "CI of mean, high": ci.high, "Cohen's d": d}))
    fig = theme.group_plot({p["value"]: x}, p["value"])
    fig.axes[0].axhline(mu, color="black", ls="--", lw=1)
    res.figure("mean", "Observed values against the reference value", fig)
    return res
