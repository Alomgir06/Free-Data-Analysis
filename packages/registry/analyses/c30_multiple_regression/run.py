import numpy as np
import statsmodels.api as sm
from scipy import stats
from rda import Result, AnalysisError, data, reg, util


def run(df, p):
    res = Result("Multiple linear regression (ordinary least squares)")
    y, xs, a = p["y"], reg.names(p, "predictors"), util.alpha_of(p)
    d = data.complete(df, [y, *xs], res, [y])
    Y = d[y].astype(float)
    if Y.nunique() < 2:
        raise AnalysisError("constant", f"'{y}' has the same value in every row.")
    X, numeric = reg.design(d, xs, res)
    f = sm.OLS(Y, X).fit()
    t, v = reg.coefficients(f, X, a), reg.vif(X, numeric) if X.shape[1] > 2 else {}
    scale = X.std(ddof=1) / Y.std(ddof=1)
    t["Standardised"] = [None if c == "Intercept" else b * scale[c] for c, b in zip(t["Term"], t["Coefficient"])]
    if v:
        t["VIF"] = [v.get(c) for c in t["Term"]]
    worst = max(v.values(), default=1.0)
    res.num(y=y, predictors=", ".join(xs), n=len(d), F=f.fvalue, df1=f.df_model, df2=f.df_resid, p=f.f_pvalue, r2=f.rsquared, r2_pct=100 * f.rsquared, r2_adj=f.rsquared_adj, vif_max=worst, aic=f.aic)
    res.flag(significant=f.f_pvalue < a, collinear=worst > 5)
    res.table("Coefficients", t)
    res.table("Model fit", util.one_row(**{"n": len(d), "R squared": f.rsquared, "Adjusted R squared": f.rsquared_adj, "Residual SD": np.sqrt(f.mse_resid), "F": f.fvalue, "df1": f.df_model, "df2": f.df_resid, "p": f.f_pvalue}))
    if len(d) <= 5000:
        w = stats.shapiro(f.resid)
        res.table("Check: are the residuals normal?", util.one_row(W=w.statistic, p=w.pvalue))
    if len(d) < 10 * f.df_model:
        res.note("There are fewer than ten rows per coefficient, so the estimates may not hold up in new data.")
    b = t.iloc[1:]
    k = scale[b["Term"]].to_numpy()
    res.figure("coefficients", "Standardised coefficients", reg.forest(list(b["Term"]), b["Coefficient"] * k, b["CI low"] * k, b["CI high"] * k, f"Standardised coefficient ({100 * (1 - a):g}% CI)"))
    res.figure("residuals", "Residuals", reg.residual_plot(f.fittedvalues, f.resid))
    return res
