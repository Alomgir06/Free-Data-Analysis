import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, reg, util


def run(df, p):
    x, y, a = p["first"], p["second"], util.alpha_of(p)
    res = Result("Bland-Altman limits of agreement")
    d = data.complete(df, [x, y], res, [x, y]).astype(float)
    n = len(d)
    if n < 4:
        raise AnalysisError("too_few_rows", "At least four complete rows are needed.")
    diff, mean = (d[x] - d[y]).to_numpy(), d[[x, y]].mean(axis=1).to_numpy()
    b, sd = diff.mean(), diff.std(ddof=1)
    if sd <= 1e-12 * max(abs(mean).max(), 1e-300) or np.ptp(mean) == 0:
        raise AnalysisError("no_variation", "The difference between the methods is the same in every row, so limits of agreement cannot be calculated.")
    q = stats.t.ppf(1 - a / 2, n - 1)
    lo, hi = b - 1.96 * sd, b + 1.96 * sd
    h, hl = q * sd / np.sqrt(n), q * sd * np.sqrt(1 / n + 1.96 ** 2 / (2 * (n - 1)))
    s = stats.linregress(mean, diff)
    tv = b / (sd / np.sqrt(n))
    res.num(first=x, second=y, n=n, bias=b, bias_low=b - h, bias_high=b + h, sd=sd, low=lo, high=hi, slope=s.slope, p_slope=s.pvalue, p=2 * stats.t.sf(abs(tv), n - 1), conf=100 * (1 - a))
    res.flag(trend=s.pvalue < a)
    res.table("Agreement", pd.DataFrame([{"Quantity": "Mean difference (bias)", "Value": b, "CI low": b - h, "CI high": b + h}, {"Quantity": "Lower limit of agreement", "Value": lo, "CI low": lo - hl, "CI high": lo + hl}, {"Quantity": "Upper limit of agreement", "Value": hi, "CI low": hi - hl, "CI high": hi + hl}]))
    res.table("Check: does the difference depend on size?", util.one_row(**{"Slope": s.slope, "SE": s.stderr, "p": s.pvalue}))
    w = stats.shapiro(diff) if n <= 5000 else None
    if w:
        res.table("Check: are the differences normal?", util.one_row(W=w.statistic, p=w.pvalue))
    out = int(((diff < lo) | (diff > hi)).sum())
    res.note(f"{out} of {n} differences lie outside the limits. A correlation coefficient does not show agreement: two methods can correlate perfectly and still disagree.")
    fig = reg.scatter(mean, diff, f"Mean of {x} and {y}", f"{x} - {y}")
    ax = fig.axes[0]
    for v, st in ((b, "-"), (lo, "--"), (hi, "--")):
        ax.axhline(v, color=reg.theme.COLORS[1], linestyle=st, linewidth=1)
    res.figure("plot", "Bland-Altman plot", fig)
    return res
