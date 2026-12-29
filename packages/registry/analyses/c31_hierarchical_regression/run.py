import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from rda import Result, AnalysisError, data, reg, theme, util


def run(df, p):
    res = Result("Hierarchical linear regression, F test of the change in R squared")
    y, b1, b2, a = p["y"], reg.names(p, "block1", "step 1"), reg.names(p, "block2", "step 2"), util.alpha_of(p)
    d = data.complete(df, [y, *b1, *b2], res, [y])
    Y = d[y].astype(float)
    if Y.nunique() < 2:
        raise AnalysisError("constant", f"'{y}' has the same value in every row.")
    X2, _ = reg.design(d, b1 + b2, res)
    X1, _ = reg.design(d, b1)
    f1, f2 = sm.OLS(Y, X1).fit(), sm.OLS(Y, X2).fit()
    q = f2.df_model - f1.df_model
    F = ((f1.ssr - f2.ssr) / q) / f2.mse_resid
    pv, dr = stats.f.sf(F, q, f2.df_resid), f2.rsquared - f1.rsquared
    res.num(y=y, block1=", ".join(b1), block2=", ".join(b2), n=len(d), r2_1=f1.rsquared, r2_2=f2.rsquared, dr2=dr, dr2_pct=100 * dr, F=F, df1=q, df2=f2.df_resid, p=pv)
    res.flag(significant=pv < a)
    first = ((f1.fvalue, f1.df_model, f1.df_resid, f1.f_pvalue), (F, q, f2.df_resid, pv))
    res.table("Steps", pd.DataFrame([{"Step": i + 1, "Added": ", ".join(b), "R squared": f.rsquared, "Adjusted R squared": f.rsquared_adj, "Change in R squared": c, "F for change": s[0], "df1": s[1], "df2": s[2], "p": s[3]}
                                     for i, (b, f, c, s) in enumerate(((b1, f1, f1.rsquared, first[0]), (b2, f2, dr, first[1])))]))
    res.table("Coefficients, step 1", reg.coefficients(f1, X1, a))
    res.table("Coefficients, step 2", reg.coefficients(f2, X2, a))
    fig, ax = theme.new(3.6)
    ax.bar([0, 1], [f1.rsquared, f2.rsquared], width=0.55, color=theme.COLORS[:2])
    ax.set_xticks([0, 1], ["Step 1", "Step 2"])
    ax.set_ylim(0, 1)
    ax.set_ylabel("R squared")
    res.figure("steps", "R squared at each step", fig)
    return res
