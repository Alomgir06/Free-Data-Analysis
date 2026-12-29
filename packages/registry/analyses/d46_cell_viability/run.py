import numpy as np
import pandas as pd
from rda import Result, AnalysisError, curve, data, theme, util


def viability(x, bottom, top, l50, h):
    """Four-parameter logistic written so that l50 is the log10 dose at 50% viability."""
    return curve.pl4(x, bottom, top, l50 + np.log10((top - 50) / (50 - bottom)) / h, h)


def run(df, p):
    dose, sig, blank, a = p["dose"], p["signal"], float(p.get("blank", 0) or 0), util.alpha_of(p)
    res = Result("Cell viability with a four-parameter logistic curve")
    d = data.complete(df, [dose, sig], res, [dose, sig]).astype(float)
    if (d[dose] < 0).any():
        raise AnalysisError("negative", "Doses cannot be negative.")
    ctrl = d.loc[d[dose] == 0, sig]
    if len(ctrl) < 2 or d[dose].nunique() < 2:
        raise AnalysisError("control", "At least two untreated wells with dose 0, and at least one other dose, are needed.")
    base = ctrl.mean() - blank
    if base <= 0:
        raise AnalysisError("blank", "The blank is as large as the untreated wells. Please check its value.")
    x, y = d[dose].to_numpy(), 100 * (d[sig].to_numpy() - blank) / base
    res.step(f"Subtracted a blank of {blank:g} and divided by the mean of {len(ctrl)} untreated wells.")
    g = {f"{v:g}": y[x == v] for v in np.unique(x)}
    if min(len(v) for v in g.values()) < 2:
        raise AnalysisError("group_size", "Every dose needs at least two wells.")
    t, s = util.vs_control(g, "0", a), util.summary(g, "Dose")
    f = None
    try:
        r, (b, top, e, h) = curve.dose_fit(x, y)
        if h < 0 and b < 50 < top:
            f = curve.Fit(viability, ["Bottom", "Top", "log10 IC50", "Hill slope"], (b, top, e - np.log10((top - 50) / (50 - b)) / h, h), x, y)
            if not 10 ** f["log10 IC50"] <= x.max():
                f = None
    except AnalysisError:
        r = None
    low = s.iloc[int(s["Mean"].argmin())]
    sg = int((t["Adjusted p"] < a).sum())
    res.num(n=len(d), blank=blank, k=len(t), k_sig=sg, least=low["Mean"], least_dose=low["Dose"], conf=100 * (1 - a))
    if f:
        lo, hi = f.ci("log10 IC50", a)
        res.num(ic50=10 ** f["log10 IC50"], ci_low=10 ** lo, ci_high=10 ** hi, hill=f["Hill slope"], r2=f.r2, s=f.s)
        res.table("IC50", util.one_row(**{"IC50 (dose at 50% viability)": 10 ** f["log10 IC50"], "CI low": 10 ** lo, "CI high": 10 ** hi, "Hill slope": f["Hill slope"], "Bottom %": f["Bottom"], "Top %": f["Top"], "R squared": f.r2}))
    res.flag(reached=f is not None)
    curve.caution(res, *([f] if f else []))
    res.table("Viability (% of untreated)", s)
    res.table("Each dose against the untreated control", t.rename(columns={"Group": "Dose", "Difference": "Difference in %"}))
    res.note("MTT measures metabolic activity, which stands in for living cells. A drop can also mean slower growth. Wells on one plate are technical repeats; for a paper, repeat the whole experiment and combine the IC50 values.")
    if r is not None:
        fig = curve.plot({sig: (x, y, f or r)}, dose, "Viability (% of untreated)", a, log=True)
        fig.axes[0].axhline(50, color="black", linewidth=0.8, linestyle="--")
        res.figure("curve", "Viability curve", fig)
    res.figure("bars", "Viability at each dose", theme.group_plot(g, "Viability %", dose))
    return res
