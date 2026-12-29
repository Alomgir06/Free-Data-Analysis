import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, theme, util


def run(df, p):
    res = Result("Shapiro-Wilk normality test")
    a, by = util.alpha_of(p), p.get("group")
    g = data.groups(df, p["value"], by, res, at_least=1, min_n=3) if by else {
        p["value"]: data.complete(df, [p["value"]], res, [p["value"]])[p["value"]].astype(float).to_numpy()}
    rows = []
    for i, (k, x) in enumerate(g.items()):
        if len(x) < 3 or np.ptp(x) == 0:
            raise AnalysisError("no_variation", f"'{k}' needs at least three values that are not all the same.")
        if len(x) > 5000:
            raise AnalysisError("too_large", "Shapiro-Wilk is only reliable up to 5000 values per group. Judge the Q-Q plot instead.")
        w = stats.shapiro(x)
        rows.append({"Group": k, "n": len(x), "W": w.statistic, "p": w.pvalue})
        fig, ax = theme.new(3.6)
        (q, o), (sl, ic, _) = stats.probplot(x)
        ax.scatter(q, o, s=16, color=theme.COLORS[0])
        ax.plot(q, sl * q + ic, color="black", lw=1)
        ax.set_xlabel("Theoretical normal quantiles")
        ax.set_ylabel("Observed values")
        ax.set_title(k)
        res.figure(f"qq{i + 1}", f"Normal Q-Q plot: {k}", fig)
    t = pd.DataFrame(rows)
    worst = t.loc[t["p"].idxmin()]
    res.num(value=p["value"], k=len(g), W=worst["W"], p=worst["p"], worst=worst["Group"], n_rejected=int((t["p"] < a).sum()), alpha=a)
    res.flag(significant=worst["p"] < a, grouped=bool(by))
    res.table("Shapiro-Wilk test", t)
    res.note("With few values this test rarely detects non-normality; with many it flags trivial departures. Read it together with the Q-Q plot.")
    return res
