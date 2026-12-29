"""Shared parts of the time-series, finance and dated-record analyses."""
import re
import numpy as np
import pandas as pd
from . import data, theme
from .result import AnalysisError


def dates(s, col, res):
    """Dates from a text or date column, or None when it does not hold dates."""
    if pd.api.types.is_datetime64_any_dtype(s):
        return pd.DatetimeIndex(s)
    if pd.api.types.is_numeric_dtype(s):
        return None
    t = s.astype(str).str.strip()
    q = t.str.extract(r"^(\d{4})\s*[-:/ ]?\s*[Qq]([1-4])$")
    if q.notna().all(axis=None):
        return pd.DatetimeIndex(pd.to_datetime(q[0] + "-" + (q[1].astype(int) * 3 - 2).astype(str) + "-01"))
    m = t.str.extract(r"^(\d{4})[-/:M ]?(\d{1,2})$")
    if m.notna().all(axis=None) and m[1].astype(int).between(1, 12).all():
        return pd.DatetimeIndex(pd.to_datetime(m[0] + "-" + m[1] + "-01"))
    try:
        d = t.str.extract(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})$")
        if d.notna().all(axis=None):
            a, b = d[0].astype(int), d[1].astype(int)
            month_first = (b > 12).any() and not (a > 12).any()
            res.step(f"Read the dates in '{col}' as {'month/day/year' if month_first else 'day/month/year'}.")
            return pd.DatetimeIndex(pd.to_datetime(d[2] + "-" + (d[0] + "-" + d[1] if month_first else d[1] + "-" + d[0])))
        return pd.DatetimeIndex(pd.to_datetime(t, format="mixed"))
    except (ValueError, TypeError):
        return None


class Clock:
    """The time points of a series: dates, numbers, or only an order."""

    def __init__(self, when, dated):
        self.when, self.dated, self.n = when, dated, len(when)
        self.days = float(np.median(np.diff(when.to_numpy()) / np.timedelta64(1, "D"))) if dated and len(when) > 1 else None

    @property
    def x(self):
        return ((self.when - pd.Timestamp("1970-01-01")) / pd.Timedelta(days=1)).to_numpy(float) if self.dated else np.asarray(self.when, float)

    @property
    def labels(self):
        if not self.dated:
            return [f"{v:g}" for v in self.when]
        if self.days and 85 < self.days < 95:
            return [f"{v.year} Q{v.quarter}" for v in self.when]
        return list(self.when.strftime("%Y" if self.days and self.days > 300 else "%Y-%m" if self.days and self.days > 27 else "%Y-%m-%d"))

    def season(self):
        """Usual number of points in a year or week for dated series."""
        d = self.days
        return None if not d else 12 if 27 < d < 32 else 4 if 85 < d < 95 else 52 if 6.5 < d < 7.5 else 7 if d == 1 and (self.when.dayofweek > 4).any() else 5 if d == 1 else None

    def ahead(self, h):
        """The next h time points."""
        d = self.days
        if not self.dated:
            step = float(np.median(np.diff(self.when))) if self.n > 1 else 1.0
            return Clock(np.asarray(self.when, float)[-1] + step * np.arange(1, h + 1), False)
        last = self.when[-1]
        if d > 27:
            gap = max(1, round(d / 30.44))
            out = pd.DatetimeIndex([last + pd.DateOffset(months=gap * i) for i in range(1, h + 1)])
        elif self.season() == 5:
            out = pd.bdate_range(last, periods=h + 1)[1:] if last.dayofweek < 5 else pd.bdate_range(last, periods=h)
        else:
            out = pd.DatetimeIndex([last + pd.Timedelta(days=d * i) for i in range(1, h + 1)])
        c = Clock(out, True)
        c.days = d
        return c

    def part(self, a, b=None):
        c = Clock(self.when[a:b], self.dated)
        c.days = self.days
        return c

    def ticks(self, ax, more=None):
        """Dates as names under the axis, so that they can be edited like any other name."""
        if not self.dated:
            return
        w = self.when if more is None else self.when.append(more.when)
        years = (w[-1] - w[0]).days / 365.25
        if years > 4:
            gap = next(g for g in (1, 2, 5, 10, 20, 50, 100) if years / g <= 8)
            at = [pd.Timestamp(y, 1, 1) for y in range(w[0].year, w[-1].year + 1) if y % gap == 0 and pd.Timestamp(y, 1, 1) >= w[0]]
            names = [str(v.year) for v in at]
        else:
            at = [w[i] for i in np.unique(np.linspace(0, len(w) - 1, min(6, len(w))).astype(int))]
            names = [v.strftime("%b %Y" if self.days and self.days > 27 else "%d %b %Y") for v in at]
        ax.set_xticks([(v - pd.Timestamp("1970-01-01")).days for v in at], names, rotation=30 if len(names[0]) > 4 else 0, ha="right" if len(names[0]) > 4 else "center")


TIME = "time"


def order(df, p, res, need=False):
    """The rows in time order, with their clock."""
    c = p.get(TIME) or None
    if not c:
        if need:
            raise AnalysisError("column", "Please choose the column that holds the date or time.")
        res.step("No time column was chosen, so the rows were taken in the order of the file, with equal steps.")
        return df, None
    data.need(df, c)
    d = df[df[c].notna()]
    if len(d) < len(df):
        res.step(f"Excluded {len(df) - len(d)} of {len(df)} rows without a time.")
    if len(d) == 0:
        raise AnalysisError("time", f"'{c}' is empty.")
    w = dates(d[c], c, res)
    if w is None and not pd.api.types.is_numeric_dtype(d[c]):
        res.step(f"'{c}' could not be read as dates, so the rows were taken in the order of the file, with equal steps.")
        return d, None
    v = pd.Series(w if w is not None else d[c].astype(float), index=d.index)
    o = v.sort_values(kind="stable")
    if not (o.index == d.index).all():
        res.step(f"Sorted the rows by '{c}'.")
    return d.loc[o.index], (pd.DatetimeIndex(o) if w is not None else o.to_numpy(float))


def series(df, p, res, cols, least=12, need=False, most=5000):
    """Complete, equally spaced numeric series in time order, with their clock."""
    if len(set([*cols, p.get(TIME)])) != len(cols) + 1:
        raise AnalysisError("same_column", "Please choose a different column for each field.")
    for c in cols:
        data.numeric(df, c)
    d, w = order(df, p, res, need)
    ok = d[cols].notna().all(axis=1).to_numpy()
    if not ok.any():
        raise AnalysisError("too_few_rows", "No row has a value in every chosen column.")
    a, b = int(np.argmax(ok)), len(ok) - int(np.argmax(ok[::-1]))
    if not ok[a:b].all():
        raise AnalysisError("gaps", f"Points with a missing value inside the series: {int((~ok[a:b]).sum())}. A time series needs a value at every point: fill them in the data check step, or use a shorter stretch.")
    if b - a < len(ok):
        res.step(f"Used {b - a} time points; {len(ok) - (b - a)} at the start or end had a missing value.")
    else:
        res.step(f"All {len(ok)} time points were complete.")
    d = d.iloc[a:b]
    clock = Clock(np.arange(1, b - a + 1.0) if w is None else w[a:b], isinstance(w, pd.DatetimeIndex))
    if len(d) < least:
        raise AnalysisError("too_few_rows", f"At least {least} time points are needed; there are {len(d)}.")
    if len(d) > most:
        raise AnalysisError("too_many_rows", f"This analysis can take at most {most} time points in a browser; there are {len(d)}.")
    step = np.diff(clock.x)
    if (step == 0).any():
        raise AnalysisError("same_time", f"Several rows have the same time in '{p.get(TIME)}'. This analysis needs one row per time point; for several firms or places, use one column for each.")
    if step.max() > (1.7 if not clock.dated or clock.days > 5 else 6) * np.median(step):
        res.note("The time points are not equally spaced; some seem to be missing. The analysis treats neighbouring rows as one step apart.")
    flat = [c for c in cols if d[c].nunique() < 2]
    if flat:
        raise AnalysisError("constant", f"'{flat[0]}' has the same value at every time point.")
    return d[cols].astype(float).reset_index(drop=True), clock


def period(p, clock, res):
    v = int(float(p.get("period", 0) or 0))
    if v:
        return v
    v = clock.season()
    if v is None:
        raise AnalysisError("period", "The length of the season could not be read from the dates. Please type it, for example 12 for monthly data with a yearly pattern.")
    res.step(f"Took {v} points per season from the spacing of the dates.")
    return v


def lines(clock, named, ylabel="", xlabel="", size=(5.6, 3.2)):
    fig, ax = theme.new(*size)
    for i, (k, v) in enumerate(named.items()):
        ax.plot(clock.x, v, color=theme.COLORS[i % 8], label=k, linewidth=1.2)
    clock.ticks(ax)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    if len(named) > 1:
        ax.legend()
    return fig


def returns(d, kind, res):
    """Decimal returns from prices, decimals or percentages."""
    if kind == "price":
        if (d <= 0).any(axis=None):
            raise AnalysisError("prices", "Prices must be above zero. If the columns already hold returns, please say so in the settings.")
        res.step("Turned prices into simple returns: price / previous price - 1.")
        return (d / d.shift(1) - 1).iloc[1:].reset_index(drop=True), 1
    if kind == "percent":
        res.step("Divided the percentages by 100.")
        return d / 100, 0
    return d, 0


def _loess(n, q, deg, at=None):
    """Window starts and weights of a local fit at the points 0..n-1 (or `at`), as in the STL program behind R's stl()."""
    x = np.arange(n) if at is None else np.asarray(at)
    k = min(q, n)
    start = np.clip(x - (q + 1) // 2 + 1, 0, n - k)
    j = start[:, None] + np.arange(k)
    r = np.abs(j - x[:, None]).astype(float)
    h = r.max(1) + (max(q - n, 0) // 2)
    h = np.where(h > 0, h, 1.0)[:, None]
    w = np.where(r <= 0.999 * h, np.where(r > 0.001 * h, (1 - np.minimum(r / h, 1) ** 3) ** 3, 1.0), 0.0)
    w /= w.sum(1, keepdims=True)
    if deg:
        a = (w * j).sum(1)
        c = (w * (j - a[:, None]) ** 2).sum(1)
        ok = np.sqrt(c) > 0.001 * (n - 1)
        b = np.where(ok, (x - a) / np.where(ok, c, 1), 0)
        w *= b[:, None] * (j - a[:, None]) + 1
    return j, w


def stl(y, m, window=13, inner=2):
    """Seasonal-trend decomposition by loess (Cleveland 1990): seasonal degree 0, trend degree 1, no robustness steps, no skipping."""
    n = len(y)
    odd = lambda v: int(v) + (int(v) % 2 == 0)
    tj, tw = _loess(n, odd(np.ceil(1.5 * m / (1 - 1.5 / window))), 1)
    lj, lw = _loess(n, odd(m), 1)
    sub = {}
    trend, seasonal = np.zeros(n), np.zeros(n)
    mean = lambda v, k: np.convolve(v, np.ones(k) / k, "valid")
    for _ in range(inner):
        z, cyc = y - trend, np.empty(n + 2 * m)
        for s in range(m):
            v = z[s::m]
            k = len(v)
            if k not in sub:
                sub[k] = _loess(k, window, 0, np.arange(-1, k + 1))
            j, w = sub[k]
            cyc[s::m][:k + 2] = (w * v[j]).sum(1)
        low = mean(mean(mean(cyc, m), m), 3)
        seasonal = cyc[m:m + n] - (lw * low[lj]).sum(1)
        trend = (tw * (y - seasonal)[tj]).sum(1)
    return trend, seasonal, y - trend - seasonal
