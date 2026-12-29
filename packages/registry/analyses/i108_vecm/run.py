import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.tsa.vector_ar.var_model import VAR
from statsmodels.tsa.vector_ar.vecm import VECM, coint_johansen
from rda import Result, AnalysisError, reg, theme, ts, util


def run(df, p):
    vs, a, ask, r = reg.names(p, "values", "series", 2), util.alpha_of(p), int(p.get("lags", 0)), int(p.get("rank", 0))
    k = len(vs)
    if k > 6:
        raise AnalysisError("too_many", "Please choose at most six series.")
    if r >= k:
        raise AnalysisError("rank", f"{k} series can have at most {k - 1} long-run relations.")
    res = Result("Vector error-correction model")
    d, clock = ts.series(df, p, res, vs, 25)
    Y, n = d.to_numpy(), len(d)
    if np.linalg.matrix_rank((Y - Y.mean(0)) / Y.std(0), tol=1e-7 * n) < k:
        raise AnalysisError("collinear", "One series follows exactly from the others. Please leave it out.")
    q = ask
    if not q:
        most = max(1, min(8, (n - 10) // (2 * k + 1)))
        q = max(2, 1 + int(np.argmin([VAR(Y[most - i:]).fit(i).aic for i in range(1, most + 1)])))
    if n - q - k * q - 1 < 10:
        raise AnalysisError("too_few_rows", f"There are too few time points ({n}) for {k} series with {q} lags.")
    auto_rank = not r
    if auto_rank:
        j = coint_johansen(Y, 0, q - 1)
        r = next((i for i in range(k) if j.lr1[i] < j.cvt[i, 1]), k)
        if r == 0:
            raise AnalysisError("no_relation", "The trace test finds no long-run relation, so a VECM does not fit. Use a VAR of first differences instead.")
        if r == k:
            raise AnalysisError("full_rank", "The trace test suggests that the series are already stationary, so a VAR in levels fits better.")
        res.step(f"The trace test at the 5% level gave {r} long-run relation{'s' if r > 1 else ''}.")
    try:
        f = VECM(Y, k_ar_diff=q - 1, coint_rank=r, deterministic="co").fit()
        ok = np.isfinite(f.stderr_alpha).all() and np.isfinite(f.alpha).all()
    except np.linalg.LinAlgError:
        ok = False
    if not ok:
        raise AnalysisError("no_fit", "The model could not be fitted. One series may be a straight line, or there are too many lags.")
    names = [f"Relation {i + 1}" for i in range(r)]
    al, se, pv = f.alpha, f.stderr_alpha, f.pvalues_alpha
    # A series returns to the relation when its adjustment has the sign opposite to its weight.
    back = [vs[i] for i in range(k) if pv[i, 0] < a and al[i, 0] * f.beta[i, 0] < 0]
    res.num(rank=r, lags=q, n=n - q, first=vs[0], speed=al[0, 0], p=pv[0, 0], movers=", ".join(back))
    res.flag(moves=bool(back), auto=not ask, auto_rank=auto_rank)
    with np.errstate(all="ignore"):
        rows = [{"Relation": names[c], "Series": vs[i], "Weight": f.beta[i, c], "SE": f.stderr_beta[i, c] or None, "z": f.tvalues_beta[i, c] if f.stderr_beta[i, c] else None, "p": f.pvalues_beta[i, c] if f.stderr_beta[i, c] else None} for c in range(r) for i in range(k)]
    res.table("Long-run relations", pd.DataFrame(rows))
    res.table("Speed of adjustment", pd.DataFrame([{"Relation": names[c], "Equation": f"Change in {vs[i]}", "Adjustment": al[i, c], "SE": se[i, c], "z": al[i, c] / se[i, c], "p": pv[i, c]} for c in range(r) for i in range(k)]))
    short = [{"Equation": f"Change in {vs[i]}", "Term": "Constant", "Coefficient": f.det_coef[i, 0], "SE": f.stderr_det_coef[i, 0], "z": f.tvalues_det_coef[i, 0], "p": f.pvalues_det_coef[i, 0]} for i in range(k)]
    for i in range(k):
        for c in range(k * (q - 1)):
            short.append({"Equation": f"Change in {vs[i]}", "Term": f"Change in {vs[c % k]}, lag {c // k + 1}", "Coefficient": f.gamma[i, c], "SE": f.stderr_gamma[i, c], "z": f.tvalues_gamma[i, c], "p": f.pvalues_gamma[i, c]})
    res.table("Short-run effects", pd.DataFrame(short).sort_values("Equation", key=lambda s: s.map({f"Change in {v}": i for i, v in enumerate(vs)}), kind="stable"))
    res.note("In the long run, the weighted sum of the series stays constant. A weight of -1 for a second series means that it rises one for one with the first.")
    res.note("The model needs series that become stationary after one difference and that are cointegrated. Check both first.")
    E = Y @ f.beta
    fig = ts.lines(clock, {c: E[:, i] - E[:, i].mean() for i, c in enumerate(names)}, "Distance from the relation")
    fig.axes[0].axhline(0, color="black", linewidth=0.8)
    res.figure("gap", "Distance from the long-run relation", fig)
    z = stats.norm.ppf(1 - a / 2)
    res.figure("speed", "Speed of adjustment", reg.forest(vs, al[:, 0], al[:, 0] - z * se[:, 0], al[:, 0] + z * se[:, 0], f"Adjustment to relation 1 ({100 * (1 - a):g}% CI)"))
    return res
