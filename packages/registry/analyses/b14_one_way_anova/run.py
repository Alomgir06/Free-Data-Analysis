import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.oneway import anova_oneway
from rda import Result, AnalysisError, data, theme, util


def run(df, p):
    welch = p.get("variant", "classic") == "welch"
    res = Result("Welch's one-way ANOVA" if welch else "One-way ANOVA")
    g = data.groups(df, p["value"], p["group"], res)
    v = list(g.values())
    if any(np.std(x) == 0 for x in v) and (welch or all(np.std(x) == 0 for x in v)):
        raise AnalysisError("no_variation", "A group has no variation, so this test cannot be calculated.")
    allv = np.concatenate(v)
    n, k = len(allv), len(v)
    ssb = sum(len(x) * (x.mean() - allv.mean()) ** 2 for x in v)
    ssw = sum(((x - x.mean()) ** 2).sum() for x in v)
    msw = ssw / (n - k)
    if welch:
        w = anova_oneway(v, use_var="unequal", welch_correction=True)
        F, pv, d1, d2 = w.statistic, w.pvalue, w.df_num, w.df_denom
        tab = pd.DataFrame([{"F": F, "df1": d1, "df2": d2, "p": pv}])
    else:
        d1, d2, F = k - 1, n - k, ssb / (k - 1) / msw
        pv = stats.f.sf(F, d1, d2)
        tab = pd.DataFrame([{"Source": "Between groups", "SS": ssb, "df": d1, "MS": ssb / d1, "F": F, "p": pv},
                            {"Source": "Within groups", "SS": ssw, "df": d2, "MS": msw, "F": None, "p": None}])
    res.num(k=k, n=n, F=F, df1=d1, df2=d2, p=pv, eta2=ssb / (ssb + ssw),
            omega2=max(0, (ssb - (k - 1) * msw) / (ssb + ssw + msw)))
    res.flag(significant=pv < util.alpha_of(p), welch=welch, many=k > 2)
    res.table("Descriptive statistics", util.summary(g))
    res.table(res.test, tab)
    res.figure("groups", "Group means with individual values", theme.group_plot(g, p["value"], p["group"]))
    return res
