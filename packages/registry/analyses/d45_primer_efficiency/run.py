import numpy as np
import pandas as pd
from rda import Result, AnalysisError, curve, util


def line(x, intercept, slope):
    return intercept + slope * np.log10(x)


def run(df, p):
    amt, ct, a = p["amount"], p["ct"], util.alpha_of(p)
    res = Result("Primer efficiency from a dilution series, linear regression on log10 amount")
    rows, items = [], {}
    for k, (x, y) in curve.series(df, amt, ct, p.get("group"), res).items():
        if (x <= 0).any():
            raise AnalysisError("not_positive", "The template amount must be above zero in every row. Leave out no-template controls.")
        q = np.polyfit(np.log10(x), y, 1)
        f = curve.Fit(line, ["Intercept", "Slope"], q[::-1], x, y)
        if f["Slope"] >= 0:
            raise AnalysisError("slope", f"In '{k}', Ct does not fall as the amount rises. Check that larger numbers mean more template.")
        lo, hi = f.ci("Slope", a)
        E = lambda b: 100 * (10 ** (-1 / b) - 1)
        rows.append({"Primer": k, "n": f.n, "Slope": f["Slope"], "Slope SE": f.se[1], "Intercept": f["Intercept"], "R squared": f.r2, "Efficiency %": E(f["Slope"]), "CI low": E(lo), "CI high": E(hi) if hi < 0 else None, "Amplification factor": 1 + E(f["Slope"]) / 100})
        items[k] = (x, y, f)
    t = pd.DataFrame(rows)
    ok = t["Efficiency %"].between(90, 110)
    r = t.iloc[0]
    res.num(k=len(t), ok=int(ok.sum()), slope=r["Slope"], eff=r["Efficiency %"], ci_low=r["CI low"], ci_high=r["CI high"] if pd.notna(r["CI high"]) else np.inf, conf=100 * (1 - a), r2=r["R squared"], n=int(r["n"]),
            list="; ".join(f"{n} {e:.1f}%" for n, e in zip(t["Primer"], t["Efficiency %"])))
    res.flag(one=len(t) == 1, good=ok.all())
    res.table("Primer efficiency", t)
    if (t["R squared"] < 0.98).any():
        res.note("At least one R squared is below 0.98. Look for a dilution that leaves the line.")
    res.figure("line", "Dilution series", curve.plot(items, amt, ct, a, log=True))
    return res
