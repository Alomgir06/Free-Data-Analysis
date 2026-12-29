import numpy as np
from scipy import stats
from rda import Result, AnalysisError, data, reg, util


def run(df, p):
    res = Result("Pearson product-moment correlation, two-sided")
    x, y, a = p["x"], p["y"], util.alpha_of(p)
    d = data.complete(df, [x, y], res, [x, y]).astype(float)
    n = len(d)
    if n < 4:
        raise AnalysisError("too_few_rows", "At least four complete rows are needed.")
    if d[x].nunique() < 2 or d[y].nunique() < 2:
        raise AnalysisError("constant", "One of the columns has the same value in every row.")
    r, pv = stats.pearsonr(d[x], d[y])
    z, h = np.arctanh(np.clip(r, -1 + 1e-15, 1 - 1e-15)), stats.norm.ppf(1 - a / 2) / np.sqrt(n - 3)
    lo, hi = np.tanh(z - h), np.tanh(z + h)
    t = r * np.sqrt((n - 2) / max(1 - r * r, 1e-300))
    res.num(x=x, y=y, r=r, r2=r * r, p=pv, t=t, df=n - 2, n=n, ci_low=lo, ci_high=hi, conf=100 * (1 - a), direction="positive" if r > 0 else "negative")
    res.flag(significant=pv < a)
    res.table("Pearson correlation", util.one_row(**{"n": n, "r": r, "CI low": lo, "CI high": hi, "r squared": r * r, "t": t, "df": n - 2, "p": pv}))
    res.note("Pearson's r describes straight-line association only. Look at the scatter plot for curves and for single points that drive the result.")
    res.figure("scatter", "Scatter plot", reg.scatter(d[x], d[y], x, y))
    return res
