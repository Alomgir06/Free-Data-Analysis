"""Shared parts of the questionnaire, scale and agreement analyses."""
import numpy as np
from scipy import optimize
from . import data, reg
from .result import AnalysisError


def items(df, p, res, least=3, key="items"):
    """Complete numeric answers, with reverse-worded items turned around when the user names them."""
    cols = reg.names(p, key, "item", least)
    if len(cols) > 60:
        raise AnalysisError("too_many", f"{len(cols)} items were chosen; at most 60 can be analysed together.")
    d = data.complete(df, cols, res, cols).astype(float)
    if len(d) < 5:
        raise AnalysisError("too_few_rows", "At least five complete rows are needed.")
    flat = [c for c in cols if d[c].nunique() < 2]
    if flat:
        raise AnalysisError("constant", f"Everyone gave the same answer to '{flat[0]}', so it cannot be used here.")
    back = [c for c in p.get("reverse") or []]
    odd = [c for c in back if c not in cols]
    if odd:
        raise AnalysisError("reverse", f"'{odd[0]}' is marked as reverse-worded but is not among the chosen items.")
    if back:
        lo, hi = d.min().min(), d.max().max()
        d[back] = lo + hi - d[back]
        res.step(f"Reversed {', '.join(back)}: each answer x became {lo + hi:g} - x, from the lowest ({lo:g}) and highest ({hi:g}) answers in the chosen items.")
    return d


def alpha(X):
    X = np.asarray(X, float)
    k = X.shape[1]
    return k / (k - 1) * (1 - X.var(axis=0, ddof=1).sum() / X.sum(axis=1).var(ddof=1))


def correlation(d):
    R = np.corrcoef(d.to_numpy(float), rowvar=False)
    if np.linalg.eigvalsh(R)[0] < 1e-8:
        raise AnalysisError("singular", "Some items carry exactly the same information, for example a total and its parts. Please remove one.")
    return R


def ml_factors(R, k):
    """Maximum likelihood factor analysis. Returns loadings, uniquenesses and the misfit."""
    p = len(R)

    def parts(psi):
        s = np.sqrt(psi)
        w, v = np.linalg.eigh(R / np.outer(s, s))
        return s, w[::-1], v[:, ::-1]

    def miss(psi):
        e = parts(psi)[1][k:]
        return -(np.log(e) - e).sum() + k - p

    def load(psi):
        s, w, v = parts(psi)
        return s[:, None] * v[:, :k] * np.sqrt(np.maximum(w[:k] - 1, 0))

    def grad(psi):
        L = load(psi)
        return np.diag(L @ L.T + np.diag(psi) - R) / psi ** 2
    low = 0.005
    start = np.clip((1 - 0.5 * k / p) / np.diag(np.linalg.inv(R)), low, 1)
    r = optimize.minimize(miss, start, jac=grad, method="L-BFGS-B", bounds=[(low, 1)] * p, options={"ftol": 1e-15, "gtol": 1e-10, "maxiter": 5000, "maxfun": 50000})
    psi = r.x
    if (psi > low + 1e-6).all() and (psi < 1 - 1e-6).all():  # settle the last digits
        for _ in range(6):
            H = np.array([(grad(psi + h) - grad(psi - h)) / 2e-6 for h in 1e-6 * np.eye(p)])
            try:
                q = psi - np.linalg.solve((H + H.T) / 2, grad(psi))
            except np.linalg.LinAlgError:
                break
            if not ((q > low) & (q < 1)).all() or miss(q) > miss(psi) + 1e-12:
                break
            psi = q
    if not np.isfinite(miss(psi)):
        raise AnalysisError("no_fit", "The factor model could not be fitted to these items.")
    return tidy(load(psi)), psi, miss(psi)


def tidy(L, *also):
    """Largest factor first, each with a mostly positive sign."""
    order = np.argsort(-(L ** 2).sum(0), kind="stable")
    sign = np.where(L[:, order].sum(0) < 0, -1.0, 1.0)
    out = L[:, order] * sign
    return (out, *(m[np.ix_(order, order)] * np.outer(sign, sign) for m in also)) if also else out


def varimax(L):
    size = np.sqrt((L ** 2).sum(1))
    A, T, old = L / size[:, None], np.eye(L.shape[1]), 0.0
    for _ in range(5000):
        Z = A @ T
        u, s, v = np.linalg.svd(A.T @ (Z ** 3 - Z * (Z ** 2).mean(0)))
        T = u @ v
        if abs(s.sum() - old) < 1e-15 * s.sum():
            break
        old = s.sum()
    return (A @ T) * size[:, None]


def promax(L, m=4):
    """Returns the loadings and the correlations between factors."""
    V = varimax(L)
    U = np.linalg.lstsq(V, V * np.abs(V) ** (m - 1), rcond=None)[0]
    U = U * np.sqrt(np.diag(np.linalg.inv(U.T @ U)))
    return V @ U, np.linalg.inv(U.T @ U)
