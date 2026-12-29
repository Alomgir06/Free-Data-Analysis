import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from rda import Result, AnalysisError, data, reg, theme, util


def run(df, p):
    y, x, w, cv, a = p["y"], p["x"], p["w"], list(p.get("controls") or []), util.alpha_of(p)
    res = Result("Moderated linear regression")
    d = data.complete(df, [y, x, w, *cv], res, [y, x]).copy()
    isnum = pd.api.types.is_numeric_dtype(d[w]) and not pd.api.types.is_bool_dtype(d[w])
    if d[y].nunique() < 2:
        raise AnalysisError("constant", f"'{y}' has the same value in every row.")
    if not isnum and d[w].nunique() > 6:
        raise AnalysisError("too_many_levels", f"'{w}' has {d[w].nunique()} categories; at most 6 can be used as a moderator.")
    raw_x, raw_w = d[x].astype(float), d[w]
    mx, mw = (raw_x.mean(), raw_w.mean() if isnum else 0.0) if p.get("centre", True) else (0.0, 0.0)
    d[x] = raw_x - mx
    if isnum:
        d[w] = raw_w.astype(float) - mw
    if p.get("centre", True):
        res.step(f"Centred {x} at its mean ({mx:.6g})" + (f" and {w} at its mean ({mw:.6g})." if isnum else "."))
    M, _ = reg.design(d, [x, w, *cv], res)
    mods = [w] if isnum else [c for c in M.columns if c.startswith(f"{w}: ")]
    prod = pd.DataFrame({f"{x} × {c}": M[x] * M[c] for c in mods})
    X = pd.concat([M, prod], axis=1)
    Z = X.to_numpy()
    if len(d) <= X.shape[1] or np.linalg.matrix_rank(Z / np.sqrt((Z ** 2).sum(0))) < X.shape[1]:
        raise AnalysisError("collinear", "The interaction cannot be separated from the other terms in these data. More rows, or more variation within each group, are needed.")
    f0, f = sm.OLS(d[y].astype(float), M).fit(), sm.OLS(d[y].astype(float), X).fit()
    if f.ssr <= 1e-20 * f.centered_tss:
        raise AnalysisError("no_variation", "The model fits these data perfectly, so nothing can be tested.")
    F, pv, df1 = f.compare_f_test(f0)
    b, V, q = f.params, f.cov_params(), stats.t.ppf(1 - a / 2, f.df_resid)

    def slope(at):
        """`at` gives the moderator columns; returns the slope of x and its test."""
        c = pd.Series(0.0, index=X.columns)
        c[x] = 1.0
        for m, v in at.items():
            c[f"{x} × {m}"] = v
        s, se = float(c @ b), float(np.sqrt(c @ V @ c))
        return {"Slope": s, "SE": se, "t": s / se, "p": 2 * stats.t.sf(abs(s / se), f.df_resid), "CI low": s - q * se, "CI high": s + q * se}
    if isnum:
        m, sd = raw_w.mean(), raw_w.std()
        points = {"Mean - 1 SD": m - sd, "Mean": m, "Mean + 1 SD": m + sd}
        ats = {k: {w: v - mw} for k, v in points.items()}
    else:
        order = sorted(d[w].astype(str).unique())
        ats = {k: {c: float(c == f"{w}: {k}") for c in mods} for k in order}
        points = None
    s = pd.DataFrame([{w: k, **({"Value": points[k]} if points else {}), **slope(v)} for k, v in ats.items()])
    res.num(y=y, x=x, w=w, n=len(d), F=F, df1=int(df1), df2=f.df_resid, p=pv, dr2=f.rsquared - f0.rsquared, dr2_pct=100 * (f.rsquared - f0.rsquared), r2=f.rsquared)
    res.flag(significant=pv < a, numeric=isnum)
    res.table("Coefficients", reg.coefficients(f, X, a))
    res.table(f"Slope of {x} at levels of {w}", s)
    res.table("Interaction test", util.one_row(**{"Change in R squared": f.rsquared - f0.rsquared, "F": F, "df1": int(df1), "df2": f.df_resid, "p": pv, "R squared": f.rsquared}))
    if isnum:
        t = f"{x} × {w}"
        A, B, C = b[t] ** 2 - q ** 2 * V.loc[t, t], 2 * (b[x] * b[t] - q ** 2 * V.loc[x, t]), b[x] ** 2 - q ** 2 * V.loc[x, x]
        disc = B * B - 4 * A * C
        lo, hi = raw_w.min(), raw_w.max()
        roots = sorted((-B + g * np.sqrt(disc)) / (2 * A) + mw for g in (-1, 1)) if disc > 0 and A != 0 else []
        edges = [lo, *[r for r in roots if lo < r < hi], hi]
        jn = []
        for u, v in zip(edges, edges[1:]):
            k = slope({w: (u + v) / 2 - mw})
            jn.append({f"{w} from": u, "to": v, f"Slope of {x}": ("positive" if k["Slope"] > 0 else "negative") if k["p"] < a else "not clearly different from zero"})
        res.table("Where the slope is significant (Johnson-Neyman)", pd.DataFrame(jn))
    fig, ax = theme.new(4.8)
    base = f.params["Intercept"] + sum(b[c] * X[c].mean() for c in M.columns if c not in ("Intercept", x, *mods))
    for i, (k, at) in enumerate(ats.items()):
        inside = raw_x if isnum else raw_x[d[w].astype(str) == k]
        xs = np.array([inside.min(), inside.max()])
        if not isnum:
            ax.scatter(inside, d.loc[inside.index, y], s=12, color=theme.COLORS[i], alpha=0.5, linewidths=0)
        ax.plot(xs, base + sum(b[c] * v for c, v in at.items()) + s["Slope"][i] * (xs - mx), color=theme.COLORS[i], label=f"{k} ({points[k]:.3g})" if points else k)
    ax.set_xlabel(x)
    ax.set_ylabel(y + (" (from the model)" if isnum else ""))
    ax.legend(title=w)
    res.figure("interaction", "Interaction plot", fig)
    return res
