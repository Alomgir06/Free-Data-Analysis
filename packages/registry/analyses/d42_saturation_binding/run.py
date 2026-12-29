import numpy as np
import pandas as pd
from rda import Result, AnalysisError, curve, util


def specific(x, bmax, kd):
    return bmax * x / (kd + x)


def total(x, bmax, kd, ns):
    return bmax * x / (kd + x) + ns * x


def run(df, p):
    lig, bound, a, tot = p["ligand"], p["bound"], util.alpha_of(p), p.get("model") == "total"
    res = Result("One-site saturation binding" + (" with linear nonspecific binding" if tot else ""))
    rows, items, outside = [], {}, False
    for k, (x, y) in curve.series(df, lig, bound, p.get("group"), res).items():
        mids = np.quantile(x[x > 0], [0.1, 0.3, 0.6])
        if tot:
            f = curve.fit(total, ["Bmax", "Kd", "Nonspecific slope"], [(y.max() * m, v, 0.3 * y.max() / x.max()) for v in mids for m in (0.5, 1)], x, y)
        else:
            f = curve.fit(specific, ["Bmax", "Kd"], [(1.2 * y.max(), v) for v in mids], x, y)
        if f["Kd"] <= 0 or f["Bmax"] <= 0:
            raise AnalysisError("no_fit", curve.NO_FIT)
        (bl, bh), (kl, kh) = f.ci("Bmax", a), f.ci("Kd", a)
        outside |= f["Kd"] > x.max()
        rows.append({"Curve": k, "n": f.n, "Kd": f["Kd"], "Kd SE": f.se[1], "Kd CI low": kl, "Kd CI high": kh, "Bmax": f["Bmax"], "Bmax SE": f.se[0], "Bmax CI low": bl, "Bmax CI high": bh,
                     **({"Nonspecific slope": f["Nonspecific slope"]} if tot else {}), "R squared": f.r2, "Residual SD": f.s})
        items[k] = (x, y, f)
    t = pd.DataFrame(rows)
    r = t.iloc[int(t["Kd"].argmin())]
    res.num(ligand=lig, bound=bound, k=len(t), lowest=r["Curve"], kd=r["Kd"], kd_se=r["Kd SE"], kd_low=r["Kd CI low"], kd_high=r["Kd CI high"], bmax=r["Bmax"], bmax_se=r["Bmax SE"],
            bmax_low=r["Bmax CI low"], bmax_high=r["Bmax CI high"], conf=100 * (1 - a), r2=r["R squared"], s=r["Residual SD"], n=int(r["n"]))
    res.flag(one=len(t) == 1, outside=outside, total=tot)
    curve.caution(res, *(i[2] for i in items.values()))
    res.table("Binding constants", t)
    res.note("The model assumes one kind of binding site, equilibrium, and that the free ligand is close to the amount added.")
    res.figure("curve", "Binding curve", curve.plot(items, lig, bound, a))
    return res
