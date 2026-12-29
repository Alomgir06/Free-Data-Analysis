import numpy as np
import pandas as pd
from rda import Result, AnalysisError, data, reg, theme, util


def run(df, p):
    tg, refs, gr, a = p["target"], reg.names(p, "refs", "reference gene"), p["group"], util.alpha_of(p)
    et, er = float(p.get("eff_target", 100)), float(p.get("eff_ref", 100))
    res = Result("Relative expression by 2^-ΔΔCt, Welch's t-test on ΔCt")
    d = data.complete(df, [tg, *refs, gr], res, [tg, *refs])
    if len(d) and ((d[[tg, *refs]] <= 0) | (d[[tg, *refs]] > 50)).any().any():
        raise AnalysisError("ct_range", "Ct values should lie between 0 and 50. Please check the chosen columns.")
    # On the log2 scale one cycle is worth log2(1 + efficiency), which is 1 at 100%.
    dct = d[tg] * np.log2(1 + et / 100) - d[refs].mean(axis=1) * np.log2(1 + er / 100)
    g = data.groups(pd.DataFrame({"v": dct, gr: reg.labels(d[gr])}), "v", gr, Result(""))
    c = util.control_of(list(g), p.get("control"))
    t = util.vs_control(g, c, a)
    out = pd.DataFrame({"Group": t["Group"], "n": t["n"], "ΔΔCt": t["Difference"], "Fold change": 2 ** -t["Difference"], "Fold CI low": 2 ** -t["CI high"], "Fold CI high": 2 ** -t["CI low"], "t": t["t"], "df": t["df"], "p": t["p"], "Adjusted p": t["Adjusted p"]})
    r = out.iloc[int(out["ΔΔCt"].abs().argmax())]
    sig = int((out["Adjusted p"] < a).sum())
    res.num(target=tg, refs=", ".join(refs), control=c, top=r["Group"], ddct=r["ΔΔCt"], fold=r["Fold change"], ci_low=r["Fold CI low"], ci_high=r["Fold CI high"], t=r["t"], df=r["df"], p=r["Adjusted p"],
            conf=100 * (1 - a), k=len(out), k_sig=sig, eff_target=et, eff_ref=er)
    res.flag(one=len(out) == 1, significant=sig > 0, corrected=et != 100 or er != 100)
    res.table(f"Fold change against {c}", out)
    s = util.summary(g)
    s.insert(2, "Mean relative expression", [2 ** -(np.mean(v) - np.mean(g[c])) for v in g.values()])
    res.table("ΔCt in each group", s)
    if min(len(v) for v in g.values()) < 3:
        res.note("A group has only two samples. At least three biological replicates are usually expected.")
    res.note("Each row must be a separate biological sample. Counting technical repeats as samples makes p values too small. The reference genes should not change between the groups.")
    res.figure("fold", "Fold change", reg.forest(list(out["Group"]), out["Fold change"], out["Fold CI low"], out["Fold CI high"], f"Fold change against {c} ({100 * (1 - a):g}% CI, log scale)", 1.0, True))
    res.figure("dct", "ΔCt of every sample", theme.group_plot(g, "ΔCt", gr))
    return res
