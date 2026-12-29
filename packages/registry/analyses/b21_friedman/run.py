import itertools
import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, theme, util


def run(df, p):
    res = Result("Friedman test with Nemenyi post-hoc comparisons")
    cols, a = p["measures"], util.alpha_of(p)
    if len(cols) < 3:
        raise AnalysisError("few_columns", "Choose at least three repeated measurements. For two, use the Wilcoxon signed-rank test.")
    Y = data.complete(df, cols, res, cols).astype(float).to_numpy()
    n, k = Y.shape
    if n < 2 or np.all(np.ptp(Y, axis=1) == 0):
        raise AnalysisError("no_variation", "At least two subjects with differing values are needed.")
    f = stats.friedmanchisquare(*Y.T)
    R = stats.rankdata(Y, axis=1).mean(0)
    rows = []
    for i, j in itertools.combinations(range(k), 2):
        q = abs(R[i] - R[j]) / np.sqrt(k * (k + 1) / (6 * n))
        rows.append({"Comparison": f"{cols[i]} - {cols[j]}", "Mean rank difference": R[i] - R[j], "q": q * 2**0.5,
                     "p (adjusted)": stats.studentized_range.sf(q * 2**0.5, k, np.inf)})
    t = pd.DataFrame(rows)
    res.num(n=n, k=k, chi2=f.statistic, df=k - 1, p=f.pvalue, W=f.statistic / (n * (k - 1)), n_pairs=len(t), n_sig=int((t["p (adjusted)"] < a).sum()))
    res.flag(significant=f.pvalue < a)
    s = util.summary(dict(zip(cols, Y.T)), "Measurement")
    s["Mean rank"] = R
    res.table("Descriptive statistics", s)
    res.table("Friedman test", util.one_row(**{"Chi-square": f.statistic, "df": k - 1, "p": f.pvalue, "Kendall's W": res.numbers["W"]}))
    res.table("Nemenyi comparisons", t)
    fig, ax = theme.new(max(3.6, 0.9 * k + 1.4))
    ax.plot(range(k), Y.T, color="#BBBBBB", lw=0.7)
    ax.boxplot(Y, positions=range(k), widths=0.5, showfliers=False, medianprops={"color": "black"})
    ax.set_xticks(range(k), cols)
    ax.set_ylabel("Value")
    res.figure("profile", "Repeated measurements", fig)
    return res
