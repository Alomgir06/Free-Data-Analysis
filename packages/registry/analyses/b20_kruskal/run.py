import itertools
import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, theme, util


def run(df, p):
    adj = p.get("adjust", "holm")
    res = Result(f"Kruskal-Wallis test with Dunn's post-hoc comparisons ({util.ADJ[adj]})")
    g = data.groups(df, p["value"], p["group"], res, min_n=1)
    v, names = list(g.values()), list(g)
    allv = np.concatenate(v)
    if np.ptp(allv) == 0:
        raise AnalysisError("no_variation", "Every value is the same.")
    h = stats.kruskal(*v)
    n, k = len(allv), len(v)
    r = np.split(stats.rankdata(allv), np.cumsum([len(x) for x in v])[:-1])
    ties = np.unique(allv, return_counts=True)[1]
    s2 = n * (n + 1) / 12 - (ties**3 - ties).sum() / (12 * (n - 1))
    rows = []
    for i, j in itertools.combinations(range(k), 2):
        z = (r[i].mean() - r[j].mean()) / np.sqrt(s2 * (1 / len(v[i]) + 1 / len(v[j])))
        rows.append({"Comparison": f"{names[i]} - {names[j]}", "Mean rank difference": r[i].mean() - r[j].mean(), "Z": z, "p": 2 * stats.norm.sf(abs(z))})
    t = pd.DataFrame(rows)
    t["Adjusted p"] = util.adjust(t["p"], adj)
    a = util.alpha_of(p)
    res.num(k=k, n=n, H=h.statistic, df=k - 1, p=h.pvalue, eps2=h.statistic / (n - 1), n_pairs=len(t), n_sig=int((t["Adjusted p"] < a).sum()), adjust=util.ADJ[adj])
    res.flag(significant=h.pvalue < a, any_pair=(t["Adjusted p"] < a).any())
    res.table("Descriptive statistics", util.summary(g))
    res.table("Kruskal-Wallis test", util.one_row(**{"H": h.statistic, "df": k - 1, "p": h.pvalue, "Epsilon squared": h.statistic / (n - 1)}))
    res.table("Dunn's comparisons", t)
    res.figure("groups", "Distribution by group", theme.group_plot(g, p["value"], p["group"], "box"))
    return res
