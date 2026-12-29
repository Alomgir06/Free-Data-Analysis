import itertools
import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, reg, theme, ts, util


def design(Y, q):
    """Levels regression of an ARDL model with the lag orders q, from row max(q) on."""
    m, n = max(q), len(Y)
    cols = [np.ones(n - m)] + [Y[m - l:n - l, 0] for l in range(1, q[0] + 1)] + [Y[m - l:n - l, j] for j in range(1, len(q)) for l in range(q[j] + 1)]
    return np.column_stack(cols), Y[m:, 0]


def run(df, p):
    y, xs, ask = p["y"], reg.names(p, "xs", "other series"), int(p.get("lags", 0))
    vs, ardl = [y, *xs], p.get("method", "johansen") == "ardl"
    k = len(vs)
    if k > (5 if ardl else 8):
        raise AnalysisError("too_many", f"Please choose at most {4 if ardl else 7} other series.")
    res = Result("ARDL bounds test" if ardl else "Johansen cointegration test")
    d, clock = ts.series(df, p, res, vs, 25)
    Y, n = d.to_numpy(), len(d)
    if np.linalg.matrix_rank((Y - Y.mean(0)) / Y.std(0), tol=1e-7 * n) < k:
        raise AnalysisError("collinear", "One series follows exactly from the others. Please leave it out.")
    if n - 2 * max(ask, 1) * (k + 1) < 5:
        raise AnalysisError("too_few_rows", f"There are too few time points ({n}) for {k} series with {max(ask, 1)} lags.")
    blank = dict(found_j=False, none_j=False, full=False, found_a=False, none_a=False, between=False)
    if not ardl:
        from statsmodels.tsa.vector_ar.vecm import coint_johansen
        from statsmodels.tsa.vector_ar.var_model import VAR
        q = ask
        if not q:
            most = max(1, min(8, (n - 10) // (2 * k + 1)))
            q = 1 + int(np.argmin([VAR(Y[most - i:]).fit(i).aic for i in range(1, most + 1)]))
        j = coint_johansen(Y, 0, max(q, 1) - 1)
        rank = next((i for i in range(k) if j.lr1[i] < j.cvt[i, 1]), k)
        t = lambda s, c: pd.DataFrame({"Relations assumed": [f"none" if i == 0 else f"at most {i}" for i in range(k)], "Eigenvalue": j.eig, "Statistic": s, "10% limit": c[:, 0], "5% limit": c[:, 1], "1% limit": c[:, 2], "Rejected at 5%": ["yes" if a > b else "no" for a, b in zip(s, c[:, 1])]})
        res.num(k=k, n=n - q, lags=q, rank=rank, trace=j.lr1[0], limit=j.cvt[0, 1])
        res.flag(**{**blank, "found_j": 0 < rank < k, "none_j": rank == 0, "full": rank == k}, ardl=False, auto=not ask)
        res.table("Trace test", t(j.lr1, j.cvt))
        res.table("Largest-eigenvalue test", t(j.lr2, j.cvm))
        if 0 < rank < k:
            if abs(j.evec[0, 0]) < 1e-9 * np.abs(j.evec[:, 0]).max():
                raise AnalysisError("no_fit", f"'{y}' does not take part in the relation. Please choose another main series.")
            b = j.evec[:, 0] / j.evec[0, 0]
            res.table("Strongest long-run relation", pd.DataFrame({"Series": vs, "Weight": b, f"Effect on {y} in the long run": [None, *(-b[1:])]}))
        res.note("Johansen's test needs series that become stationary after one difference. Check this with the stationarity tests first.")
        res.note("The two tests can disagree. The trace test is the usual one to report.")
        s, top, names = j.lr1, j.cvt[:, 1], [f"r = 0" if i == 0 else f"r ≤ {i}" for i in range(k)]
        label = "Trace statistic"
    else:
        from statsmodels.tsa.ardl import UECM, pss_critical_values
        from statsmodels.tsa.ardl.model import _pss_pvalue
        most = min(ask or (4 if k < 5 else 3), 4 if not ask else 12)
        q = (ask,) * k
        if not ask:
            best = np.inf
            for o in itertools.product(range(1, most + 1), *[range(1, most + 1)] * (k - 1)):
                X, t = design(Y, o)
                X, t = X[max(o) - most or None:] if max(o) == most else X[most - max(o):], t[most - max(o):]
                if len(t) <= X.shape[1] + 2:
                    continue
                e = t - X @ np.linalg.lstsq(X, t, rcond=None)[0]
                c = len(t) * np.log((e ** 2).mean()) + 2 * X.shape[1]
                if c < best - 1e-10:
                    best, q = c, o
            res.step(f"Compared {most ** k} lag orders from 1 to {most} by AIC on the same {n - most} time points.")
        if n - max(q) - 1 - sum(q) - k < 5:
            raise AnalysisError("too_few_rows", f"There are too few time points ({n}) for these lags.")
        f = UECM(d[y], q[0], d[xs], {c: v for c, v in zip(xs, q[1:])}, trend="c").fit()
        w = [i for i, c in enumerate(f.params.index) if c.endswith(".L1") and not c.startswith("D.")]
        coef, V = f.params.to_numpy(), f.cov_params().to_numpy()
        F = float(coef[w] @ np.linalg.solve(V[np.ix_(w, w)], coef[w]) / k)
        # The limits depend on the number of other series. The library's own test also counts the main series, which gives limits that are too low.
        cv = pd.DataFrame({side: pss_critical_values.crit_vals[(k - 1, 3, up)] for side, up in (("lower", False), ("upper", True))}, index=pss_critical_values.crit_percentiles)
        pl, pu = (float(_pss_pvalue(F, k - 1, 3, up)) for up in (False, True))
        ec = coef[w[0]]
        low, high = float(cv.loc[95.0, "lower"]), float(cv.loc[95.0, "upper"])
        rows = []
        for i, c in zip(w[1:], xs):
            g = np.zeros(len(coef))
            g[i], g[w[0]] = -1 / ec, coef[i] / ec ** 2
            th, se = -coef[i] / ec, np.sqrt(g @ V @ g)
            rows.append({"Series": c, f"Long-run effect on {y}": th, "SE": se, "t": th / se, "p": 2 * stats.t.sf(abs(th / se), f.df_resid)})
        res.num(k=k, n=int(f.nobs), order=",".join(map(str, q)), F=F, low=low, high=high, speed=ec, p_low=pl, p_high=pu)
        res.flag(**{**blank, "found_a": F > high, "none_a": F < low, "between": low <= F <= high}, ardl=True, auto=not ask)
        res.table("Bounds test", pd.DataFrame([{"Level": f"{100 - lv:g}%", "Lower limit (no differencing needed)": r["lower"], "Upper limit (one difference)": r["upper"], "F": F} for lv, r in cv.iterrows()]))
        res.table("p values of the bounds test", util.one_row(**{"F": F, "p if all series are stationary": pl, "p if all need one difference": pu}))
        res.table("Long-run effects", pd.DataFrame(rows))
        res.table("Error-correction model", pd.DataFrame({"Term": [c.replace("const", "Constant").replace("D.", "Change in ").replace(".L", ", lag ") for c in f.params.index], "Coefficient": coef, "SE": f.bse.to_numpy(), "t": f.tvalues.to_numpy(), "p": f.pvalues.to_numpy()}))
        res.note("Long-run effects are meaningful only when the test finds a relation. The speed of adjustment should lie between -1 and 0; the closer to -1, the faster a gap closes.")
        res.note("No series may need two differences. Check this with the stationarity tests first.")
        s, top, names, label = np.array([F]), np.array([high]), ["F"], "Statistic"
    if n < 50:
        res.note("With fewer than about 50 time points these tests reject too often. Treat the result with caution.")
    Z = (d - d.mean()) / d.std()
    res.figure("series", "Series", ts.lines(clock, {c: Z[c] for c in vs}, "Scaled value (SD)"))
    fig, ax = theme.new(max(3, 0.8 * len(s) + 2))
    ax.bar(range(len(s)), s, width=0.5, color=theme.COLORS[0], alpha=0.6, label=label)
    ax.scatter(range(len(s)), top, marker="_", s=900, color=theme.COLORS[1], linewidths=2, label="5% limit" + (" (upper)" if ardl else ""))
    ax.set_xticks(range(len(s)), names)
    ax.set_xlim(-0.7, len(s) - 0.3)
    ax.set_ylabel(label)
    ax.legend(loc="center left", bbox_to_anchor=(1, 0.5), markerscale=0.35)
    res.figure("test", "Test against its limits", fig)
    return res
