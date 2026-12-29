import numpy as np
import pandas as pd
from rda import Result, AnalysisError, data, theme, util, rm


def run(df, p):
    res = Result("Mixed ANOVA (one between-subject and one within-subject factor, Type III)")
    cols, g = p["measures"], p["group"]
    if len(cols) < 2:
        raise AnalysisError("few_columns", "Choose at least two repeated measurements.")
    d = data.complete(df, [g] + cols, res, cols)
    Y, grp = d[cols].astype(float).to_numpy(), d[g].astype(str).to_numpy()
    names, counts = np.unique(grp, return_counts=True)
    if len(names) < 2:
        raise AnalysisError("group_count", f"'{g}' needs at least two groups.")
    if counts.min() < 2:
        raise AnalysisError("group_size", "Every group needs at least two complete subjects.")
    f, a, rows = rm.fit(Y, grp), util.alpha_of(p), []
    for key, label in (("between", g), ("within", "Time"), ("interaction", f"{g} x Time")):
        r = f[key]
        pv = r.get("p_gg", r["p"])
        e = r.get("gg", 1.0)
        res.num(**{f"F_{key}": r["F"], f"p_{key}": pv, f"p_raw_{key}": r["p"], f"df1_{key}": r["df1"] * e,
                   f"df2_{key}": r["df2"] * e, f"eta_{key}": r["eta_p"]})
        res.flag(**{f"sig_{key}": pv < a})
        rows.append({"Effect": label, "SS": r["ss"], "Error SS": r["ss_error"], "df1": r["df1"], "df2": r["df2"], "F": r["F"],
                     "p (uncorrected)": r["p"], "p (Greenhouse-Geisser)": r.get("p_gg"), "p (Huynh-Feldt)": r.get("p_hf"),
                     "Partial eta squared": r["eta_p"]})
    m = f["mauchly"]
    res.num(n=len(Y), k=len(cols), n_groups=len(names), group=g, gg=f["within"]["gg"], hf=f["within"]["hf"],
            mauchly_W=m["W"] if m else None, mauchly_p=m["p"] if m else None)
    cs = pd.DataFrame([{g: n, "Measurement": c, "n": int((grp == n).sum()), "Mean": Y[grp == n, i].mean(),
                        "SD": Y[grp == n, i].std(ddof=1)} for n in names for i, c in enumerate(cols)])
    res.table("Cell means", cs)
    res.table("Mixed ANOVA", pd.DataFrame(rows))
    if m:
        res.table("Mauchly's test of sphericity", util.one_row(W=m["W"], p=m["p"]))
    fig, ax = theme.new(4.8)
    for n in names:
        y = Y[grp == n]
        ax.errorbar(range(len(cols)), y.mean(0), yerr=y.std(0, ddof=1), marker="o", capsize=4, label=n)
    ax.set_xticks(range(len(cols)), cols)
    ax.set_ylabel("Value (mean, SD)")
    ax.legend(title=g)
    res.figure("profile", "Mean profile of each group", fig)
    return res
