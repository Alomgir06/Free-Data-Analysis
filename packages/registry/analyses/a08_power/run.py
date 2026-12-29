import math
import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import brentq
from rda import Result, AnalysisError, theme, util

NAMES = {"t2": "two-sample t-test", "t1": "paired or one-sample t-test", "anova": "one-way ANOVA", "r": "Pearson correlation", "prop": "comparison of two proportions"}


def power(kind, n, es, a, k=2, p1=None, p2=None):
    """n is per group (pairs or total subjects for t1 and r)."""
    if kind in ("t2", "t1"):
        d, nc = (2 * n - 2, es * math.sqrt(n / 2)) if kind == "t2" else (n - 1, es * math.sqrt(n))
        c = stats.t.ppf(1 - a / 2, d)
        return stats.nct.sf(c, d, nc) + stats.nct.cdf(-c, d, nc)
    if kind == "anova":
        d1, d2 = k - 1, k * (n - 1)
        return stats.ncf.sf(stats.f.ppf(1 - a, d1, d2), d1, d2, k * n * es**2)
    if kind == "r":  # Fisher z with the small-sample correction used by R's pwr.r.test
        c = stats.t.ppf(1 - a / 2, n - 2)
        zc, z = math.atanh(math.sqrt(c * c / (c * c + n - 2))), math.atanh(es) + es / (2 * (n - 1))
        return stats.norm.cdf((z - zc) * math.sqrt(n - 3)) + stats.norm.cdf((-z - zc) * math.sqrt(n - 3))
    c, m = stats.norm.ppf(1 - a / 2), (p1 + p2) / 2
    s0, s1 = math.sqrt(2 * m * (1 - m)), math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))
    return stats.norm.cdf((math.sqrt(n) * abs(p1 - p2) - c * s0) / s1)


def run(df, p):
    kind, a, goal = p.get("design", "t2"), util.alpha_of(p), float(p.get("power", 0.8))
    res = Result(f"A priori sample size for a {NAMES[kind]} (two-sided)" if kind != "anova" else "A priori sample size for one-way ANOVA")
    es, k = float(p.get("effect", 0.5)), int(p.get("k", 3))
    kw = {"k": k, "p1": float(p.get("p1", 0.5)), "p2": float(p.get("p2", 0.3))}
    if not 0 < a < 1 or not a < goal < 1:
        raise AnalysisError("range", "Alpha must be between 0 and 1, and power between alpha and 1.")
    if kind == "prop":
        if not (0 < kw["p1"] < 1 and 0 < kw["p2"] < 1) or kw["p1"] == kw["p2"]:
            raise AnalysisError("range", "The two proportions must differ and lie between 0 and 1.")
    elif es <= 0 or (kind == "r" and es >= 1) or k < 2:
        raise AnalysisError("range", "The effect size must be above zero (and below 1 for a correlation), with at least two groups.")
    f = lambda n: power(kind, n, es, a, **kw) - goal
    lo = 4 if kind == "r" else 2
    hi = lo
    while not f(hi) >= 0:
        hi *= 2
        if hi > 1e6 or not np.isfinite(f(hi)):
            raise AnalysisError("too_large", "This needs an impractically large sample. Check the effect size.")
    exact = lo if hi == lo else brentq(f, hi / 2, hi, xtol=1e-9)
    n = math.ceil(exact - 1e-9)
    mult = {"t2": 2, "anova": k, "prop": 2}.get(kind, 1)
    got = power(kind, n, es, a, **kw)
    res.num(design=NAMES[kind], effect=es, alpha=a, target=goal, n=n, n_exact=exact, total=n * mult, achieved=got, k=k, p1=kw["p1"], p2=kw["p2"])
    res.flag(grouped=mult > 1, prop=kind == "prop")
    res.step("This calculation uses only the values you entered; no uploaded data was used.")
    res.table("Required sample size", pd.DataFrame([{"Design": NAMES[kind], "Effect": f"{kw['p1']} vs {kw['p2']}" if kind == "prop" else es,
              "Alpha": a, "Target power": goal, "n per group" if mult > 1 else "n": n, "Total n": n * mult, "Power at this n": got}]))
    ns = np.unique(np.linspace(lo, max(2 * n, lo + 6), 60).astype(int))
    fig, ax = theme.new()
    ax.plot(ns, [power(kind, int(i), es, a, **kw) for i in ns])
    ax.axhline(goal, color="black", ls="--", lw=1)
    ax.scatter([n], [got], color=theme.COLORS[1], zorder=4)
    ax.set_xlabel("n per group" if mult > 1 else "n")
    ax.set_ylabel("Power")
    ax.set_ylim(0, 1.02)
    res.figure("curve", "Power curve", fig)
    return res
