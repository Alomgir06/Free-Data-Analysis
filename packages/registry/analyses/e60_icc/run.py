import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, reg, theme, util


def run(df, p):
    cs, a = reg.names(p, "raters", "rater", 2), util.alpha_of(p)
    want = f"ICC({p.get('model', '2')},{'1' if p.get('unit', 'single') == 'single' else 'k'})"
    res = Result("Intraclass correlation coefficient")
    X = data.complete(df, cs, res, cs).to_numpy(float)
    n, k = X.shape
    if n < 3:
        raise AnalysisError("too_few_rows", "At least three complete subjects are needed.")
    g = X.mean()
    ssr, ssc, sst = k * ((X.mean(1) - g) ** 2).sum(), n * ((X.mean(0) - g) ** 2).sum(), ((X - g) ** 2).sum()
    R, C, W, E = ssr / (n - 1), ssc / (k - 1), (sst - ssr) / (n * (k - 1)), (sst - ssr - ssc) / ((n - 1) * (k - 1))
    if ssr <= 1e-12 * max(sst, 1e-300) or E <= 1e-12 * R:
        raise AnalysisError("no_variation", "Either the subjects do not differ or the raters agree perfectly, so the ICC cannot be calculated with an interval.")
    q = lambda d1, d2: stats.f.ppf(1 - a / 2, d1, d2)
    F1, F3, d1, dw, de = R / W, R / E, n - 1, n * (k - 1), (n - 1) * (k - 1)
    l1, u1 = F1 / q(d1, dw), F1 * q(dw, d1)
    l3, u3 = F3 / q(d1, de), F3 * q(de, d1)
    r2 = (R - E) / (R + (k - 1) * E + k * (C - E) / n)
    A, B = k * r2 / (n * (1 - r2)), 1 + k * r2 * (n - 1) / (n * (1 - r2))
    v = (A * C + B * E) ** 2 / ((A * C) ** 2 / (k - 1) + (B * E) ** 2 / de)
    fl, fu, m = q(d1, v), q(v, d1), k * C + (k * n - k - n) * E
    lo2, hi2 = n * (R - fl * E) / (fl * m + n * R), n * (fu * R - E) / (m + n * fu * R)
    up = lambda r: r * k / (1 + r * (k - 1))
    one = lambda f: (f - 1) / (f + k - 1)
    f1, f3 = (F1, d1, dw, stats.f.sf(F1, d1, dw)), (F3, d1, de, stats.f.sf(F3, d1, de))
    rows = [("ICC(1,1)", "One-way, one rater", one(F1), one(l1), one(u1), *f1), ("ICC(2,1)", "Absolute agreement, one rater", r2, lo2, hi2, *f3), ("ICC(3,1)", "Consistency, one rater", one(F3), one(l3), one(u3), *f3),
            ("ICC(1,k)", "One-way, mean of raters", 1 - 1 / F1, 1 - 1 / l1, 1 - 1 / u1, *f1), ("ICC(2,k)", "Absolute agreement, mean of raters", up(r2), up(lo2), up(hi2), *f3), ("ICC(3,k)", "Consistency, mean of raters", 1 - 1 / F3, 1 - 1 / l3, 1 - 1 / u3, *f3)]
    t = pd.DataFrame(rows, columns=["Type", "Meaning", "ICC", "CI low", "CI high", "F", "df1", "df2", "p"])
    r = t[t["Type"] == want].iloc[0]
    res.num(name=want, icc=r["ICC"], ci_low=r["CI low"], ci_high=r["CI high"], F=r["F"], df1=r["df1"], df2=r["df2"], p=r["p"], n=n, k=k, conf=100 * (1 - a))
    res.table("All six types", t)
    res.table("Mean squares", pd.DataFrame({"Source": ["Subjects", "Raters", "Residual", "Within subjects"], "df": [d1, k - 1, de, dw], "MS": [R, C, E, W]}))
    res.table("Mean of each rater", pd.DataFrame({"Rater": cs, "Mean": X.mean(0), "SD": X.std(0, ddof=1)}))
    res.note("Choose the type from the design before looking at the numbers, and name it in your paper. Picking the largest of the six is misleading.")
    fig, ax = theme.new(5)
    order = np.argsort(X.mean(1), kind="stable")
    for j, c in enumerate(cs[:7]):
        ax.scatter(np.arange(1, n + 1), X[order, j], s=16, color=theme.COLORS[j], linewidths=0, alpha=0.8, label=c)
    if k > 7:
        res.note("Only the first seven raters are drawn; all were used in the calculation.")
    ax.set_xlabel("Subjects, ordered by their mean rating")
    ax.set_ylabel("Rating")
    ax.legend(loc="center left", bbox_to_anchor=(1, 0.5))
    res.figure("ratings", "Ratings of every subject", fig)
    return res
