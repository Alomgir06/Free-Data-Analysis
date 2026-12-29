import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, theme, util


def run(df, p):
    res = Result("Outlier detection: 1.5 x IQR rule and two-sided Grubbs' test")
    c, a = p["value"], util.alpha_of(p)
    s = data.complete(df, [c], res, [c])[c].astype(float)
    x, n = s.to_numpy(), len(s)
    if n < 3 or np.std(x) == 0:
        raise AnalysisError("no_variation", "At least three values that are not all the same are needed.")
    q1, q3 = np.percentile(x, [25, 75])
    lo, hi = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
    dev = np.abs(x - x.mean()) / x.std(ddof=1)
    i = int(dev.argmax())
    G = dev[i]
    t2 = n * (n - 2) * G**2 / ((n - 1) ** 2 - n * G**2) if (n - 1) ** 2 > n * G**2 else np.inf
    pv = min(1.0, 2 * n * stats.t.sf(np.sqrt(t2), n - 2))
    tc = stats.t.ppf(1 - a / (2 * n), n - 2)
    crit = (n - 1) / n**0.5 * np.sqrt(tc**2 / (n - 2 + tc**2))
    out = s[(s < lo) | (s > hi)]
    res.num(value=c, n=n, n_iqr=len(out), low_fence=lo, high_fence=hi, G=G, p=pv, G_crit=crit, suspect=x[i], suspect_row=int(s.index[i]) + 1)
    res.flag(significant=pv < a, any_iqr=len(out) > 0)
    res.table("Values outside the 1.5 x IQR fences", pd.DataFrame({"Data row": out.index + 1, "Value": out.to_numpy()}))
    res.table("Grubbs' test for the most extreme value", util.one_row(**{"Data row": int(s.index[i]) + 1, "Value": x[i], "G": G,
              "Critical G": crit, "p": pv}))
    res.note("Nothing was removed. A value should be excluded only for a documented reason, such as a recording error, and the exclusion reported.")
    res.note("Grubbs' test assumes the remaining values are normally distributed.")
    fig, ax = theme.new(3)
    ax.boxplot(x, positions=[0], widths=0.5, whis=1.5, showfliers=False, medianprops={"color": "black"})
    bad = (x < lo) | (x > hi)
    jit = np.random.default_rng(0).uniform(-0.12, 0.12, n)
    ax.scatter(jit[~bad], x[~bad], s=14, color=theme.COLORS[0], zorder=3)
    ax.scatter(jit[bad], x[bad], s=26, color=theme.COLORS[1], marker="D", zorder=3)
    ax.set_xticks([])
    ax.set_ylabel(c)
    res.figure("box", "Values with flagged points as diamonds", fig)
    return res
