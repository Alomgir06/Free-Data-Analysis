"""Shared parts of the correlation and regression analyses."""
import numpy as np
import pandas as pd
from matplotlib.ticker import LogLocator, NullLocator, StrMethodFormatter
from . import theme
from .result import AnalysisError


def names(p, key, what="predictor", least=1):
    v = p.get(key) or []
    if len(v) < least:
        raise AnalysisError("column", f"Please choose at least {least} {what} column{'s' if least > 1 else ''}.")
    return list(v)


def design(d, predictors, res=None):
    """Columns for the model: numbers as they are, categories as 0/1 against the first level."""
    parts, numeric = {}, []
    for c in predictors:
        s = d[c]
        if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
            parts[c] = s.astype(float)
            numeric.append(c)
            continue
        levels = sorted(s.astype(str).unique())
        if len(levels) > 20:
            raise AnalysisError("too_many_levels", f"'{c}' has {len(levels)} different values, too many for a category in a regression.")
        for l in levels[1:]:
            parts[f"{c}: {l}"] = (s.astype(str) == l).astype(float)
        if res is not None and len(levels) > 1:
            res.step(f"'{c}' is a category; each level is compared with '{levels[0]}'.")
    X = pd.DataFrame(parts, index=d.index)
    X.insert(0, "Intercept", 1.0)
    flat = [c for c in predictors if d[c].nunique() < 2]
    if flat:
        raise AnalysisError("constant", f"'{flat[0]}' has the same value in every row used, so it cannot explain anything.")
    if len(X) <= X.shape[1]:
        raise AnalysisError("too_few_rows", f"This model has {X.shape[1]} coefficients but only {len(X)} complete rows.")
    if np.linalg.matrix_rank(X.to_numpy() / np.sqrt((X.to_numpy() ** 2).sum(0))) < X.shape[1]:
        raise AnalysisError("collinear", "Some predictors carry exactly the same information, for example a total and its parts. Please remove one.")
    return X, numeric


def vif(X, columns):
    out = {}
    for c in columns:
        rest = X.drop(columns=c).to_numpy()
        y = X[c].to_numpy()
        e = y - rest @ np.linalg.lstsq(rest, y, rcond=None)[0]
        out[c] = ((y - y.mean()) ** 2).sum() / (e ** 2).sum()
    return out


def coefficients(fit, X, a, stat="t"):
    ci = np.asarray(fit.conf_int(a))
    return pd.DataFrame({"Term": list(X.columns), "Coefficient": np.asarray(fit.params), "SE": np.asarray(fit.bse),
                         stat: np.asarray(fit.tvalues), "p": np.asarray(fit.pvalues), "CI low": ci[:, 0], "CI high": ci[:, 1]})


def plain_log(axis, span):
    """Plain numbers on a log axis: the default powers of ten are formulas, which the figure editor shows as typed."""
    axis.set_major_locator(LogLocator(subs=(1, 2, 5) if span < 50 else (1,)))
    axis.set_major_formatter(StrMethodFormatter("{x:g}"))
    axis.set_minor_locator(NullLocator())


def labels(s):
    """Category names as text, with whole numbers written without a decimal point."""
    whole = pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s) and (s % 1 == 0).all()
    return s.astype(int).astype(str) if whole else s.astype(str)


def two_values(s, wanted, col):
    """Turns a column with two values into True (the wanted one, or the last in order) and False."""
    t = labels(s)
    levels = sorted(t.unique())
    if len(levels) != 2:
        raise AnalysisError("two_values", f"'{col}' needs exactly two different values; it has {len(levels)}.")
    yes = str(wanted or "").strip() or levels[1]
    if yes not in levels:
        raise AnalysisError("event", f"There is no '{yes}' in '{col}'. Its values are {levels[0]} and {levels[1]}.")
    return (t == yes).to_numpy(), yes, next(v for v in levels if v != yes)


def scatter(x, y, xlabel, ylabel, line=None):
    fig, ax = theme.new()
    ax.scatter(x, y, s=18, color=theme.COLORS[0], linewidths=0, alpha=0.8)
    if line is not None:
        xs, mid, lo, hi = line
        ax.fill_between(xs, lo, hi, color=theme.COLORS[1], alpha=0.2, linewidth=0)
        ax.plot(xs, mid, color=theme.COLORS[1])
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    return fig


def residual_plot(fitted, residuals, ylabel="Residual"):
    fig = scatter(fitted, residuals, "Fitted value", ylabel)
    fig.axes[0].axhline(0, color="black", linewidth=0.8)
    return fig


def forest(labels, mid, lo, hi, xlabel, zero=0.0, log=False):
    fig, ax = theme.new(4.8, max(2.2, 0.42 * len(labels) + 1.2))
    at = np.arange(len(labels))[::-1]
    mid, lo, hi = (np.asarray(v, float) for v in (mid, lo, hi))
    ax.errorbar(mid, at, xerr=[mid - lo, hi - mid], fmt="o", color=theme.COLORS[0], capsize=3, markersize=5)
    if zero is not None:
        ax.axvline(zero, color="black", linewidth=0.8, linestyle="--")
    if log:
        ax.set_xscale("log")
        plain_log(ax.xaxis, hi.max() / lo.min())
    ax.set_yticks(at, labels)
    ax.set_ylim(-0.6, len(labels) - 0.4)
    ax.set_xlabel(xlabel)
    return fig
