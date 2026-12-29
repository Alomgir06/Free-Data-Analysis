import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.tsa.vector_ar.var_model import VAR
from rda import Result, AnalysisError, reg, theme, ts, util


def run(df, p):
    vs, a, ask, h = reg.names(p, "values", "series", 2), util.alpha_of(p), int(p.get("lags", 0)), int(p.get("ahead", 10))
    k = len(vs)
    if k > 6:
        raise AnalysisError("too_many", "Please choose at most six series.")
    res = Result("Vector autoregression with Granger causality tests")
    d, clock = ts.series(df, p, res, vs, 20)
    if p.get("difference"):
        d = d.diff().iloc[1:].reset_index(drop=True)
        res.step("Took first differences of every series.")
    X = d.to_numpy()
    if np.linalg.matrix_rank((X - X.mean(0)) / np.maximum(X.std(0), 1e-300), tol=1e-8 * len(X)) < k:
        raise AnalysisError("collinear", "One series follows exactly from the others, or does not vary. Please leave it out.")
    n = len(X)
    most = min(8 if not clock.season() else max(8, min(clock.season(), 12)), (n - 10) // (k + 1) - 1, (n - 1) // (k + 1) // 2)
    if max(ask, 1) > max(most, 1) + (4 if ask else 0) or most < 1 or n - ask < k * ask + 1 + 10:
        raise AnalysisError("too_few_rows", f"There are too few time points ({n}) for {k} series" + (f" with {ask} lags." if ask else "."))
    m = VAR(X)
    table = []
    for q in range(1, most + 1):
        f = VAR(X[most - q:]).fit(q)
        table.append({"Lags": q, "AIC": f.aic, "HQ": f.hqic, "BIC": f.bic})
    table = pd.DataFrame(table)
    q = ask or int(table["Lags"][table["AIC"].idxmin()])
    f = m.fit(q)
    root = float(np.abs(np.linalg.eigvals(np.vstack([np.hstack(list(f.coefs)), np.eye(k * (q - 1), k * q)]))).max())
    rows = []
    for j in range(k):
        for i in range(k):
            if i != j:
                g = f.test_causality(j, [i], kind="f")
                rows.append({"From": vs[i], "To": vs[j], "F": g.test_statistic, "df1": g.df[0], "df2": g.df[1], "p": g.pvalue})
    g = pd.DataFrame(rows)
    g["Adjusted p"] = util.adjust(g["p"], "holm")
    hit = g[g["Adjusted p"] < a]
    res.num(k=k, n=int(f.nobs), lags=q, root=root, links=", ".join(f"{r.From} → {r.To}" for r in hit.itertuples()) or "none", level=a, ordered=", ".join(vs), form="the first differences" if p.get("difference") else "the series")
    res.flag(any=len(hit) > 0, stable=root < 1, auto=not ask)
    res.table("Granger causality", g)
    res.table("Choosing the number of lags", table)
    terms = ["Constant"] + [f"{v}, lag {l}" for l in range(1, q + 1) for v in vs]
    res.table("Coefficients", pd.concat([pd.DataFrame({"Equation": vs[j], "Term": terms, "Coefficient": f.params[:, j], "SE": f.stderr[:, j], "t": f.tvalues[:, j], "p": 2 * stats.t.sf(np.abs(f.tvalues[:, j]), f.df_resid)}) for j in range(k)]))
    irf = f.irf(h)
    R, s = irf.orth_irfs, irf.stderr(orth=True)
    share = f.fevd(h + 1).decomp
    res.table("Impulse responses", pd.DataFrame([{"Shock to": vs[i], "Response of": vs[j], "Steps after": t, "Response": R[t, j, i], "SE": s[t, j, i]} for i in range(k) for j in range(k) for t in range(h + 1)]))
    res.table(f"Share of the {h}-step forecast variance, %", pd.DataFrame(100 * share[:, h - 1, :], columns=[f"Shock to {v}" for v in vs]).assign(Series=vs)[["Series", *[f"Shock to {v}" for v in vs]]])
    res.note("Impulse responses depend on the order of the series: each one can react at once only to those listed before it. Order them from the least to the most quickly reacting.")
    if not p.get("difference"):
        res.note("These tests assume stationary series. Check them with the stationarity tests first. If they are not stationary, use first differences, or a VECM when they are cointegrated.")
    fig, axs = theme.new(min(12, 1.9 * k + 1), min(12, 1.6 * k + 0.6), nrows=k, ncols=k, sharex=True)
    z = stats.norm.ppf(1 - a / 2)
    for i in range(k):
        for j in range(k):
            ax = axs[j, i]
            ax.fill_between(range(h + 1), R[:, j, i] - z * s[:, j, i], R[:, j, i] + z * s[:, j, i], color=theme.COLORS[0], alpha=0.2, linewidth=0)
            ax.plot(range(h + 1), R[:, j, i], color=theme.COLORS[0])
            ax.axhline(0, color="black", linewidth=0.7)
            if j == 0:
                ax.set_title(f"Shock to {vs[i]}")
            if i == 0:
                ax.set_ylabel(vs[j])
            if j == k - 1:
                ax.set_xlabel("Steps after")
    res.figure("responses", "Impulse responses", fig)
    fig, ax = theme.new(4.8, 0.45 * k + 1.5)
    left = np.zeros(k)
    for i in range(k):
        w = 100 * share[:, h - 1, i]
        ax.barh(range(k), w, left=left, color=theme.COLORS[i], label=f"Shock to {vs[i]}")
        left += w
    ax.set_yticks(range(k), vs)
    ax.invert_yaxis()
    ax.set_xlabel(f"% of the {h}-step forecast variance")
    ax.legend(loc="center left", bbox_to_anchor=(1, 0.5))
    res.figure("share", "Share of forecast variance", fig)
    return res
