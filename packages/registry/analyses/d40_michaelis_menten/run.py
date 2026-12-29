import numpy as np
import pandas as pd
from rda import Result, AnalysisError, curve, theme, util


def mm(s, vmax, km):
    return vmax * s / (km + s)


def run(df, p):
    sub, rate, a = p["substrate"], p["rate"], util.alpha_of(p)
    res = Result("Michaelis-Menten equation, nonlinear least squares")
    rows, items, outside = [], {}, False
    for k, (x, y) in curve.series(df, sub, rate, p.get("group"), res).items():
        f = curve.fit(mm, ["Vmax", "Km"], [(1.2 * y.max(), v) for v in np.quantile(x[x > 0], [0.1, 0.5, 0.9])], x, y)
        if f["Km"] <= 0 or f["Vmax"] <= 0:
            raise AnalysisError("no_fit", curve.NO_FIT)
        (vl, vh), (kl, kh) = f.ci("Vmax", a), f.ci("Km", a)
        outside |= f["Km"] > x.max()
        rows.append({"Curve": k, "n": f.n, "Km": f["Km"], "Km SE": f.se[1], "Km CI low": kl, "Km CI high": kh, "Vmax": f["Vmax"], "Vmax SE": f.se[0], "Vmax CI low": vl, "Vmax CI high": vh,
                     "Vmax / Km": f["Vmax"] / f["Km"], "R squared": f.r2, "Residual SD": f.s})
        items[k] = (x, y, f)
    t = pd.DataFrame(rows)
    r = t.iloc[int(t["Km"].argmin())]
    res.num(substrate=sub, rate=rate, k=len(t), lowest=r["Curve"], km=r["Km"], km_se=r["Km SE"], km_low=r["Km CI low"], km_high=r["Km CI high"], vmax=r["Vmax"], vmax_se=r["Vmax SE"],
            vmax_low=r["Vmax CI low"], vmax_high=r["Vmax CI high"], conf=100 * (1 - a), r2=r["R squared"], s=r["Residual SD"], n=int(r["n"]))
    res.flag(one=len(t) == 1, outside=outside)
    curve.caution(res, *(i[2] for i in items.values()))
    res.table("Kinetic constants", t)
    res.note("The Lineweaver-Burk plot is only for display; its lines come from the curve fit. Fitting that plot directly would give the smallest concentrations too much weight.")
    res.figure("curve", "Michaelis-Menten curve", curve.plot(items, sub, rate, a))
    fig, ax = theme.new(4.6 if len(items) > 1 else 4.2)
    for i, (k, (x, y, f)) in enumerate(items.items()):
        ok = (x > 0) & (y > 0)
        c = theme.COLORS[i]
        ax.scatter(1 / x[ok], 1 / y[ok], s=18, color=c, linewidths=0, alpha=0.8, label=k if len(items) > 1 else None)
        xs = np.array([-1 / f["Km"], 1 / x[ok].min()])
        ax.plot(xs, (1 + f["Km"] * xs) / f["Vmax"], color=c)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_xlabel(f"1 / {sub}")
    ax.set_ylabel(f"1 / {rate}")
    if len(items) > 1:
        ax.legend()
    res.figure("double", "Lineweaver-Burk plot", fig)
    return res
