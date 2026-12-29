import numpy as np
import pandas as pd
from rda import Result, AnalysisError, curve, reg, util


def run(df, p):
    tm, sz, want, a = p["time"], p["size"], p.get("model", "best"), util.alpha_of(p)
    res = Result("Growth curve, nonlinear least squares")
    (x, y), = curve.series(df, tm, sz, None, res).values()
    models = {k: v for k, v in curve.models(x, y).items() if k in ("Logistic", "Gompertz")}
    name, f, compared = curve.best_of(models, x, y, None if want == "best" else want)
    A, k, m = f.est
    if A <= 0 or k <= 0:
        raise AnalysisError("no_growth", "These values do not rise to a plateau, so a growth curve does not describe them.")
    log = name == "Logistic"
    lo, hi = f.ci("Plateau", a)
    kl, kh = f.ci("Rate k", a)
    mu, lag = A * k / (4 if log else np.e), m - (2 if log else 1) / k
    res.num(model=name, time=tm, size=sz, max=A, max_low=lo, max_high=hi, k=k, mid=m, mu=mu, lag=lag, double=np.log(2) / k if log else None, conf=100 * (1 - a), r2=f.r2, s=f.s, n=f.n, aicc=f.aicc)
    curve.caution(res, f)
    res.flag(logistic=log, compared=want == "best", close=want == "best" and len(compared) > 1 and compared["Difference in AICc"][1] < 2)
    res.table("Fitted values", f.table(a))
    rows = [{"Quantity": "Fastest growth, size per unit of time", "Value": mu}, {"Quantity": "Lag time", "Value": lag}]
    if log:
        rows += [{"Quantity": "Early doubling time", "Value": np.log(2) / k}]
    res.table("Calculated from the fit", pd.DataFrame(rows))
    if want == "best":
        res.table("Curves compared", compared)
    if y.max() < 0.8 * A:
        res.note("The data stop well before the fitted maximum, so the maximum is an extrapolation.")
    res.note("Repeated readings of one culture are not independent, so the intervals can be too narrow. For a paper, fit each culture and compare the fitted rates.")
    res.figure("curve", "Growth curve", curve.plot({sz: (x, y, f)}, tm, sz, a))
    res.figure("residuals", "Residuals", reg.residual_plot(f.fitted, f.residuals))
    return res
