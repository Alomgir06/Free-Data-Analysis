import numpy as np
import pandas as pd
from statsmodels.tsa.seasonal import seasonal_decompose
from rda import Result, AnalysisError, theme, ts


def run(df, p):
    y, how = p["value"], p.get("method", "stl")
    name = {"stl": "STL", "additive": "classical additive", "multiplicative": "classical multiplicative"}[how]
    res = Result(f"Time-series decomposition, {name}")
    d, clock = ts.series(df, p, res, [y])
    v, m = d[y].to_numpy(), ts.period(p, clock, res)
    n = len(v)
    if m < 2 or n < 2 * m:
        raise AnalysisError("period", f"A season needs at least 2 points and the series at least two full seasons; with {m} points per season that is {2 * max(m, 2)} time points, and there are {n}.")
    if how == "multiplicative" and (v <= 0).any():
        raise AnalysisError("not_positive", "The multiplicative method needs values above zero. Please choose another method.")
    if how == "stl":
        parts = ts.stl(v, m)
        res.step("STL settings: seasonal window 13, degree 0, no robustness steps.")
    else:
        r = seasonal_decompose(v, model=how, period=m)
        parts = r.trend, r.seasonal, r.resid
        res.note(f"The classical trend is a centred average, so it is empty for the first and last {m // 2} points.")
    T, Se, R = (np.asarray(x, float) for x in parts)
    ok = ~np.isnan(T)
    lt, ls, lr = (np.log(x[ok]) for x in (T, Se, R)) if how == "multiplicative" else (T[ok], Se[ok], R[ok])
    strong = lambda c: max(0.0, 1 - lr.var() / (c + lr).var()) if (c + lr).var() > 0 else 0.0
    first = clock.when[0]
    if clock.dated and m == 12:
        pos = np.array([w.month - 1 for w in clock.when])
        names = "January February March April May June July August September October November December".split()
    elif clock.dated and m == 4 and 85 < clock.days < 95:
        pos, names = np.array([w.quarter - 1 for w in clock.when]), [f"Quarter {i}" for i in range(1, 5)]
    else:
        pos, names = np.arange(n) % m, [f"Point {i}" for i in range(1, m + 1)]
    pat = np.array([Se[pos == i].mean() for i in range(m)])
    adj = v / Se if how == "multiplicative" else v - Se
    res.num(value=y, n=n, period=m, method_name=name, first=T[ok][0], last=T[ok][-1], peak=names[int(pat.argmax())], low=names[int(pat.argmin())], ft=strong(lt), fs=strong(ls))
    res.flag(weak=strong(ls) < 0.3)
    word = "Factor" if how == "multiplicative" else "Effect"
    res.table("Seasonal pattern", pd.DataFrame({"Season": names, f"{word} (mean over the years)": pat}))
    res.table("Components", pd.DataFrame({"Time": clock.labels, y: v, "Trend": T, "Seasonal": Se, "Remainder": R, "Seasonally adjusted": adj}))
    fig, axs = theme.new(6, 6, nrows=4, sharex=True)
    for ax, x, k in zip(axs, (v, T, Se, R), (y, "Trend", "Seasonal", "Remainder")):
        if k == "Remainder":
            ax.axhline(1 if how == "multiplicative" else 0, color="black", linewidth=0.6)
            ax.scatter(clock.x, x, s=6, color=theme.COLORS[0], linewidths=0)
        else:
            ax.plot(clock.x, x, color=theme.COLORS[0], linewidth=1.2)
        ax.set_ylabel(k)
    clock.ticks(axs[-1])
    res.figure("components", "Components", fig)
    fig, ax = theme.new(5)
    base = 1 if how == "multiplicative" else 0
    ax.bar(range(1, m + 1), pat - base, bottom=base, color=theme.COLORS[0], alpha=0.6)
    ax.axhline(base, color="black", linewidth=0.8)
    if m <= 12:
        ax.set_xticks(range(1, m + 1), [k[:3] if m == 12 and clock.dated else k.replace("Quarter ", "Q").replace("Point ", "") for k in names])
    ax.set_xlabel("Season")
    ax.set_ylabel(f"Seasonal {word.lower()}")
    res.figure("pattern", "Seasonal pattern", fig)
    return res
