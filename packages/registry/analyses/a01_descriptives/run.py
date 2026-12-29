import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, data, theme, util


def run(df, p):
    res = Result("Descriptive statistics")
    a, rows, shown = util.alpha_of(p), [], {}
    by = p.get("group")
    if by:
        data.need(df, by)
    for c in p["values"]:
        s = data.numeric(df, c)
        parts = {"All": s} if not by else {str(k): v for k, v in s.groupby(df[by], sort=True)}
        for k, v in parts.items():
            x = v.dropna().to_numpy()
            n = len(x)
            sd = x.std(ddof=1) if n > 1 else np.nan
            h = stats.t.ppf(1 - a / 2, n - 1) * sd / n ** 0.5 if n > 1 else np.nan
            vary = n > 3 and sd > 0
            rows.append({"Variable": c, "Group": k, "n": n, "Missing": int(v.isna().sum()),
                         "Mean": x.mean() if n else None, "SD": sd, "SEM": sd / n ** 0.5 if n else None,
                         "CI low": x.mean() - h if n else None, "CI high": x.mean() + h if n else None,
                         "Median": np.median(x) if n else None, "Q1": np.percentile(x, 25) if n else None,
                         "Q3": np.percentile(x, 75) if n else None, "Min": x.min() if n else None, "Max": x.max() if n else None,
                         "Skewness": stats.skew(x, bias=False) if vary else None,
                         "Excess kurtosis": stats.kurtosis(x, bias=False) if vary else None})
            if n > 1:
                shown[c if not by else f"{c}: {k}"] = x
    res.step("Missing values were left out separately for each variable.")
    t = pd.DataFrame(rows)
    f = rows[0]
    res.num(n_variables=len(p["values"]), conf=100 * (1 - a), name=f["Variable"] + ("" if not by else f" ({f['Group']})"),
            n=f["n"], mean=f["Mean"], sd=f["SD"], median=f["Median"], q1=f["Q1"], q3=f["Q3"], ci_low=f["CI low"], ci_high=f["CI high"])
    res.table("Descriptive statistics", t if by else t.drop(columns="Group"))
    for i, (k, x) in enumerate(list(shown.items())[:8]):
        fig, ax = theme.new()
        ax.hist(x, bins="auto", color=theme.COLORS[0], alpha=0.75, edgecolor="white")
        ax.set_xlabel(k)
        ax.set_ylabel("Count")
        res.figure(f"hist{i + 1}", f"Distribution of {k}", fig)
    return res
