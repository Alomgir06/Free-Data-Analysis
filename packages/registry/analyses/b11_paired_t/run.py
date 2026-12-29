import numpy as np
from scipy import stats
from rda import Result, AnalysisError, data, theme, util


def run(df, p):
    res = Result("Paired t-test (two-sided)")
    c1, c2, a = p["first"], p["second"], util.alpha_of(p)
    d_ = data.complete(df, [c1, c2], res, [c1, c2]).astype(float)
    x, y = d_[c1].to_numpy(), d_[c2].to_numpy()
    d = x - y
    if len(d) < 2 or np.std(d) == 0:
        raise AnalysisError("no_variation", "The paired differences do not vary, so a t-test cannot be calculated.")
    t = stats.ttest_rel(x, y)
    ci = t.confidence_interval(1 - a)
    sw = stats.shapiro(d) if len(d) >= 3 else None
    res.num(name1=c1, name2=c2, n=len(d), mean1=x.mean(), mean2=y.mean(), sd1=x.std(ddof=1), sd2=y.std(ddof=1),
            t=t.statistic, df=t.df, p=t.pvalue, diff=d.mean(), sd_diff=d.std(ddof=1), ci_low=ci.low, ci_high=ci.high,
            dz=d.mean() / d.std(ddof=1), shapiro_p=sw.pvalue if sw else None, conf=100 * (1 - a))
    res.flag(significant=t.pvalue < a)
    res.table("Descriptive statistics", util.summary({c1: x, c2: y, "Difference": d}, "Variable"))
    res.table("Paired t-test", util.one_row(**{"t": t.statistic, "df": t.df, "p": t.pvalue, "Mean difference": d.mean(),
              "CI low": ci.low, "CI high": ci.high, "Cohen's dz": d.mean() / d.std(ddof=1)}))
    res.figure("pairs", "Paired values", paired(c1, c2, x, y))
    return res


def paired(c1, c2, x, y):
    fig, ax = theme.new(3.2)
    ax.plot([0, 1], np.vstack([x, y]), color="#999999", lw=0.8)
    ax.scatter(np.zeros(len(x)), x, color=theme.COLORS[0], s=18, zorder=3)
    ax.scatter(np.ones(len(y)), y, color=theme.COLORS[1], s=18, zorder=3)
    ax.set_xticks([0, 1], [c1, c2])
    ax.set_xlim(-0.4, 1.4)
    ax.set_ylabel("Value")
    return fig
