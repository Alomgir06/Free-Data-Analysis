import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, reg, util


def run(df, p):
    test, truth, a, prev = p["test"], p["truth"], util.alpha_of(p), float(p.get("prevalence", 0) or 0)
    res = Result("Diagnostic accuracy of a yes/no test")
    d = data.complete(df, [test, truth], res)
    if len(d) == 0:
        raise AnalysisError("too_few_rows", "No row has a value in both columns.")
    T, pos, neg = reg.two_values(d[test], p.get("positive"), test)
    D, yes, no = reg.two_values(d[truth], p.get("yes"), truth)
    tp, fp, fn, tn = (int(v.sum()) for v in (T & D, T & ~D, ~T & D, ~T & ~D))

    def share(name, k, n):
        c = stats.binomtest(k, n).proportion_ci(1 - a, method="exact")
        return {"Measure": name, "Count": f"{k} of {n}", "Value %": 100 * k / n, "CI low": 100 * c.low, "CI high": 100 * c.high}
    rows = [share("Sensitivity", tp, tp + fn), share("Specificity", tn, tn + fp), share("Positive predictive value", tp, tp + fp), share("Negative predictive value", tn, tn + fn),
            share("Accuracy", tp + tn, len(d)), share("Prevalence in this sample", tp + fn, len(d))]
    t = pd.DataFrame(rows)
    se, sp = tp / (tp + fn), tn / (tn + fp)
    ppv, npv = t["Value %"][2], t["Value %"][3]
    if prev:
        q = prev / 100
        up, un = se * q + (1 - sp) * (1 - q), sp * (1 - q) + (1 - se) * q
        ppv, npv = 100 * se * q / up if up else None, 100 * sp * (1 - q) / un if un else None
    z = stats.norm.ppf(1 - a / 2)

    def ratio(name, k1, n1, k0, n0):
        if not (k1 and k0):
            return {"Measure": name, "Value": (k1 / n1) / (k0 / n0) if k0 else None, "CI low": None, "CI high": None}
        v, s = (k1 / n1) / (k0 / n0), np.sqrt(1 / k1 - 1 / n1 + 1 / k0 - 1 / n0)
        return {"Measure": name, "Value": v, "CI low": v * np.exp(-z * s), "CI high": v * np.exp(z * s)}
    lr = pd.DataFrame([ratio("Positive likelihood ratio", tp, tp + fn, fp, fp + tn), ratio("Negative likelihood ratio", fn, tp + fn, tn, fp + tn)])
    res.num(test=test, positive=pos, truth=truth, yes=yes, n=len(d), sens=100 * se, sens_low=t["CI low"][0], sens_high=t["CI high"][0], spec=100 * sp, spec_low=t["CI low"][1], spec_high=t["CI high"][1],
            ppv=ppv, npv=npv, accuracy=t["Value %"][4], conf=100 * (1 - a), prevalence=prev)
    res.flag(adjusted=prev > 0)
    res.table("Counts", pd.DataFrame({"": [f"Test: {pos}", f"Test: {neg}"], f"{truth}: {yes}": [tp, fn], f"{truth}: {no}": [fp, tn]}))
    res.table("Accuracy", t)
    res.table("Likelihood ratios", lr)
    if prev:
        res.table(f"Predictive values at a prevalence of {prev:g}%", util.one_row(**{"PPV %": ppv, "NPV %": npv}))
    else:
        res.note("The predictive values hold only where the condition is as common as in this sample. If you chose how many people with the condition to include, enter the real prevalence.")
    res.note("These figures describe a test in research data. They are not advice about any one patient.")
    s = t.iloc[:5]
    fig = reg.forest(list(s["Measure"]), s["Value %"], s["CI low"], s["CI high"], f"% ({100 * (1 - a):g}% CI)", None)
    fig.axes[0].set_xlim(0, 102)
    res.figure("accuracy", "Accuracy with confidence intervals", fig)
    return res
