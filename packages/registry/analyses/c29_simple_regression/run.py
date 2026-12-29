import numpy as np
import statsmodels.api as sm
from scipy import stats
from rda import Result, AnalysisError, data, reg, util


def run(df, p):
    res = Result("Simple linear regression (ordinary least squares)")
    y, x, a = p["y"], p["x"], util.alpha_of(p)
    d = data.complete(df, [y, x], res, [y, x]).astype(float)
    X, _ = reg.design(d, [x])
    if d[y].nunique() < 2:
        raise AnalysisError("constant", f"'{y}' has the same value in every row.")
    f = sm.OLS(d[y], X).fit()
    t = reg.coefficients(f, X, a)
    s = t.iloc[1]
    res.num(x=x, y=y, n=len(d), intercept=t["Coefficient"][0], slope=s["Coefficient"], se=s["SE"], t=s["t"], p=s["p"], ci_low=s["CI low"], ci_high=s["CI high"],
            conf=100 * (1 - a), df=f.df_resid, r2=f.rsquared, r2_pct=100 * f.rsquared, F=f.fvalue, s=np.sqrt(f.mse_resid))
    res.flag(significant=s["p"] < a)
    res.table("Coefficients", t)
    res.table("Model fit", util.one_row(**{"n": len(d), "R squared": f.rsquared, "Residual SD": np.sqrt(f.mse_resid), "F": f.fvalue, "df1": 1, "df2": f.df_resid, "p": f.f_pvalue}))
    if len(d) <= 5000:
        w = stats.shapiro(f.resid)
        res.table("Check: are the residuals normal?", util.one_row(W=w.statistic, p=w.pvalue))
    res.note("Look at the residual plot: a curve means a straight line does not fit, and a funnel means the spread changes. The line should not be used outside the range of the data.")
    xs = np.linspace(d[x].min(), d[x].max(), 100)
    pr = f.get_prediction(np.column_stack([np.ones(100), xs])).summary_frame(alpha=a)
    res.figure("line", "Fitted line with confidence band", reg.scatter(d[x], d[y], x, y, (xs, pr["mean"], pr["mean_ci_lower"], pr["mean_ci_upper"])))
    res.figure("residuals", "Residuals", reg.residual_plot(f.fittedvalues, f.resid))
    return res
