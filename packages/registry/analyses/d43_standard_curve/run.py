import numpy as np
import pandas as pd
from rda import Result, AnalysisError, curve, data, reg, util


def line(x, intercept, slope):
    return intercept + slope * x


def run(df, p):
    c, y, name, dil, a = p["conc"], p["signal"], p.get("sample") or None, p.get("dilution") or None, util.alpha_of(p)
    four = p.get("model", "4pl") == "4pl"
    label = "four-parameter logistic" if four else "straight-line"
    res = Result(f"Standard curve, {label}")
    if len({v for v in (c, y, name, dil) if v}) != sum(bool(v) for v in (c, y, name, dil)):
        raise AnalysisError("same_column", "Please choose a different column for each field.")
    data.need(df, c, y)
    conc, sig = data.numeric(df, c), data.numeric(df, y)
    blank = int(sig.isna().sum())
    res.step(f"Excluded {blank} of {len(df)} rows without a signal." if blank else "Every row had a signal; none were excluded.")
    std, unk = conc.notna() & sig.notna(), conc.isna() & sig.notna()
    res.step(f"{int(std.sum())} rows with a concentration were used as standards and {int(unk.sum())} without one as unknown samples.")
    x, s = conc[std].to_numpy(), sig[std].to_numpy()
    if (x < 0).any():
        raise AnalysisError("negative", "Concentrations cannot be negative.")
    if len(np.unique(x)) < (4 if four else 3) or np.ptp(s) == 0:
        raise AnalysisError("too_few_doses", f"At least {4 if four else 3} different standard concentrations are needed.")
    if four:
        f, (b, t, e, h) = curve.dose_fit(x, s)
    else:
        q = np.polyfit(x, s, 1)
        f = curve.Fit(line, ["Intercept", "Slope"], q[::-1], x, s)

    def back(v):
        v = np.asarray(v, float)
        with np.errstate(all="ignore"):
            out = 10 ** (e - np.log10((t - b) / (v - b) - 1) / h) if four else (v - f["Intercept"]) / f["Slope"]
            flat = {b: 0.0 if h > 0 else np.inf, t: np.inf if h > 0 else 0.0} if four else {}
        return np.where(np.isfinite(out), out, np.nan) if not flat else np.where(np.isfinite(out) & (v > b) & (v < t), out, np.nan)
    m = pd.DataFrame({"x": x, "s": s}).groupby("x")["s"].agg(["mean", "std", "count"]).reset_index()
    got = back(m["mean"])
    res.table("Curve", f.table(a))
    res.table("Standards read back from the curve", pd.DataFrame({"Known concentration": m["x"], "n": m["count"], "Mean signal": m["mean"], "SD": m["std"], "Read back": got, "Recovery %": np.where(m["x"] > 0, 100 * got / m["x"].where(m["x"] > 0), np.nan)}))
    ns, found, factor = int(unk.sum()), 0, None
    if ns:
        u = sig[unk].to_numpy()
        val = back(u)
        low, high = x[x > 0].min() if four else x.min(), x.max()
        inside = (val >= low) & (val <= high)
        found = int(inside.sum())
        ends = f.f(np.array([low, high]), *f.est)
        place = np.where(inside, "inside the standards", np.where((u > ends.max()), "above the standards" if ends[1] > ends[0] else "below the standards", "below the standards" if ends[1] > ends[0] else "above the standards"))
        factor = data.numeric(df, dil)[unk].to_numpy() if dil else np.ones(ns)
        if np.isnan(factor).any() or (factor <= 0).any():
            raise AnalysisError("dilution", f"'{dil}' needs a value above zero for every unknown sample.")
        who = reg.labels(df[name][unk].fillna("unnamed")) if name else pd.Series([f"Row {i + 1}" for i in np.flatnonzero(unk)])
        k = pd.DataFrame({"Sample": who.to_numpy(), "Signal": u, "Read from curve": val, "Dilution": factor, "Concentration": val * factor, "Position": place})
        res.table("Unknown readings", k)
        if name and k["Sample"].duplicated().any():
            good = k[inside]
            g = good.groupby("Sample", sort=False)["Concentration"].agg(["count", "mean", "std"]).reset_index()
            g["cv"] = 100 * g["std"] / g["mean"]
            res.table("Samples, mean of the readings inside the standards", g.rename(columns={"count": "n", "mean": "Mean concentration", "std": "SD", "cv": "CV %"}))
    res.num(signal=y, model=label, n=f.n, r2=f.r2, r2_pct=100 * f.r2, s=f.s, unknowns=ns, found=found)
    curve.caution(res, f)
    res.flag(unknowns=ns > 0, outside=found < ns, diluted=bool(dil) and ns > 0)
    res.note("Recovery shows how well each standard is read back from its own curve. Many laboratories accept 80 to 120%.")
    fig = curve.plot({y: (x, s, f)}, c, y, a, log=four)
    if found:
        ax = fig.axes[0]
        ax.scatter(val[inside], u[inside], marker="D", s=26, color=curve.theme.COLORS[1], linewidths=0, label="Unknown samples", zorder=4)
        ax.legend()
    res.figure("curve", "Standard curve", fig)
    return res
