import numpy as np
import pandas as pd
from sklearn.linear_model import enet_path
from rda import Result, AnalysisError, data, multi, reg, theme


def path(X, y, lam, mix):
    """Intercepts and coefficients in the original units for every penalty, largest first."""
    mx, sx, my, sy = X.mean(0), X.std(0), y.mean(), y.std()
    sx = np.where(sx > 0, sx, 1)
    Z, t, n = (X - mx) / sx, (y - my) / sy, len(y)
    if mix == 0:
        w, V = np.linalg.eigh(Z.T @ Z / n)
        b = V @ ((V.T @ (Z.T @ t / n))[:, None] / (w[:, None] + lam / sy))
    else:
        b = enet_path(Z, t, l1_ratio=mix, alphas=lam / sy, tol=1e-12, max_iter=200000)[1]
    B = b * sy / sx[:, None]
    return my - mx @ B, B


def run(df, p):
    y, xs = p["y"], reg.names(p, "predictors", "predictor", 2)
    how = p.get("method", "lasso")
    mix, name = {"lasso": (1.0, "lasso regression"), "ridge": (0.0, "ridge regression"), "elastic": (0.5, "elastic net regression (mixing 0.5)")}[how]
    res = Result(name[0].upper() + name[1:])
    d = data.complete(df, [y, *xs], res, [y])
    t, n = d[y].to_numpy(float), len(d)
    if n < 12:
        raise AnalysisError("too_few_rows", f"At least 12 complete rows are needed; there are {n}.")
    if np.ptp(t) == 0:
        raise AnalysisError("constant", f"'{y}' has the same value in every row.")
    parts = {}
    for c in xs:
        if d[c].nunique() < 2:
            raise AnalysisError("constant", f"'{c}' has the same value in every row used. Please leave it out.")
        if pd.api.types.is_numeric_dtype(d[c]) and not pd.api.types.is_bool_dtype(d[c]):
            parts[c] = d[c].astype(float)
            continue
        s = d[c].astype(str)
        if s.nunique() > 20:
            raise AnalysisError("too_many_levels", f"'{c}' has {s.nunique()} different values, too many for a category.")
        for l in sorted(s.unique())[1:]:
            parts[f"{c}: {l}"] = (s == l).astype(float)
    X = np.column_stack(list(parts.values()))
    m = X.shape[1]
    k = min(int(p.get("folds", 10)), n // 3)
    res.step(f"Split the rows at random into {k} folds (seed {int(p.get('seed', 1))}); every fold was predicted from the others.")
    Z = (X - X.mean(0)) / X.std(0)
    top = np.abs(Z.T @ (t - t.mean())).max() / n / max(mix, 1e-3)
    if top <= 1e-12 * t.std():
        raise AnalysisError("no_signal", "No predictor is related to the outcome at all.")
    lam = top * np.logspace(0, np.log10(1e-4 if n > m else 1e-2), 100)
    b0, B = path(X, t, lam, mix)
    f = multi.folds(np.zeros(n, int), k, p.get("seed", 1))
    err, size = np.empty((k, len(lam))), np.bincount(f)
    for i in range(k):
        if np.ptp(t[f != i]) == 0:
            raise AnalysisError("constant", f"'{y}' hardly varies, so it cannot be cross-validated.")
        a, b = path(X[f != i], t[f != i], lam, mix)
        err[i] = ((t[f == i][:, None] - a - X[f == i] @ b) ** 2).mean(0)
    mse = size @ err / n
    se = np.sqrt(size @ (err - mse) ** 2 / n / (k - 1))
    j = int(np.flatnonzero(mse <= mse.min())[0])
    j1 = int(np.flatnonzero(mse <= mse[j] + se[j])[0])
    base = sum(((t[f == i] - t[f != i].mean()) ** 2).sum() for i in range(k)) / n
    kept, one = int((B[:, j] != 0).sum()), int((B[:, j1] != 0).sum())
    r2 = 1 - mse[j] / base
    res.num(y=y, name=name, n=n, terms=m, kept=kept, kept_1se=one, rmse=np.sqrt(mse[j]), sd=t.std(ddof=1), cvr2=r2, folds=k, steps=len(lam), lambda_1se=lam[j1], mse=mse[j], se=se[j], **{"lambda": lam[j]})
    res.flag(ridge=how == "ridge", poor=r2 < 0.1)
    sx = X.std(0, ddof=1)
    res.table("Coefficients", pd.DataFrame({"Term": ["Intercept", *parts], "At the lowest error": np.r_[b0[j], B[:, j]], "One-standard-error rule": np.r_[b0[j1], B[:, j1]], "Per SD of the predictor": np.r_[np.nan, B[:, j] * sx]}))
    res.table("The two penalties", pd.DataFrame([{"Choice": c, "Penalty (lambda)": lam[i], "Cross-validated MSE": mse[i], "SE": se[i], "RMSE": np.sqrt(mse[i]), "Terms kept": int((B[:, i] != 0).sum())} for c, i in (("Lowest error", j), ("One standard error", j1))]))
    res.note("Penalised coefficients are pulled towards zero on purpose, so they have no ordinary p values or confidence intervals. Do not refit the kept predictors and report those p values either; they would be too small.")
    fig, ax = theme.new()
    ax.fill_between(lam, mse - se, mse + se, color=theme.COLORS[0], alpha=0.2, linewidth=0)
    ax.plot(lam, mse, color=theme.COLORS[0])
    for i, s in ((j, "--"), (j1, ":")):
        ax.axvline(lam[i], color="black", linewidth=0.9, linestyle=s)
    ax.set_xscale("log")
    reg.plain_log(ax.xaxis, lam[0] / lam[-1])
    ax.set_xlabel("Penalty (dashed: lowest error, dotted: one standard error)")
    ax.set_ylabel("Cross-validated squared error")
    res.figure("error", "Cross-validation error", fig)
    fig, ax = theme.new(5.2)
    show = np.argsort(-np.abs(B[:, -1] * sx), kind="stable")
    for i, q in enumerate(show[:15]):
        ax.plot(lam, B[q] * sx[q], color=theme.COLORS[i % 8], linestyle=["-", "--"][i // 8], label=list(parts)[q])
    if m > 15:
        res.note("The path figure shows the 15 terms with the largest coefficients.")
    ax.axvline(lam[j], color="black", linewidth=0.9, linestyle="--")
    ax.set_xscale("log")
    reg.plain_log(ax.xaxis, lam[0] / lam[-1])
    ax.set_xlabel("Penalty")
    ax.set_ylabel("Coefficient per SD of the predictor")
    ax.legend(loc="center left", bbox_to_anchor=(1, 0.5))
    res.figure("paths", "Coefficient paths", fig)
    return res
