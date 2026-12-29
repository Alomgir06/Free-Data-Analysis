import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, reg, survey, util


def run(df, p):
    a = util.alpha_of(p)
    res = Result("Internal consistency of a scale")
    d = survey.items(df, p, res)
    n, k = d.shape
    R = survey.correlation(d)
    al = survey.alpha(d)
    lo, hi = 1 - (1 - al) * stats.f.ppf(1 - a / 2, n - 1, (n - 1) * (k - 1)), 1 - (1 - al) * stats.f.ppf(a / 2, n - 1, (n - 1) * (k - 1))
    rbar = R[np.triu_indices(k, 1)].mean()
    L, psi, _ = survey.ml_factors(R, 1)
    sd = d.std().to_numpy()
    common = (L[:, 0] * sd).sum() ** 2
    om = common / (common + (psi * sd ** 2).sum())
    total = d.sum(axis=1)
    rit = np.array([np.corrcoef(d[c], total - d[c])[0, 1] for c in d])
    drop = [survey.alpha(d.drop(columns=c)) for c in d]
    res.num(alpha=al, ci_low=lo, ci_high=hi, std=k * rbar / (1 + (k - 1) * rbar), omega=om, k=k, n=n, rbar=rbar, conf=100 * (1 - a))
    res.flag(negative=(rit < 0).any())
    res.table("Reliability", pd.DataFrame([{"Measure": "Cronbach's alpha", "Value": al, "CI low": lo, "CI high": hi}, {"Measure": "Standardised alpha", "Value": k * rbar / (1 + (k - 1) * rbar), "CI low": None, "CI high": None}, {"Measure": "McDonald's omega (total)", "Value": om, "CI low": None, "CI high": None}]))
    res.table("Items", pd.DataFrame({"Item": list(d), "Mean": d.mean(), "SD": sd, "Correlation with the rest": rit, "Alpha if left out": drop, "Factor loading": L[:, 0]}))
    if (psi < 0.006).any():
        res.note("The one-factor model reached its limit for an item, so omega should not be relied on.")
    res.note("Do not leave out an item only because alpha would rise a little; that fits the scale to this one sample.")
    fig = reg.forest(list(d), drop, drop, drop, f"Alpha if the item is left out (line: all items, {al:.2f})", al)
    res.figure("drop", "Alpha if an item is left out", fig)
    return res
