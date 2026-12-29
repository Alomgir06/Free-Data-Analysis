import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, theme, util


def run(df, p):
    r, c = p["row"], p["column"]
    yates = bool(p.get("yates", False))
    res = Result("Pearson's chi-square test of independence")
    d = data.complete(df, [r, c], res)
    t = pd.crosstab(d[r].astype(str), d[c].astype(str))
    if min(t.shape) < 2:
        raise AnalysisError("group_count", "Both columns need at least two categories.")
    x = stats.chi2_contingency(t, correction=yates)
    two = t.shape == (2, 2)
    if yates and two:
        res.step("Applied Yates' continuity correction.")
    n, e = t.to_numpy().sum(), x.expected_freq
    raw = stats.chi2_contingency(t, correction=False).statistic
    low = 100 * (e < 5).mean()
    adj = (t - e) / np.sqrt(e * (1 - t.sum(1).to_numpy()[:, None] / n) * (1 - t.sum(0).to_numpy()[None] / n))
    res.num(row=r, column=c, n=int(n), chi2=x.statistic, df=x.dof, p=x.pvalue, cramers_v=np.sqrt(raw / (n * (min(t.shape) - 1))), min_expected=e.min(), low_pct=low)
    res.flag(significant=x.pvalue < util.alpha_of(p), sparse=low > 20 or e.min() < 1)
    res.table("Observed counts", t.reset_index(names=r))
    res.table("Expected counts", pd.DataFrame(e, t.index, t.columns).reset_index(names=r))
    res.table("Chi-square test", util.one_row(**{"Chi-square": x.statistic, "df": x.dof, "p": x.pvalue, "Cramer's V": res.numbers["cramers_v"]}))
    res.table("Adjusted residuals (beyond about 2 in size stand out)", adj.reset_index(names=r))
    if low > 20 or e.min() < 1:
        res.note("Too many expected counts are below 5 for the chi-square approximation. For a 2 x 2 table use Fisher's exact test; otherwise combine sparse categories if that makes sense.")
    fig, ax = theme.new(max(3.8, 0.8 * len(t) + 1.8))
    pc, base = 100 * t.div(t.sum(1), axis=0), np.zeros(len(t))
    for col in t.columns:
        ax.bar(t.index, pc[col], bottom=base, label=col, width=0.65)
        base = base + pc[col].to_numpy()
    ax.set_xlabel(r)
    ax.set_ylabel("Percent")
    ax.legend(title=c, loc="center left", bbox_to_anchor=(1, 0.5))
    res.figure("stacked", "Row percentages", fig)
    return res
