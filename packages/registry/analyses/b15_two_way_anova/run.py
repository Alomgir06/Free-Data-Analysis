import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.formula.api import ols
from rda import Result, AnalysisError, data, theme, util


def run(df, p):
    typ = int(p.get("ss_type", 3))
    res = Result(f"Two-way ANOVA with interaction (Type {'II' if typ == 2 else 'III'} sums of squares)")
    f1, f2 = p["factor1"], p["factor2"]
    d = data.complete(df, [p["value"], f1, f2], res, [p["value"]])
    d = pd.DataFrame({"y": d[p["value"]].astype(float), "a": d[f1].astype(str), "b": d[f2].astype(str)})
    cells = d.groupby(["a", "b"]).size().unstack(fill_value=0)
    if min(cells.shape) < 2:
        raise AnalysisError("group_count", "Each factor needs at least two levels.")
    if (cells == 0).any().any():
        raise AnalysisError("empty_cell", "Some combinations of the two factors have no data, so the interaction cannot be tested.")
    if len(d) <= cells.size:
        raise AnalysisError("no_replication", "There is only one value per combination. Replicates are needed to test the interaction.")
    fit = ols("y ~ C(a, Sum) * C(b, Sum)", d).fit()
    t = sm.stats.anova_lm(fit, typ=typ)
    sse, dfe = t.loc["Residual", "sum_sq"], t.loc["Residual", "df"]
    rows, a = [], util.alpha_of(p)
    for key, term, name in (("a", "C(a, Sum)", f1), ("b", "C(b, Sum)", f2), ("ab", "C(a, Sum):C(b, Sum)", f"{f1} x {f2}")):
        r = t.loc[term]
        eta = r["sum_sq"] / (r["sum_sq"] + sse)
        res.num(**{f"F_{key}": r["F"], f"df_{key}": r["df"], f"p_{key}": r["PR(>F)"], f"eta_{key}": eta})
        res.flag(**{f"sig_{key}": r["PR(>F)"] < a})
        rows.append({"Source": name, "SS": r["sum_sq"], "df": r["df"], "MS": r["sum_sq"] / r["df"], "F": r["F"],
                     "p": r["PR(>F)"], "Partial eta squared": eta})
    rows.append({"Source": "Residual", "SS": sse, "df": dfe, "MS": sse / dfe, "F": None, "p": None, "Partial eta squared": None})
    res.num(name_a=f1, name_b=f2, df_error=dfe, n=len(d))
    res.flag(balanced=cells.to_numpy().min() == cells.to_numpy().max())
    cs = d.groupby(["a", "b"])["y"].agg(["count", "mean", "std"]).reset_index()
    cs.columns = [f1, f2, "n", "Mean", "SD"]
    res.table("Cell means", cs)
    res.table(res.test, pd.DataFrame(rows))
    fig, ax = theme.new(4.6)
    for lev, s in cs.groupby(f2):
        ax.errorbar(range(len(s)), s["Mean"], yerr=s["SD"], marker="o", capsize=4, label=str(lev))
    ax.set_xticks(range(cells.shape[0]), list(cells.index))
    ax.set_xlabel(f1)
    ax.set_ylabel(p["value"] + " (mean, SD)")
    ax.legend(title=f2)
    res.figure("interaction", "Interaction plot", fig)
    return res
