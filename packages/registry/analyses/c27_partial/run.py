import numpy as np
from scipy import stats
from rda import Result, AnalysisError, data, reg, util


def run(df, p):
    res = Result("Partial correlation (Pearson), two-sided")
    x, y, a, z = p["x"], p["y"], util.alpha_of(p), reg.names(p, "controls", "control")
    d = data.complete(df, [x, y, *z], res, [x, y, *z]).astype(float)
    n, df_ = len(d), len(d) - 2 - len(z)
    if df_ < 2:
        raise AnalysisError("too_few_rows", "There are too few complete rows for this many control variables.")
    Z, _ = reg.design(d, z)
    rest = lambda c: d[c].to_numpy() - Z.to_numpy() @ np.linalg.lstsq(Z.to_numpy(), d[c].to_numpy(), rcond=None)[0]
    ex, ey = rest(x), rest(y)
    for c, e in ((x, ex), (y, ey)):
        if e.std() <= 1e-10 * max(d[c].std(), 1e-300):
            raise AnalysisError("collinear", f"The control variables explain '{c}' completely, so nothing is left to correlate.")
    r = np.corrcoef(ex, ey)[0, 1]
    t = r * np.sqrt(df_ / max(1 - r * r, 1e-300))
    pv = 2 * stats.t.sf(abs(t), df_)
    q, h = np.arctanh(np.clip(r, -1 + 1e-15, 1 - 1e-15)), stats.norm.ppf(1 - a / 2) / np.sqrt(df_ - 1)
    lo, hi, r0 = np.tanh(q - h), np.tanh(q + h), np.corrcoef(d[x], d[y])[0, 1]
    res.num(x=x, y=y, controls=", ".join(z), r=r, r0=r0, t=t, df=df_, p=pv, n=n, ci_low=lo, ci_high=hi, conf=100 * (1 - a), direction="positive" if r > 0 else "negative")
    res.flag(significant=pv < a)
    res.table("Partial correlation", util.one_row(**{"n": n, "Partial r": r, "CI low": lo, "CI high": hi, "t": t, "df": df_, "p": pv, "r without controls": r0}))
    res.figure("rest", "What remains after removing the controls", reg.scatter(ex, ey, f"{x} (residual)", f"{y} (residual)"))
    return res
