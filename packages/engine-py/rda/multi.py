"""Shared parts of the multivariate, clustering and prediction analyses."""
import numpy as np
import pandas as pd
from scipy import stats
from scipy.spatial.distance import cdist
from . import data, reg, theme
from .result import AnalysisError

TINTS = [c for c in theme.COLORS if c != "#7F7F7F"]  # grey is kept for "no cluster"


def table(df, p, res, extra=(), key="values", least=2, rows=3, most=20000):
    """Complete numeric columns plus the extra ones asked for."""
    cols = reg.names(p, key, "numeric", least)
    d = data.complete(df, [*cols, *[c for c in extra if c]], res, cols)
    if len(d) < rows:
        raise AnalysisError("too_few_rows", f"At least {rows} complete rows are needed; there are {len(d)}.")
    if len(d) > most:
        raise AnalysisError("too_many_rows", f"This analysis can take at most {most} rows in a browser; there are {len(d)}.")
    flat = [c for c in cols if d[c].nunique() < 2]
    if flat:
        raise AnalysisError("constant", f"'{flat[0]}' has the same value in every row used. Please leave it out.")
    return d, cols, d[cols].to_numpy(float)


def scaled(X, on, res):
    """Every column to mean 0 and SD 1, when the user wants that."""
    if not on:
        res.step("Used the columns in their own units, without scaling.")
        return X
    res.step("Scaled every column to mean 0 and SD 1, so that no column counts more only because of its units.")
    return (X - X.mean(0)) / X.std(0, ddof=1)


def classes(s, col, least=2, most=15, small=2):
    y = reg.labels(s).to_numpy()
    names = list(dict.fromkeys(reg.labels(s.sort_values())))
    if not least <= len(names) <= most:
        raise AnalysisError("group_count", f"'{col}' needs {least} to {most} groups; it has {len(names)}.")
    few = [k for k in names if (y == k).sum() < small]
    if few:
        raise AnalysisError("group_size", f"Every group needs at least {small} rows; too few in: {', '.join(few[:5])}.")
    return np.array([names.index(v) for v in y]), names


def keys(n, seed):
    """Repeatable random numbers (Park-Miller), simple enough to check in any other program."""
    m = 2147483647
    x, out = (int(seed) * 1000003 + 12345) % m or 1, np.empty(n)
    for i in range(n):
        x = 16807 * x % m
        out[i] = x
    return out


def folds(y, k, seed):
    """Fold number of every row, with each class spread evenly over the folds."""
    out = np.empty(len(y), int)
    out[np.lexsort((keys(len(y), seed), y))] = np.arange(len(y)) % k
    return out


def one_hot(d, cols):
    """Numbers as they are and one 0/1 column per level. Returns the matrix and the source of each column."""
    parts, src = [], []
    for c in cols:
        s = d[c]
        if s.nunique() < 2:
            raise AnalysisError("constant", f"'{c}' has the same value in every row used. Please leave it out.")
        if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
            parts.append(s.to_numpy(float))
            src.append(c)
            continue
        t = s.astype(str)
        if t.nunique() > 30:
            raise AnalysisError("too_many_levels", f"'{c}' has {t.nunique()} different values, too many for a category.")
        for l in sorted(t.unique()):
            parts.append((t == l).to_numpy(float))
            src.append(c)
    return np.column_stack(parts), np.array(src)


class LDA:
    """Linear discriminant analysis with the group shares as prior chances."""

    def __init__(self, X, y, prior):
        g, n = len(prior), len(X)
        self.prior, self.means = prior, np.array([X[y == i].mean(0) for i in range(g)])
        E = X - self.means[y]
        W = E.T @ E / (n - g)
        sd = np.sqrt(np.diag(W))
        if (sd <= 1e-10 * np.maximum(X.std(0), 1e-300)).any() or np.linalg.eigvalsh(W / np.outer(sd, sd))[0] < 1e-9:
            raise AnalysisError("singular", "Within the groups, some columns do not vary or carry exactly the same information. Please leave one out, or add rows.")
        M = self.means - prior @ self.means
        B = n * (M.T * prior) @ M / (g - 1)
        L = np.linalg.cholesky(W)
        w, v = np.linalg.eigh(np.linalg.solve(L, np.linalg.solve(L, B).T))
        r = min(g - 1, X.shape[1])
        self.roots = w[::-1][:r]
        S = np.linalg.solve(L.T, v[:, ::-1][:, :r])
        self.scaling = S * np.where(S[np.abs(S * sd[:, None]).argmax(0), range(r)] < 0, -1, 1)
        self.centre, self.W, self.full = prior @ self.means, W, np.linalg.solve(W, self.means.T)

    def posterior(self, X):
        s = X @ self.full - 0.5 * (self.means * self.full.T).sum(1) + np.log(self.prior)
        s = np.exp(s - s.max(1, keepdims=True))
        return s / s.sum(1, keepdims=True)


def silhouette(D, z):
    """Silhouette width of every row, from a distance table and cluster numbers 0, 1, ..."""
    k = z.max() + 1
    size = np.bincount(z, minlength=k)
    total = np.column_stack([D[:, z == j].sum(1) for j in range(k)])
    own = size[z]
    a = total[range(len(z)), z] / np.maximum(own - 1, 1)
    other = total / size
    other[range(len(z)), z] = np.inf
    b = other.min(1)
    return np.where(own > 1, (b - a) / np.maximum(np.maximum(a, b), 1e-300), 0.0)


def by_size(z):
    """Numbers clusters 0, 1, ... from the largest to the smallest; -1 stays as it is."""
    seen = [c for c in dict.fromkeys(z) if c >= 0]
    order = sorted(seen, key=lambda c: -(z == c).sum())
    return np.array([order.index(c) if c >= 0 else -1 for c in z])


def principal(X):
    """Scores, coefficients and variances of the principal components; the largest coefficient is positive."""
    C = X - X.mean(0)
    u, s, v = np.linalg.svd(C, full_matrices=False)
    keep = s > 1e-9 * s[0]
    V = v[keep].T
    V = V * np.where(V[np.abs(V).argmax(0), range(V.shape[1])] < 0, -1, 1)
    return C @ V, V, s[keep] ** 2 / (len(X) - 1)


def cloud(xy, z, names, xlabel, ylabel, title=None, ring=None):
    """Points coloured by group; `ring` adds an ellipse meant to hold that share of a normal group."""
    fig, ax = theme.new(4.8, 3.8)
    for i, k in enumerate(names):
        q = xy[z == i]
        c = TINTS[i % len(TINTS)]
        ax.scatter(q[:, 0], q[:, 1], s=18, color=c, marker="osD^v"[i // len(TINTS)], linewidths=0, alpha=0.8, label=k)
        if ring and len(q) > 3:
            w, v = np.linalg.eigh(np.cov(q.T))
            t = np.linspace(0, 2 * np.pi, 100)
            e = np.sqrt(stats.chi2.ppf(ring, 2) * np.maximum(w, 0)) * np.column_stack([np.cos(t), np.sin(t)]) @ v.T + q.mean(0)
            ax.plot(e[:, 0], e[:, 1], color=c, linewidth=1)
    if (z < 0).any():
        ax.scatter(*xy[z < 0].T, s=14, color="#7F7F7F", marker="x", linewidths=0.8, label="No cluster")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    if len(names) > 1 or (z < 0).any():
        ax.legend(title=title, loc="center left", bbox_to_anchor=(1, 0.5))
    return fig


def plane(X, cols):
    """Two axes to draw many columns on: the columns themselves when there are two, else two components."""
    if X.shape[1] == 2:
        return X, *cols
    S, _, v = principal(X)
    if S.shape[1] < 2:
        S, v = np.column_stack([S, np.zeros(len(S))]), np.r_[v, 0]
    return S[:, :2], *(f"PC{i + 1} ({100 * v[i] / v.sum():.1f}% of variance)" for i in (0, 1))


def judge(truth, guess, names, a):
    """Confusion table with the usual measures. Returns the counts, overall numbers and one row per class."""
    k, n = len(names), len(truth)
    M = np.zeros((k, k), int)
    np.add.at(M, (truth, guess), 1)
    hit, row, col = np.diag(M), M.sum(1), M.sum(0)
    acc = hit.sum() / n
    pe = (row * col).sum() / n ** 2
    ci = stats.binomtest(int(hit.sum()), n).proportion_ci(1 - a, method="exact")
    base = row.max() / n
    spread = np.sqrt(float(n ** 2 - (col ** 2).sum()) * float(n ** 2 - (row ** 2).sum()))
    with np.errstate(all="ignore"):
        se, pr = hit / row, hit / col
        each = pd.DataFrame({"Class": names, "Rows": row, "Sensitivity (recall) %": 100 * se, "Specificity %": 100 * (n - row - col + hit) / (n - row), "Precision %": 100 * pr, "F1": 2 * hit / (row + col)})
    o = dict(n=n, accuracy=100 * acc, acc_low=100 * ci.low, acc_high=100 * ci.high, kappa=(acc - pe) / (1 - pe) if pe < 1 else None, base=100 * base,
             p=stats.binom.sf(hit.sum() - 1, n, base), balanced=100 * np.nanmean(se), f1=each["F1"].mean(), mcc=(hit.sum() * n - (row * col).sum()) / spread if spread else None)
    return M, o, each


def report(res, M, o, each, names):
    """Adds the confusion table, the measures and the figure to a result."""
    res.table("Confusion matrix (rows: true class, columns: predicted)", pd.DataFrame(M, columns=names).assign(**{"True class": names})[["True class", *names]])
    res.table("Overall", pd.DataFrame([{"Accuracy %": o["accuracy"], "CI low": o["acc_low"], "CI high": o["acc_high"], "Balanced accuracy %": o["balanced"], "Kappa": o["kappa"], "Mean F1": o["f1"], "MCC": o["mcc"], "Largest class %": o["base"], "p (better than the largest class)": o["p"]}]))
    res.table("Each class", each)
    res.figure("confusion", "Confusion matrix", theme.heat(M, names, names, "Rows", "{:.0f}", lo=0, xlabel="Predicted class", ylabel="True class"))
