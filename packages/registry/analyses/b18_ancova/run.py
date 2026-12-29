import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.formula.api import ols
from rda import Result, AnalysisError, data, theme, util


def run(df, p):
    res = Result("ANCOVA (Type III sums of squares, one covariate)")
    v, g, c, a = p["value"], p["group"], p["covariate"], util.alpha_of(p)
    d = data.complete(df, [v, g, c], res, [v, c])
    d = pd.DataFrame({"y": d[v].astype(float), "g": d[g].astype(str), "x": d[c].astype(float)})
    k = d["g"].nunique()
    if k < 2 or d.groupby("g").size().min() < 2 or len(d) <= 2 * k:
        raise AnalysisError("group_size", "At least two groups are needed, with more than two values per group on average.")
    fit = ols("y ~ C(g, Sum) + x", d).fit()
    t = sm.stats.anova_lm(fit, typ=3)
    slopes = sm.stats.anova_lm(fit, ols("y ~ C(g, Sum) * x", d).fit()).iloc[1]
    sse, dfe, rows = t.loc["Residual", "sum_sq"], t.loc["Residual", "df"], []
    for key, term, name in (("group", "C(g, Sum)", g), ("cov", "x", c)):
        r = t.loc[term]
        eta = r["sum_sq"] / (r["sum_sq"] + sse)
        res.num(**{f"F_{key}": r["F"], f"df_{key}": r["df"], f"p_{key}": r["PR(>F)"], f"eta_{key}": eta})
        rows.append({"Source": name, "SS": r["sum_sq"], "df": r["df"], "F": r["F"], "p": r["PR(>F)"], "Partial eta squared": eta})
    rows.append({"Source": "Residual", "SS": sse, "df": dfe, "F": None, "p": None, "Partial eta squared": None})
    levels = sorted(d["g"].unique())
    pr = fit.get_prediction(pd.DataFrame({"g": levels, "x": d["x"].mean()})).summary_frame(alpha=a)
    adj = pd.DataFrame({g: levels, "n": d.groupby("g").size().reindex(levels).to_numpy(), "Unadjusted mean": d.groupby("g")["y"].mean().reindex(levels).to_numpy(),
                        "Adjusted mean": pr["mean"].to_numpy(), "SE": pr["mean_se"].to_numpy(), "CI low": pr["mean_ci_lower"].to_numpy(), "CI high": pr["mean_ci_upper"].to_numpy()})
    res.num(value=v, group=g, covariate=c, n=len(d), df_error=dfe, slopes_F=slopes["F"], slopes_p=slopes["Pr(>F)"], x_mean=d["x"].mean())
    res.flag(significant=t.loc["C(g, Sum)", "PR(>F)"] < a, slopes_differ=slopes["Pr(>F)"] < a)
    res.table("ANCOVA", pd.DataFrame(rows))
    res.table("Adjusted means at the average covariate value", adj)
    res.table("Check: are the slopes equal?", util.one_row(F=slopes["F"], df1=slopes["df_diff"], df2=slopes["df_resid"], p=slopes["Pr(>F)"]))
    if slopes["Pr(>F)"] < a:
        res.note("The slopes differ between groups, so ANCOVA's main assumption is not met and the adjusted means should not be interpreted.")
    fig, ax = theme.new(4.8)
    for i, l in enumerate(levels):
        s = d[d["g"] == l]
        xs = np.array([s["x"].min(), s["x"].max()])
        ax.scatter(s["x"], s["y"], s=16, color=theme.COLORS[i % 8], label=l)
        ax.plot(xs, fit.predict(pd.DataFrame({"g": [l, l], "x": xs})), color=theme.COLORS[i % 8])
    ax.set_xlabel(c)
    ax.set_ylabel(v)
    ax.legend(title=g)
    res.figure("lines", "Fitted parallel lines", fig)
    return res
