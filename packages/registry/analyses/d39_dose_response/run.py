import numpy as np
import pandas as pd
from rda import Result, curve, util

SHAPES = {"4pl": "four-parameter", "3pl": "three-parameter (Hill slope fixed at 1 or -1)", "norm": "two-parameter (ends fixed at 0 and 100)"}


def run(df, p):
    dose, resp, shape, a = p["dose"], p["response"], p.get("shape", "4pl"), util.alpha_of(p)
    res = Result(f"Dose-response curve, {SHAPES[shape]} logistic")
    sets = curve.series(df, dose, resp, p.get("group"), res)
    rows, items, detail, outside = [], {}, [], False
    for k, (x, y) in sets.items():
        f, (b, t, e, h) = curve.dose_fit(x, y, shape)
        lo, hi = f.ci("log10 midpoint", a)
        mid = 10 ** e
        out = not x[x > 0].min() <= mid <= x.max()
        outside |= out
        rows.append({"Curve": k, "n": f.n, "Type": "IC50" if h < 0 else "EC50", "Midpoint": mid, "CI low": 10 ** lo, "CI high": 10 ** hi, "Hill slope": h, "Bottom": b, "Top": t, "R squared": f.r2, "Residual SD": f.s, "Inside tested doses": "no" if out else "yes"})
        q = f.table(a)
        q.insert(0, "Curve", k)
        detail.append(q)
        items[k] = (x, y, f)
    t = pd.DataFrame(rows)
    r = t.iloc[int(t["Midpoint"].argmin())]
    res.num(dose=dose, response=resp, shape=SHAPES[shape], k=len(t), kind=r["Type"], lowest=r["Curve"], ec50=r["Midpoint"], ci_low=r["CI low"], ci_high=r["CI high"], conf=100 * (1 - a),
            hill=r["Hill slope"], bottom=r["Bottom"], top=r["Top"], r2=r["R squared"], s=r["Residual SD"], n=int(r["n"]))
    res.flag(one=len(t) == 1, outside=outside)
    curve.caution(res, *(i[2] for i in items.values()))
    res.table("Midpoints", t)
    res.table("Fitted values and standard errors", pd.concat(detail))
    res.note("The midpoint is the dose halfway between the fitted bottom and top of the curve (the relative IC50 or EC50). It is only reliable when the data show both flat ends.")
    res.figure("curve", "Dose-response curve", curve.plot(items, dose, resp, a, log=True))
    return res
