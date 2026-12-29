import numpy as np
import pandas as pd
from rda import Result, AnalysisError, curve, reg, util

EQUATION = {"Exponential decay": "y = Plateau + Span × exp(-k x)", "Exponential growth": "y = Start × exp(k x)", "One-phase rise": "y = Plateau × (1 - exp(-k x))",
            "Logistic": "y = Plateau / (1 + exp(-k (x - Midpoint)))", "Gompertz": "y = Plateau × exp(-exp(-k (x - Midpoint)))", "Power": "y = Factor × x^Exponent"}


def run(df, p):
    want, a = p.get("model", "One-phase rise"), util.alpha_of(p)
    x, y = p["x"], p["y"]
    res = Result("Nonlinear least-squares curve fit")
    d = curve.data.complete(df, [x, y], res, [x, y]).astype(float)
    X, Y = d[x].to_numpy(), d[y].to_numpy()
    if len(np.unique(X)) < 3 or np.ptp(Y) == 0:
        raise AnalysisError("no_variation", f"At least three different values of '{x}' and some variation in '{y}' are needed.")
    models = curve.models(X, Y)
    if want == "Power" and "Power" not in models:
        raise AnalysisError("power", f"A power curve needs every value of '{x}' to be above zero.")
    name, f, compared = curve.best_of(models, X, Y, None if want == "best" else want)
    res.num(x=x, y=y, model=name.lower(), equation=EQUATION[name], n=f.n, r2=f.r2, r2_pct=100 * f.r2, s=f.s, df=f.df, ssr=f.ssr, aicc=f.aicc,
            values=", ".join(f"{n} = {v:.4g}" for n, v in zip(f.names, f.est)))
    res.flag(compared=want == "best")
    curve.caution(res, f)
    res.table("Fitted values", f.table(a))
    extra = []
    if "Rate k" in f.names and name in ("Exponential decay", "Exponential growth", "One-phase rise") and f["Rate k"] > 0:
        lo, hi = f.ci("Rate k", a)
        extra.append({"Quantity": "Doubling time" if name == "Exponential growth" else "Half-time", "Estimate": np.log(2) / f["Rate k"], "CI low": np.log(2) / hi, "CI high": np.log(2) / lo if lo > 0 else None})
        res.table("Calculated from the fit", pd.DataFrame(extra))
    res.table("Goodness of fit", util.one_row(**{"n": f.n, "Residual SD": f.s, "df": f.df, "Residual SS": f.ssr, "R squared": f.r2, "AICc": f.aicc}))
    if want == "best":
        res.table("Curves compared", compared)
    res.note("Look at the residual plot: a pattern means that the curve misses part of the shape. Do not use the curve outside the range of the data.")
    res.figure("curve", "Fitted curve", curve.plot({y: (X, Y, f)}, x, y, a))
    res.figure("residuals", "Residuals", reg.residual_plot(f.fitted, f.residuals))
    return res
