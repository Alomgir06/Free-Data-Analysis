import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, theme


def run(df, p):
    c, m = p["value"], p.get("method", "log10")
    names = {"log10": "Log10", "ln": "Natural log", "sqrt": "Square-root", "zscore": "Z-score", "minmax": "Min-max", "boxcox": "Box-Cox"}
    res = Result(f"{names[m]} transformation")
    s = data.complete(df, [c], res, [c])[c].astype(float)
    x, lam = s.to_numpy(), None
    if len(x) < 3 or np.std(x) == 0:
        raise AnalysisError("no_variation", "At least three values that are not all the same are needed.")
    if m in ("log10", "ln", "boxcox") and x.min() <= 0:
        raise AnalysisError("not_positive", "This transformation needs every value to be above zero. No constant was added for you, because that choice changes the result.")
    if m == "sqrt" and x.min() < 0:
        raise AnalysisError("negative", "A square root needs values of zero or more.")
    if m == "boxcox":
        y, lam = stats.boxcox(x)
    else:
        y = {"log10": lambda: np.log10(x), "ln": lambda: np.log(x), "sqrt": lambda: np.sqrt(x),
             "zscore": lambda: (x - x.mean()) / x.std(ddof=1), "minmax": lambda: (x - x.min()) / np.ptp(x)}[m]()
    big = len(x) > 5000
    b, a = (None, None) if big else (stats.shapiro(x), stats.shapiro(y))
    res.num(value=c, method=names[m], n=len(x), lam=lam, skew_before=stats.skew(x, bias=False), skew_after=stats.skew(y, bias=False),
            p_before=b and b.pvalue, p_after=a and a.pvalue)
    res.flag(boxcox=m == "boxcox", linear=m in ("zscore", "minmax"))
    res.table("Before and after", pd.DataFrame([{"Data": k, "Mean": v.mean(), "SD": v.std(ddof=1), "Skewness": stats.skew(v, bias=False),
              "Shapiro-Wilk W": w and w.statistic, "Shapiro-Wilk p": w and w.pvalue} for k, v, w in (("Original", x, b), ("Transformed", y, a))]))
    res.table("Transformed values", pd.DataFrame({"Data row": s.index + 1, c: x, f"{names[m]} {c}": y}))
    fig, ax = theme.new(6.2, 3, ncols=2)
    for q, v, t in zip(ax, (x, y), ("Original", names[m])):
        q.hist(v, bins="auto", color=theme.COLORS[0], alpha=0.75, edgecolor="white")
        q.set_title(t)
        q.set_ylabel("Count")
    res.figure("hist", "Distribution before and after", fig)
    return res
