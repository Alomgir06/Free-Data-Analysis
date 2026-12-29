import numpy as np
import pandas as pd
from rda import Result, AnalysisError, data, theme, util, rm


def run(df, p):
    res = Result("One-way repeated-measures ANOVA")
    cols = p["measures"]
    if len(cols) < 2:
        raise AnalysisError("few_columns", "Choose at least two repeated measurements.")
    Y = data.complete(df, cols, res, cols).astype(float).to_numpy()
    if len(Y) < 3:
        raise AnalysisError("group_size", "At least three complete subjects are needed.")
    f = rm.fit(Y)
    w, m = f["within"], f["mauchly"]
    res.num(n=len(Y), k=len(cols), F=w["F"], df1=w["df1"], df2=w["df2"], p=w["p"], gg=w["gg"], hf=w["hf"],
            p_gg=w["p_gg"], p_hf=w["p_hf"], df1_gg=w["df1"] * w["gg"], df2_gg=w["df2"] * w["gg"], eta_p=w["eta_p"],
            mauchly_W=m["W"] if m else None, mauchly_p=m["p"] if m else None)
    res.flag(significant=w["p_gg"] < util.alpha_of(p), corrected=len(cols) > 2)
    res.table("Descriptive statistics", util.summary(dict(zip(cols, Y.T)), "Measurement"))
    res.table("Repeated-measures ANOVA", pd.DataFrame([
        {"Correction": c, "F": w["F"], "df1": w["df1"] * e, "df2": w["df2"] * e, "p": q, "Epsilon": e, "Partial eta squared": w["eta_p"]}
        for c, e, q in (("None (sphericity assumed)", 1.0, w["p"]), ("Greenhouse-Geisser", w["gg"], w["p_gg"]), ("Huynh-Feldt", w["hf"], w["p_hf"]))]))
    if m:
        res.table("Mauchly's test of sphericity", util.one_row(W=m["W"], p=m["p"]))
    res.note("The Greenhouse-Geisser result is reported whatever Mauchly's test shows, because that test is unreliable in small samples.")
    fig, ax = theme.new(4.4)
    ax.plot(range(len(cols)), Y.T, color="#BBBBBB", lw=0.7)
    ax.errorbar(range(len(cols)), Y.mean(0), yerr=Y.std(0, ddof=1), marker="o", capsize=4, color=theme.COLORS[0], zorder=4)
    ax.set_xticks(range(len(cols)), cols)
    ax.set_ylabel("Value (mean, SD)")
    res.figure("profile", "Individual profiles with mean and SD", fig)
    return res
