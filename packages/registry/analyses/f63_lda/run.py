import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, multi, theme, util


def run(df, p):
    gr, a = p["group"], util.alpha_of(p)
    res = Result("Linear discriminant analysis")
    if not gr:
        raise AnalysisError("column", "Please choose a column for every required field.")
    d, cs, X = multi.table(df, p, res, [gr])
    y, names = multi.classes(d[gr], gr)
    (n, k), g = X.shape, len(names)
    if n - g <= k:
        raise AnalysisError("too_few_rows", f"With {k} measurements and {g} groups, more than {k + g} rows are needed; there are {n}.")
    share = np.bincount(y) / n
    m = multi.LDA(X, y, share)
    r = m.scaling.shape[1]
    lds = [f"LD{i + 1}" for i in range(r)]
    # Wilks' lambda with Rao's F
    root = m.roots * (g - 1) / (n - g)
    wilks = float(np.prod(1 / (1 + root)))
    q = g - 1
    t = np.sqrt((k * k * q * q - 4) / (k * k + q * q - 5)) if k * k + q * q > 5 else 1.0
    df1, df2 = k * q, t * (n - 1 - (k + g) / 2) - (k * q - 2) / 2
    F = (1 - wilks ** (1 / t)) / wilks ** (1 / t) * df2 / df1
    pv = stats.f.sf(F, df1, df2)
    now = m.posterior(X).argmax(1)
    f = np.arange(n) if n <= 1500 else multi.folds(y, 10, 1)
    out = np.empty(n, int)
    for i in np.unique(f):
        rest = f != i
        out[~rest] = multi.LDA(X[rest], y[rest], share).posterior(X[~rest]).argmax(1)
    M, o, each = multi.judge(y, out, names, a)
    res.num(group=gr, n=n, k=k, p=pv, F=F, df1=df1, df2=df2, wilks=wilks, ld1=100 * m.roots[0] / m.roots.sum(), resub=100 * (now == y).mean(), cv=o["accuracy"], base=o["base"], cv_name="leave-one-out cross-validation" if n <= 1500 else "10-fold cross-validation")
    res.flag(significant=pv < a, poor=o["acc_low"] <= o["base"])
    res.table("Group means", pd.DataFrame(m.means, columns=cs).assign(**{gr: names, "Rows": np.bincount(y)})[[gr, "Rows", *cs]])
    res.table("Discriminant functions", pd.DataFrame({"Function": lds, "Separation %": 100 * m.roots / m.roots.sum(), "Canonical correlation": np.sqrt(root / (1 + root))}))
    res.table("Coefficients", pd.DataFrame(m.scaling, columns=lds).assign(Variable=cs)[["Variable", *lds]])
    sd = np.sqrt(np.diag(m.W))
    res.table("Coefficients per within-group SD", pd.DataFrame(m.scaling * sd[:, None], columns=lds).assign(Variable=cs)[["Variable", *lds]])
    res.table("Wilks' test", util.one_row(**{"Wilks' lambda": wilks, "F": F, "df1": df1, "df2": df2, "p": pv}))
    res.table("Cross-validated classification (rows: true group, columns: predicted)", pd.DataFrame(M, columns=names).assign(**{gr: names})[[gr, *names]])
    res.table("Each group", each)
    res.note("The method assumes that the measurements are roughly normal and spread alike in every group. If the groups were formed from these same measurements, the test means nothing.")
    if np.bincount(y).min() < 5 * k:
        res.note("Some groups are small for this many measurements (fewer than five rows each), so the coefficients are unstable.")
    S = (X - m.centre) @ m.scaling
    if r > 1:
        fig = multi.cloud(S[:, :2], y, names, *(f"LD{i + 1} ({100 * m.roots[i] / m.roots.sum():.1f}% of separation)" for i in (0, 1)), gr)
    else:
        fig = theme.group_plot({c: S[y == i, 0] for i, c in enumerate(names)}, "Discriminant score (LD1)", gr, "box")
    res.figure("scores", "Discriminant scores", fig)
    return res
