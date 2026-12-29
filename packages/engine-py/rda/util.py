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
