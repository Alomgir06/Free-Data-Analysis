"""Least-squares curve fitting shared by the laboratory analyses."""
import numpy as np
import pandas as pd
from scipy import optimize, stats
from . import data, reg, theme
from .result import AnalysisError

NO_FIT = "The curve could not be fitted to these data. Check that the right columns are chosen and that the values cover the whole curve, including both flat ends."


def slopes(f, est, x):
    """How the curve moves with each parameter, by central differences."""
    out = []
    for i, v in enumerate(est):
        h = 6e-6 * (abs(v) or 1.0)
        up, down = np.array(est, float), np.array(est, float)
        up[i] += h
        down[i] -= h
        out.append((f(x, *up) - f(x, *down)) / (up[i] - down[i]))
    return np.column_stack(out)


class Fit:
    """A fitted curve: estimates, standard errors and confidence bands."""

    def __init__(self, f, names, est, x, y):
        self.f, self.names, self.est, self.x, self.y = f, list(names), np.asarray(est, float), x, y
        self.n, self.df = len(y), len(y) - len(est)
        with np.errstate(all="ignore"):
            self.fitted = f(x, *self.est)
            J = slopes(f, self.est, x)
        self.residuals = y - self.fitted
        self.ssr = float((self.residuals ** 2).sum())
        size = np.sqrt((J ** 2).sum(0))
        if not (np.isfinite(J).all() and np.isfinite(self.ssr)) or (size == 0).any() or np.linalg.cond(J / size) > 1e7:
            raise AnalysisError("no_fit", NO_FIT)
        self.s = np.sqrt(self.ssr / self.df)
        self.cov = self.s ** 2 * np.linalg.inv((J / size).T @ (J / size)) / np.outer(size, size)
        self.se = np.sqrt(np.diag(self.cov))
        self.r2 = 1 - self.ssr / ((y - y.mean()) ** 2).sum()
        k = len(est) + 1
        self.aicc = self.n * np.log(max(self.ssr, 1e-300) / self.n) + 2 * k + 2 * k * (k + 1) / (self.n - k - 1) if self.n > k + 1 else np.inf

    def __getitem__(self, name):
        return self.est[self.names.index(name)]

    def ci(self, name, a):
        i = self.names.index(name)
        h = stats.t.ppf(1 - a / 2, self.df) * self.se[i]
        return self.est[i] - h, self.est[i] + h

    def band(self, xs, a):
        with np.errstate(all="ignore"):
            mid, J = self.f(xs, *self.est), slopes(self.f, self.est, xs)
        h = stats.t.ppf(1 - a / 2, self.df) * np.sqrt(np.einsum("ij,jk,ik->i", J, self.cov, J))
        return mid, mid - h, mid + h

    def table(self, a):
        ci = [self.ci(n, a) for n in self.names]
        return pd.DataFrame({"Parameter": self.names, "Estimate": self.est, "SE": self.se, "CI low": [c[0] for c in ci], "CI high": [c[1] for c in ci]})


def fit(f, names, starts, x, y):
    """Best least-squares fit over several starting points."""
    if len(y) <= len(names):
        raise AnalysisError("too_few_rows", f"This curve has {len(names)} parameters, so it needs more than {len(names)} complete rows.")
    best = None

    def miss(p):
        with np.errstate(all="ignore"):
            return np.nan_to_num(f(x, *p) - y, nan=1e150, posinf=1e150, neginf=-1e150)
    for s in starts:
        try:
            r = optimize.least_squares(miss, s, jac="3-point", x_scale="jac", xtol=1e-14, ftol=1e-14, gtol=1e-14, max_nfev=500)
        except (ValueError, np.linalg.LinAlgError):
            continue
        if np.isfinite(r.cost) and r.cost < 1e100 and (best is None or r.cost < best[0]):
            best = (r.cost, r.x)
    if best is None:
        raise AnalysisError("no_fit", NO_FIT)
    cost, p = best
    for _ in range(8):  # a few plain Gauss-Newton steps settle the last digits
        with np.errstate(all="ignore"):
            J = slopes(f, p, x)
        if not np.isfinite(J).all():
            break
        q = p - np.linalg.lstsq(J, miss(p), rcond=None)[0]
        c = (miss(q) ** 2).sum() / 2
        if not c <= cost * (1 + 1e-12):
            break
        p, cost = q, c
    return Fit(f, names, p, x, y)


def best_of(models, x, y, only=None, valid=lambda est: True):
    """Fits each candidate (label -> f, names, starts); returns the one with the lowest AICc and a comparison table.
    A candidate whose estimates are not valid, such as a negative constant, is left out."""
    fits = {}
    for label, (f, names, starts) in models.items():
        if only and label != only:
            continue
        try:
            got = fit(f, names, starts, x, y)
            if not valid(got.est):
                raise AnalysisError("no_fit", NO_FIT)
            fits[label] = got
        except AnalysisError:
            if only:
                raise
    if not fits:
        raise AnalysisError("no_fit", NO_FIT)
    if len(fits) > 1 and not any(np.isfinite(v.aicc) for v in fits.values()):
        raise AnalysisError("too_few_rows", "There are too few rows to compare these curves. Please choose one curve yourself.")
    order = sorted(fits, key=lambda k: fits[k].aicc)
    low = fits[order[0]].aicc
    t = pd.DataFrame([{"Model": k, "Parameters": len(fits[k].est), "Residual SD": fits[k].s, "R squared": fits[k].r2, "AICc": fits[k].aicc, "Difference in AICc": fits[k].aicc - low if np.isfinite(low) else None} for k in order])
    return order[0], fits[order[0]], t


def caution(res, *fits):
    """Flags a fit that says little, so that its constants are not taken at face value."""
    res.flag(poor=any(f.r2 < 0.5 for f in fits))


def series(df, x, y, group, res):
    """One pair of arrays per group, or a single pair when no group is chosen."""
    d = data.complete(df, [x, y] + ([group] if group else []), res, [x, y])
    if len(d) == 0:
        raise AnalysisError("too_few_rows", "No row has a value in every chosen column.")
    if (d[x] < 0).any():
        raise AnalysisError("negative", f"'{x}' contains negative values, which cannot be a concentration, dose or time here.")
    parts = {str(k): g for k, g in d.groupby(group, sort=True)} if group else {y: d}
    if len(parts) > 8:
        raise AnalysisError("group_count", f"'{group}' has {len(parts)} groups; at most 8 curves can be fitted together.")
    out = {}
    for k, g in parts.items():
        out[k] = (g[x].to_numpy(float), g[y].to_numpy(float))
        if np.ptp(out[k][1]) == 0 or len(np.unique(out[k][0])) < 3:
            raise AnalysisError("no_variation", f"'{k}' needs at least three different values of '{x}' and some variation in '{y}'.")
    return out


def plot(items, xlabel, ylabel, a=None, log=False):
    """Points and fitted curves. `items` maps a label to (x, y, fit)."""
    fig, ax = theme.new(4.6 if len(items) > 1 else 4.2)
    pos = np.concatenate([x[x > 0] for x, _, _ in items.values()])
    left = pos.min() / 10 if log and any((x == 0).any() for x, _, _ in items.values()) else pos.min()
    for i, (k, (x, y, f)) in enumerate(items.items()):
        c = theme.COLORS[i % len(theme.COLORS)]
        ax.scatter(np.where(x == 0, left, x) if log else x, y, s=18, color=c, linewidths=0, alpha=0.8, label=k if len(items) > 1 else None)
        xs = np.geomspace(left, x.max(), 200) if log else np.linspace(min(x.min(), 0) if x.min() < 0.2 * x.max() else x.min(), x.max(), 200)
        if a is not None and len(items) == 1:
            mid, lo, hi = f.band(xs, a)
            ax.fill_between(xs, lo, hi, color=c, alpha=0.2, linewidth=0)
        with np.errstate(all="ignore"):
            ax.plot(xs, f.f(xs, *f.est), color=c)
    if log:
        ax.set_xscale("log")
        reg.plain_log(ax.xaxis, pos.max() / left)
        xlabel += " (log scale; 0 drawn at the left end)" if left < pos.min() else " (log scale)"
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    if len(items) > 1:
        ax.legend()
    return fig


# ---- dose-response -------------------------------------------------------
PL4 = ["Bottom", "Top", "log10 midpoint", "Hill slope"]


def pl4(x, b, t, e, h):
    """Four-parameter logistic. A dose of zero gives the matching flat end exactly."""
    with np.errstate(all="ignore"):
        return b + (t - b) / (1 + 10 ** ((e - np.log10(x)) * h))


def dose_fit(x, y, shape="4pl"):
    """shape: 4pl, 3pl (slope fixed at 1) or norm (ends fixed at 0 and 100). Returns the fit and a full parameter set."""
    pos = np.log10(np.unique(x[x > 0]))
    if len(pos) < 3:
        raise AnalysisError("too_few_doses", "At least three different doses above zero are needed.")
    up = stats.spearmanr(x, y).statistic > 0
    m = [y[x == v].mean() for v in np.unique(x)]
    lo, hi, s = min(m), max(m), 1.0 if up else -1.0
    mids = np.quantile(pos, [0.2, 0.4, 0.6, 0.8])
    if shape == "norm":
        r = fit(lambda v, e, h: pl4(v, 0.0, 100.0, e, h), PL4[2:], [(e, s * h) for e in mids for h in (1, 3)], x, y)
        full = (0.0, 100.0, r.est[0], r.est[1])
    elif shape == "3pl":
        r = fit(lambda v, b, t, e: pl4(v, b, t, e, s), PL4[:3], [(lo, hi, e) for e in mids], x, y)
        full = (*r.est, s)
    else:
        r = fit(pl4, PL4, [(lo, hi, e, s * h) for e in mids for h in (1, 3)], x, y)
        if r["Top"] < r["Bottom"]:
            b, t, e, h = r.est
            r = Fit(pl4, PL4, (t, b, e, -h), x, y)
        full = tuple(r.est)
    if not -30 < r["log10 midpoint"] < 30 or full[3] == 0:
        raise AnalysisError("no_fit", NO_FIT)
    return r, full


# ---- general curves --------------------------------------------------------
def _k(x):
    return [v / max(np.ptp(x), 1e-300) for v in (0.5, 2, 6, 20)]


def _halfway(x, y):
    return x[np.argmin(np.abs(y - y.max() / 2))]


def logistic(x, a, k, m):
    return a / (1 + np.exp(-k * (x - m)))


def gompertz(x, a, k, m):
    return a * np.exp(-np.exp(-k * (x - m)))


def models(x, y):
    """Curves offered to users, with starting values taken from the data."""
    first, last = y[x == x.min()].mean(), y[x == x.max()].mean()
    s = [(1.05 * y.max(), 2 * k, m) for k in _k(x) for m in (_halfway(x, y), np.median(x))]
    out = {
        "Exponential decay": (lambda v, span, k, c: c + span * np.exp(-k * v), ["Span", "Rate k", "Plateau"], [(first - last, k, last) for k in _k(x)]),
        "Exponential growth": (lambda v, a, k: a * np.exp(k * v), ["Start value", "Rate k"], [(max(first, 1e-3 * last), k) for k in _k(x)]),
        "One-phase rise": (lambda v, a, k: a * (1 - np.exp(-k * v)), ["Plateau", "Rate k"], [(last, k) for k in _k(x)]),
        "Logistic": (logistic, ["Plateau", "Rate k", "Midpoint"], s),
        "Gompertz": (gompertz, ["Plateau", "Rate k", "Midpoint"], s),
    }
    if (x > 0).all():
        out["Power"] = (lambda v, a, b: a * v ** b, ["Factor", "Exponent"], [(last / x.max() ** b, b) for b in (-1.0, 0.5, 1.0, 2.0)])
    return out
