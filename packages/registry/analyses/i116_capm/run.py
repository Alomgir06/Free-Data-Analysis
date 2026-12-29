import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, reg, theme, ts, util


def run(df, p):
    mk, fs, a, py = p["market"], reg.names(p, "assets", "share or fund"), util.alpha_of(p), float(p.get("per_year", 252))
    rf = float(p.get("rf", 0) or 0)
    if len(fs) > 50:
        raise AnalysisError("too_many", "Please choose at most 50 shares or funds.")
    res = Result("Capital asset pricing model")
    d, clock = ts.series(df, p, res, [mk, *fs], 12)
    R, _ = ts.returns(d, p.get("kind", "price"), res)
    E = R - rf / 100 / py
    x, n = E[mk].to_numpy(), len(E)
    if x.std() == 0 or (R[fs].std() == 0).any():
        raise AnalysisError("constant", "A column has the same return at every time point.")
    q = stats.t.ppf(1 - a / 2, n - 2)
    sx = ((x - x.mean()) ** 2).sum()
    rows, perf = [], []
    for c in [mk, *fs]:
        y = E[c].to_numpy()
        S = y.mean() / y.std(ddof=1)
        w = np.cumprod(1 + R[c])
        path = np.r_[1, w]
        year = path[-1] ** (py / n) - 1 if path[-1] > 0 else np.nan
        b = ((x - x.mean()) * y).sum() / sx
        al = y.mean() - b * x.mean()
        perf.append({"Name": c, "Return per year %": 100 * year, "Mean return per year %": 100 * R[c].mean() * py, "Volatility per year %": 100 * R[c].std() * np.sqrt(py), "Sharpe ratio": S * np.sqrt(py), "SE of Sharpe": np.sqrt((1 + S * S / 2) / n * py), "Treynor ratio %": 100 * y.mean() * py / b if abs(b) > 1e-9 else np.nan, "Largest fall %": 100 * (path / np.maximum.accumulate(path) - 1).min()})
        if c == mk:
            continue
        e = y - al - b * x
        s2 = (e ** 2).sum() / (n - 2)
        if s2 <= 1e-16 * y.var():
            raise AnalysisError("no_variation", f"'{c}' follows the market exactly.")
        sb, sa = np.sqrt(s2 / sx), np.sqrt(s2 * (1 / n + x.mean() ** 2 / sx))
        rows.append({"Name": c, "Beta": b, "SE": sb, "CI low": b - q * sb, "CI high": b + q * sb, "p (beta = 1)": 2 * stats.t.sf(abs((b - 1) / sb), n - 2), "Alpha per year %": 100 * al * py, "SE of alpha": 100 * sa * py, "p (alpha = 0)": 2 * stats.t.sf(abs(al / sa), n - 2), "R squared": 1 - (e ** 2).sum() / ((y - y.mean()) ** 2).sum()})
    t, g = pd.DataFrame(rows), pd.DataFrame(perf)
    top = g.iloc[1:].iloc[int(np.argmax(g["Sharpe ratio"][1:]))]
    f = t.iloc[0]
    res.num(first=f["Name"], market=mk, n=n, beta=f["Beta"], low=f["CI low"], high=f["CI high"], alpha_year=f["Alpha per year %"], alpha_p=f["p (alpha = 0)"], r2=f["R squared"], sharpe_first=g["Sharpe ratio"][1], best=top["Name"], sharpe=top["Sharpe ratio"], rf=rf, per_year=py, conf=100 * (1 - a))
    res.flag(alpha=f["p (alpha = 0)"] < a)
    res.table("Beta and alpha", t)
    res.table("Return and risk", g)
    res.note("The scaling to a year assumes that returns of different periods are unrelated.")
    if n / py < 2:
        res.note("The data cover less than two years, so yearly returns, alpha and Sharpe ratios are very uncertain.")
    fig = reg.scatter(100 * x, 100 * E[f["Name"]], f"Excess return of {mk}, %", f"Excess return of {f['Name']}, %")
    ends = 100 * np.array([x.min(), x.max()])
    fig.axes[0].plot(ends, f["Alpha per year %"] / py + f["Beta"] * ends, color=theme.COLORS[1])
    res.figure("line", "Return against the market", fig)
    res.figure("beta", "Beta", reg.forest(list(t["Name"]), t["Beta"], t["CI low"], t["CI high"], f"Beta ({100 * (1 - a):g}% CI)", 1.0))
    return res
