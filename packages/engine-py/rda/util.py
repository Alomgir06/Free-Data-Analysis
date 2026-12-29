import numpy as np
import pandas as pd


def summary(data, label="Group"):
    return pd.DataFrame([{label: k, "n": len(v), "Mean": np.mean(v), "SD": np.std(v, ddof=1),
                          "SEM": np.std(v, ddof=1) / len(v) ** 0.5, "Median": np.median(v),
                          "Q1": np.percentile(v, 25), "Q3": np.percentile(v, 75)}
                         for k, v in data.items()])


def one_row(**kw):
    return pd.DataFrame([kw])


def alpha_of(params):
    return float(params.get("alpha", 0.05))


ADJ = {"holm": "Holm", "bonferroni": "Bonferroni", "fdr_bh": "Benjamini-Hochberg FDR"}


def adjust(pvals, method):
    from statsmodels.stats.multitest import multipletests
    return multipletests(np.asarray(pvals, float), method=method)[1]


def exact_signed_rank_p(z, V):
    """Two-sided exact p for the signed-rank sum V given (mid)ranks z, ties allowed."""
    w = np.rint(2 * np.asarray(z)).astype(int)
    f = np.zeros(w.sum() + 1)
    f[0] = 1.0
    for k in w:
        f[k:] += f[:-k].copy()
    q = int(round(2 * V))
    return min(1.0, 2 * min(f[:q + 1].sum(), f[q:].sum()) / f.sum())


def exact_rank_sum_p(r, n1):
    """Two-sided exact p for the rank sum of the first n1 (mid)ranks in r, ties allowed."""
    w = np.rint(2 * np.asarray(r)).astype(int)
    f = np.zeros((n1 + 1, w.sum() + 1))
    f[0, 0] = 1.0
    for k in w:
        f[1:, k:] += f[:-1, :-k].copy()
    d, q = f[n1], int(w[:n1].sum())
    return min(1.0, 2 * min(d[:q + 1].sum(), d[q:].sum()) / d.sum())


def control_of(names, wanted):
    """The control group the user typed, or the first in order."""
    from .result import AnalysisError
    c = str(wanted or "").strip() or list(names)[0]
    if c not in names:
        raise AnalysisError("control", f"There is no group called '{c}'. The groups are: {', '.join(names)}.")
    return c


def vs_control(g, control, a):
    """Welch t-test of every group against the control, with Holm-adjusted p values."""
    from scipy import stats
    from .result import AnalysisError
    rows, c = [], np.asarray(g[control])
    for k, v in g.items():
        if k == control:
            continue
        va, vc = np.var(v, ddof=1) / len(v), np.var(c, ddof=1) / len(c)
        if va + vc <= 1e-28 * (np.mean(v) ** 2 + np.mean(c) ** 2):
            raise AnalysisError("no_variation", f"'{k}' and '{control}' have no variation between replicates, so they cannot be compared.")
        se, d = np.sqrt(va + vc), np.mean(v) - np.mean(c)
        df = (va + vc) ** 2 / (va ** 2 / (len(v) - 1) + vc ** 2 / (len(c) - 1))
        h = stats.t.ppf(1 - a / 2, df) * se
        rows.append({"Group": k, "n": len(v), "Difference": d, "CI low": d - h, "CI high": d + h, "t": d / se, "df": df, "p": 2 * stats.t.sf(abs(d / se), df)})
    t = pd.DataFrame(rows)
    t["Adjusted p"] = adjust(t["p"], "holm")
    return t
