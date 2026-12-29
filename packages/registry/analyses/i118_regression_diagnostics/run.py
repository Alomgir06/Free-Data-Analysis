import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import integrate, stats
from rda import Result, AnalysisError, data, reg, theme, ts, util


def dw_p(X, e, dw):
    """P value for positive autocorrelation: exact below 100 rows (Imhof), else by a normal curve with the right mean and variance."""
    n = len(e)
    A = 2 * np.eye(n) - np.eye(n, k=1) - np.eye(n, k=-1)
    A[0, 0] = A[-1, -1] = 1
    Q = np.linalg.qr(X, mode="complete")[0][:, X.shape[1]:]
    w = np.linalg.eigvalsh(Q.T @ A @ Q)
    if n >= 100:
        k = len(w)
        m = w.mean()
        return stats.norm.cdf(dw, m, np.sqrt(2 * ((w - m) ** 2).sum() / (k * (k + 2))))
    c = w - dw
    f = lambda u: np.sin(0.5 * np.arctan(c * u).sum()) / (u * np.prod((1 + (c * u) ** 2) ** 0.25))
    s = np.abs(c).max()
    g = lambda t: f(t / (1 - t) / s) / (1 - t) ** 2 / s
    return float(np.clip(0.5 - integrate.quad(g, 0, 1, limit=500, epsabs=1e-12, epsrel=1e-10)[0] / np.pi, 0, 1))


def lm_test(e2, Z):
    """n times R squared of a regression, with its chi-square p value."""
    b = np.linalg.lstsq(Z, e2, rcond=None)[0]
    s = len(e2) * (1 - ((e2 - Z @ b) ** 2).sum() / ((e2 - e2.mean()) ** 2).sum())
    k = np.linalg.matrix_rank(Z) - 1
    return s, k, stats.chi2.sf(s, k)


def run(df, p):
    y, xs, tm, a, lags = p["y"], reg.names(p, "predictors"), p.get("time") or None, util.alpha_of(p), int(p.get("lags", 1))
    res = Result("Diagnostics of a linear regression")
    d, _ = ts.order(df, p, res)
    d = data.complete(d, [y, *xs, *([tm] if tm and tm not in xs else [])], res, [y])
    X, _ = reg.design(d, xs, res)
    v, Z = d[y].to_numpy(float), X.to_numpy()
    n, k = Z.shape
    if len(d) and np.ptp(v) == 0:
        raise AnalysisError("constant", f"'{y}' has the same value in every row.")
    if len(d) > 3000:
        raise AnalysisError("too_many_rows", f"This analysis can take at most 3000 rows in a browser; there are {len(d)}.")
    if n - k < 5 + lags:
        raise AnalysisError("too_few_rows", f"There are too few rows ({n}) for {k} coefficients.")
    f = sm.OLS(v, Z).fit()
    if f.ssr <= 1e-20 * max(f.centered_tss, 1e-300):
        raise AnalysisError("no_variation", "The model fits these data perfectly, or the outcome does not vary, so there is nothing to check.")
    e, fit = f.resid, f.fittedvalues
    cols = list(X.columns[1:])
    V = reg.vif(X, cols) if len(cols) > 1 else {cols[0]: 1.0}
    bp = lm_test(e ** 2, Z)
    sd = Z[:, 1:] / Z[:, 1:].std(0)
    W = [np.ones(n), *sd.T] + [sd[:, i] * sd[:, j] for i in range(k - 1) for j in range(i, k - 1)]
    white = lm_test(e ** 2, np.column_stack(W)) if len(W) < n - 2 else None
    dw = ((e[1:] - e[:-1]) ** 2).sum() / (e ** 2).sum()
    past = np.column_stack([np.r_[np.zeros(i), e[:-i]] for i in range(1, lags + 1)])
    G = np.column_stack([Z, past])
    u = e - G @ np.linalg.lstsq(G, e, rcond=None)[0]
    bg = n * (1 - (u ** 2).sum() / (e ** 2).sum())
    fz = (fit - fit.mean()) / fit.std() if fit.std() > 0 else fit
    P = np.column_stack([Z, fz ** 2, fz ** 3])
    extra = np.linalg.matrix_rank(P) - k
    r2 = ((v - P @ np.linalg.lstsq(P, v, rcond=None)[0]) ** 2).sum()
    reset = ((f.ssr - r2) / extra) / (r2 / (n - k - extra)) if extra > 0 and r2 > 0 else None
    reset_p = stats.f.sf(reset, extra, n - k - extra) if reset is not None else None
    s, c = stats.skew(e), stats.kurtosis(e)
    jb = n / 6 * (s ** 2 + c ** 2 / 4)
    jb_p, sw = stats.chi2.sf(jb, 2), stats.shapiro(e)
    lev = (np.linalg.qr(Z)[0] ** 2).sum(1)
    with np.errstate(all="ignore"):
        inner = e / np.sqrt(f.mse_resid * (1 - lev))
        cook = inner ** 2 * lev / (1 - lev) / k
        outer = inner * np.sqrt((n - k - 1) / (n - k - inner ** 2))
    low = dw_p(Z, e, dw)
    worst = max(V, key=V.get)
    far = np.nan_to_num(cook, nan=0, posinf=9e9) > 1
    said = [w for w, bad in (("strongly related predictors (VIF above 10)", V[worst] > 10), ("unequal spread of the residuals", bp[2] < a), ("autocorrelation", min(low, stats.chi2.sf(bg, lags)) < a), ("a curved or missing term (RESET)", reset_p is not None and reset_p < a), ("residuals that are not normal", jb_p < a), ("a row with a very large influence", far.any())) if bad]
    res.num(y=y, n=n, vif=V[worst], vif_name=worst, bp=bp[0], bp_df=bp[1], bp_p=bp[2], dw=dw, dw_p=low, bg=bg, bg_df=lags, bg_p=stats.chi2.sf(bg, lags), reset=reset, reset_df1=int(extra), reset_df2=int(n - k - extra), reset_p=reset_p, jb=jb, jb_p=jb_p, problems=", ".join(said))
    res.flag(problems=bool(said), reset=reset is not None)
    verdict = lambda q: "concern" if q is not None and q < a else "no clear concern"
    res.table("Checks", pd.DataFrame([
        {"Question": "Is the spread of the residuals equal?", "Test": "Breusch-Pagan (studentised)", "Statistic": bp[0], "df": str(bp[1]), "p": bp[2], "Result": verdict(bp[2])},
        *([{"Question": "Is the spread of the residuals equal?", "Test": "White", "Statistic": white[0], "df": str(white[1]), "p": white[2], "Result": verdict(white[2])}] if white else []),
        {"Question": "Are neighbouring residuals unrelated?", "Test": "Durbin-Watson (positive autocorrelation)", "Statistic": dw, "df": "", "p": low, "Result": verdict(low)},
        {"Question": "Are neighbouring residuals unrelated?", "Test": "Breusch-Godfrey", "Statistic": bg, "df": str(lags), "p": stats.chi2.sf(bg, lags), "Result": verdict(stats.chi2.sf(bg, lags))},
        *([{"Question": "Is a straight line enough?", "Test": "Ramsey RESET", "Statistic": reset, "df": f"{extra}, {n - k - extra}", "p": reset_p, "Result": verdict(reset_p)}] if reset is not None else []),
        {"Question": "Are the residuals normal?", "Test": "Jarque-Bera", "Statistic": jb, "df": "2", "p": jb_p, "Result": verdict(jb_p)},
        {"Question": "Are the residuals normal?", "Test": "Shapiro-Wilk", "Statistic": sw.statistic, "df": "", "p": sw.pvalue, "Result": verdict(sw.pvalue)}]))
    res.table("Variance inflation factors", pd.DataFrame({"Term": list(V), "VIF": list(V.values()), "Result": ["above 10: strongly related" if q > 10 else "above 5: watch" if q > 5 else "fine" for q in V.values()]}))
    L = int(4 * (n / 100) ** (2 / 9))
    hc = f.get_robustcov_results("HC3").bse
    nw = f.get_robustcov_results("HAC", maxlags=L, use_correction=False).bse
    pt = lambda se: 2 * stats.t.sf(np.abs(f.params / se), n - k)
    res.table("Coefficients with ordinary and robust standard errors", pd.DataFrame({"Term": list(X.columns), "Coefficient": f.params, "SE": f.bse, "p": f.pvalues, "HC3 SE": hc, "HC3 p": pt(hc), "Newey-West SE": nw, "Newey-West p": pt(nw)}))
    o = np.argsort(-np.nan_to_num(cook, nan=0, posinf=9e9), kind="stable")[:10]
    res.table("Rows with the most influence", pd.DataFrame({"Row": (d.index + 1).to_numpy()[o], "Cook's distance": cook[o], "Leverage": lev[o], "Studentised residual": outer[o]}))
    res.step(f"Newey-West errors used {L} lags without small-sample correction.")
    if not tm:
        res.note("The autocorrelation tests only mean something when the rows are in time order.")
    res.note("Do not remove rows only because they have a large influence. Check them for errors, and report the result with and without them.")
    res.figure("residuals", "Residuals against fitted values", reg.residual_plot(fit, e))
    q = stats.norm.ppf((np.arange(1, n + 1) - 0.5) / n)
    z = np.sort(inner)
    fig = reg.scatter(q, z, "Expected under a normal curve", "Standardised residual")
    fig.axes[0].plot([q[0], q[-1]], [q[0], q[-1]], color="black", linewidth=0.8, linestyle="--")
    res.figure("qq", "Q-Q plot of residuals", fig)
    fig = reg.scatter(lev, outer, "Leverage", "Studentised residual")
    fig.axes[0].axhline(0, color="black", linewidth=0.8)
    for i in o[:3]:
        if np.isfinite(outer[i]):
            fig.axes[0].annotate(f"row {d.index[i] + 1}", (lev[i], outer[i]), xytext=(4, 3), textcoords="offset points", fontsize="small")
    res.figure("influence", "Influence", fig)
    return res
