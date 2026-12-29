"""Univariate repeated-measures tests from orthonormal within-subject contrasts.

This is the approach car::Anova takes for a multivariate linear model, so unequal
between-group sizes are handled with Type III sums of squares."""
import numpy as np
from scipy import stats


def _contrasts(k):
    q, _ = np.linalg.qr(np.column_stack([np.ones(k), np.eye(k)[:, :-1]]))
    return q[:, 1:]


def fit(Y, group=None):
    n, k = Y.shape
    if group is None:
        X, terms = np.ones((n, 1)), {"within": [0]}
    else:
        codes = np.unique(group, return_inverse=True)[1]
        g = codes.max() + 1
        S = np.vstack([np.eye(g - 1), -np.ones(g - 1)])
        X = np.column_stack([np.ones(n), S[codes]])
        terms = {"within": [0], "interaction": list(range(1, g))}
    XtXi = np.linalg.inv(X.T @ X)
    dfe = n - X.shape[1]

    def test(Z, rows):
        B = XtXi @ X.T @ Z
        R = Z - X @ B
        L = np.eye(X.shape[1])[rows]
        LB = L @ B
        H = LB.T @ np.linalg.inv(L @ XtXi @ L.T) @ LB
        return H, R.T @ R

    out, p = {}, k - 1
    Z = Y @ _contrasts(k)
    for name, rows in terms.items():
        H, E = test(Z, rows)
        ssh, sse, d1, d2 = np.trace(H), np.trace(E), len(rows) * p, dfe * p
        F = (ssh / d1) / (sse / d2)
        gg = np.trace(E) ** 2 / (p * np.trace(E @ E))
        hf = min(1.0, ((dfe + 1) * p * gg - 2) / (p * (dfe - p * gg)))
        out[name] = {"ss": ssh, "ss_error": sse, "df1": d1, "df2": d2, "F": F,
                     "p": stats.f.sf(F, d1, d2), "gg": gg, "hf": hf,
                     "p_gg": stats.f.sf(F, d1 * gg, d2 * gg), "p_hf": stats.f.sf(F, d1 * hf, d2 * hf),
                     "eta_p": ssh / (ssh + sse)}
    if group is not None:
        H, E = test(Y.sum(1, keepdims=True) / np.sqrt(k), terms["interaction"])
        d1 = len(terms["interaction"])
        F = (H[0, 0] / d1) / (E[0, 0] / dfe)
        out["between"] = {"ss": H[0, 0], "ss_error": E[0, 0], "df1": d1, "df2": dfe, "F": F,
                          "p": stats.f.sf(F, d1, dfe), "eta_p": H[0, 0] / (H[0, 0] + E[0, 0])}
    out["mauchly"] = _mauchly(test(Z, [0])[1], dfe, p)
    return out


def _mauchly(E, n, p):
    if p < 2 or n < p:
        return None
    W = np.linalg.det(E) / (np.trace(E) / p) ** p
    rho = 1 - (2 * p * p + p + 2) / (6 * p * n)
    w2 = (p + 2) * (p - 1) * (p - 2) * (2 * p**3 + 6 * p * p + 3 * p + 2) / (288 * (n * p * rho) ** 2)
    f = p * (p + 1) / 2 - 1
    z = -n * rho * np.log(W)
    a, b = stats.chi2.sf(z, f), stats.chi2.sf(z, f + 4)
    return {"W": W, "p": a + w2 * (b - a)}
