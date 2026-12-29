import numpy as np
import pandas as pd
from rda import Result, AnalysisError, data, reg, theme, util


def run(df, p):
    tg, ld, gr, a = p["target"], p["loading"], p["group"], util.alpha_of(p)
    res = Result("Normalised band intensity, Welch's t-test against the control")
    d = data.complete(df, [tg, ld, gr], res, [tg, ld])
    if (d[ld] <= 0).any() or (d[tg] < 0).any():
        raise AnalysisError("not_positive", "Band intensities cannot be negative, and the loading control must be above zero.")
    g = data.groups(pd.DataFrame({"v": d[tg] / d[ld], gr: reg.labels(d[gr])}), "v", gr, Result(""))
    c = util.control_of(list(g), p.get("control"))
    base = np.mean(g[c])
    if base == 0:
        raise AnalysisError("control", "The control group has no signal, so nothing can be expressed relative to it.")
    g = {k: v / base for k, v in g.items()}
    t = util.vs_control(g, c, a)
    t.insert(2, "Relative level", 1 + t["Difference"])
    r = t.iloc[int(t["Difference"].abs().argmax())]
    sig = int((t["Adjusted p"] < a).sum())
    res.num(target=tg, loading=ld, control=c, top=r["Group"], fold=r["Relative level"], diff=r["Difference"], ci_low=r["CI low"], ci_high=r["CI high"], t=r["t"], df=r["df"], p=r["Adjusted p"], conf=100 * (1 - a), k=len(t), k_sig=sig)
    res.flag(one=len(t) == 1, significant=sig > 0)
    res.table(f"Each group against {c}", t)
    res.table("Relative level in each group", util.summary(g))
    if min(len(v) for v in g.values()) < 3:
        res.note("A group has only two samples. At least three biological replicates are usually expected.")
    res.note("Compare bands from the same blot, below saturation. Each row must be a separate biological sample, not a second exposure of the same one.")
    res.figure("level", "Relative protein level", theme.group_plot(g, f"{tg} / {ld}, relative to {c}", gr))
    return res
