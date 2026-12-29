from itertools import permutations
import numpy as np
from scipy import stats
from rda import Result, AnalysisError, data, reg, util


def spearman(x, y):
    n, rx, ry = len(x), stats.rankdata(x), stats.rankdata(y)
    r = np.corrcoef(rx, ry)[0, 1]
    if n <= 9 and len(set(x)) == n and len(set(y)) == n:
        s = np.array(list(permutations(range(1, n + 1)))) @ rx
        far = abs(s - rx.sum() ** 2 / n) >= abs(rx @ ry - rx.sum() ** 2 / n) - 1e-9
        return r, far.mean(), "the exact permutation distribution"
    t = abs(r) * np.sqrt((n - 2) / max(1 - r * r, 1e-300))
    return r, 2 * stats.t.sf(t, n - 2), "the t approximation"


def run(df, p):
    kendall = p.get("method") == "kendall"
    res = Result("Kendall rank correlation (tau-b), two-sided" if kendall else "Spearman rank correlation, two-sided")
    x, y, a = p["x"], p["y"], util.alpha_of(p)
    d = data.complete(df, [x, y], res, [x, y]).astype(float)
    n = len(d)
    if n < 4:
        raise AnalysisError("too_few_rows", "At least four complete rows are needed.")
    if d[x].nunique() < 2 or d[y].nunique() < 2:
        raise AnalysisError("constant", "One of the columns has the same value in every row.")
    ties = d[x].nunique() < n or d[y].nunique() < n
    if kendall:
        exact = not ties and n < 50
        r, pv = stats.kendalltau(d[x], d[y], method="exact" if exact else "asymptotic")
        how = "the exact distribution" if exact else "the normal approximation" + (" with a correction for ties" if ties else "")
    else:
        r, pv, how = spearman(d[x].to_numpy(), d[y].to_numpy())
    symbol, name = ("tau", "Kendall's tau-b") if kendall else ("rho", "Spearman's rho")
    res.num(x=x, y=y, r=r, p=pv, n=n, symbol=symbol, method_name=name, how=how, direction="positive" if r > 0 else "negative")
    res.flag(significant=pv < a, ties=ties)
    res.table(name, util.one_row(**{"n": n, symbol: r, "p": pv}))
    if ties:
        res.note("Some values are equal, so they share an average rank and the p value is an approximation.")
    res.figure("scatter", "Scatter plot", reg.scatter(d[x], d[y], x, y))
    return res
