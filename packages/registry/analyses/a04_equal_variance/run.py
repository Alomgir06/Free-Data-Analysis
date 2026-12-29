import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, theme, util


def run(df, p):
    res = Result("Brown-Forsythe and Levene tests of equal variance")
    g = data.groups(df, p["value"], p["group"], res)
    v = list(g.values())
    if all(np.std(x) == 0 for x in v):
        raise AnalysisError("no_variation", "No group has any variation.")
    k, n = len(v), sum(map(len, v))
    bf, lv = stats.levene(*v, center="median"), stats.levene(*v, center="mean")
    rows = [{"Test": "Brown-Forsythe (median)", "Statistic": bf.statistic, "df1": k - 1, "df2": n - k, "p": bf.pvalue},
            {"Test": "Levene (mean)", "Statistic": lv.statistic, "df1": k - 1, "df2": n - k, "p": lv.pvalue}]
    if all(np.std(x) > 0 for x in v):
        b = stats.bartlett(*v)
        rows.append({"Test": "Bartlett (assumes normality)", "Statistic": b.statistic, "df1": k - 1, "df2": None, "p": b.pvalue})
    res.num(k=k, n=n, F=bf.statistic, df1=k - 1, df2=n - k, p=bf.pvalue, levene_F=lv.statistic, levene_p=lv.pvalue,
            bartlett_p=rows[2]["p"] if len(rows) > 2 else None)
    res.flag(significant=bf.pvalue < util.alpha_of(p))
    res.table("Descriptive statistics", util.summary(g))
    res.table("Equal-variance tests", pd.DataFrame(rows))
    res.figure("groups", "Spread by group", theme.group_plot(g, p["value"], p["group"], "box"))
    return res
