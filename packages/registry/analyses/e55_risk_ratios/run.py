import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, reg, util


def run(df, p):
    ex, oc, a = p["exposure"], p["outcome"], util.alpha_of(p)
    res = Result("Odds ratio, relative risk and risk difference")
    d = data.complete(df, [ex, oc], res)
    if len(d) == 0:
        raise AnalysisError("too_few_rows", "No row has a value in both columns.")
    E, exposed, plain = reg.two_values(d[ex], p.get("exposed"), ex)
    Y, yes, no = reg.two_values(d[oc], p.get("yes"), oc)
    n = np.array([[(E & Y).sum(), (E & ~Y).sum()], [(~E & Y).sum(), (~E & ~Y).sum()]], float)
    chi2, pv, _, want = stats.chi2_contingency(n, correction=False)
    zero = (n == 0).any()
    m = n + 0.5 if zero else n
    if zero:
        res.step("A cell of the table is empty, so 0.5 was added to every cell for the odds ratio and relative risk.")
    (a1, b1), (a0, b0) = m
    z = stats.norm.ppf(1 - a / 2)
    lor, sor = np.log(a1 * b0 / (b1 * a0)), np.sqrt((1 / m).sum())
    lrr, srr = np.log((a1 / (a1 + b1)) / (a0 / (a0 + b0))), np.sqrt(1 / a1 - 1 / (a1 + b1) + 1 / a0 - 1 / (a0 + b0))
    r1, r0 = n[:, 0] / n.sum(1)
    rd, srd = r1 - r0, np.sqrt(r1 * (1 - r1) / n[0].sum() + r0 * (1 - r0) / n[1].sum())
    t = pd.DataFrame([{"Measure": "Odds ratio", "Value": np.exp(lor), "CI low": np.exp(lor - z * sor), "CI high": np.exp(lor + z * sor)},
                      {"Measure": "Relative risk", "Value": np.exp(lrr), "CI low": np.exp(lrr - z * srr), "CI high": np.exp(lrr + z * srr)},
                      {"Measure": "Risk difference, percentage points", "Value": 100 * rd, "CI low": 100 * (rd - z * srd), "CI high": 100 * (rd + z * srd)}])
    v = t[["Value", "CI low", "CI high"]].to_numpy()
    res.num(exposure=ex, exposed=exposed, outcome=oc, yes=yes, n=len(d), risk1=100 * r1, risk0=100 * r0, rd=v[2, 0], rd_low=v[2, 1], rd_high=v[2, 2], rr=v[1, 0], rr_low=v[1, 1], rr_high=v[1, 2],
            chi2=chi2, p=pv, conf=100 * (1 - a), **{"or": v[0, 0], "or_low": v[0, 1], "or_high": v[0, 2]})
    res.flag(significant=pv < a, zero=zero)
    res.table("Counts", pd.DataFrame({ex: [exposed, plain], f"{oc}: {yes}": n[:, 0].astype(int), f"{oc}: {no}": n[:, 1].astype(int), "Risk %": [100 * r1, 100 * r0]}))
    res.table("Measures of association", t)
    res.table("Tests", pd.DataFrame([{"Test": "Pearson chi-square", "Statistic": chi2, "p": pv}, {"Test": "Fisher's exact", "Statistic": None, "p": stats.fisher_exact(n.astype(int)).pvalue}]))
    if rd != 0 and (rd - z * srd) * (rd + z * srd) > 0:
        res.table("Number needed to treat or harm", util.one_row(**{"NNT or NNH": 1 / abs(rd), "CI low": 1 / max(abs(rd - z * srd), abs(rd + z * srd)), "CI high": 1 / min(abs(rd - z * srd), abs(rd + z * srd))}))
    if want.min() < 5:
        res.note("An expected count is below 5. Use the p value of Fisher's exact test.")
    k = t.iloc[:2]
    res.figure("ratios", "Ratios with confidence intervals", reg.forest(list(k["Measure"]), k["Value"], k["CI low"], k["CI high"], f"Ratio ({100 * (1 - a):g}% CI, log scale)", 1.0, True))
    return res
