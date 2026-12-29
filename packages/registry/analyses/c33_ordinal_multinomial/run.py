import warnings
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import special, stats
from rda import Result, AnalysisError, data, reg, util

APART = AnalysisError("separation", "The predictors split some categories perfectly or almost perfectly, so odds ratios cannot be estimated. More data, fewer predictors or merged categories are needed.")


def ordinal(codes, X, k):
    """Proportional odds by Newton's method. Returns estimates (cut points, then slopes), covariance and log-likelihood."""
    n, m = X.shape

    def parts(q):
        eta = X @ q[k - 1:]
        cut = np.r_[-np.inf, q[:k - 1], np.inf]
        hi, lo = cut[codes + 1] - eta, cut[codes] - eta
        prob = np.where(lo > 0, special.expit(-lo) - special.expit(-hi), special.expit(hi) - special.expit(lo))
        return prob, special.expit(hi) * special.expit(-hi), special.expit(lo) * special.expit(-lo)

    def ll(q):
        if (np.diff(q[:k - 1]) <= 0).any():
            return -np.inf
        with np.errstate(all="ignore"):
            return np.log(parts(q)[0]).sum()

    def grad(q):
        prob, fh, fl = parts(q)
        cuts = [(np.where(codes == j, fh, 0) - np.where(codes == j + 1, fl, 0)) / prob for j in range(k - 1)]
        return np.r_[[c.sum() for c in cuts], -(X.T @ ((fh - fl) / prob))]

    def hess(q):
        h = 1e-5
        H = np.array([(grad(q + h * e) - grad(q - h * e)) / (2 * h) for e in np.eye(len(q))])
        return (H + H.T) / 2
    q = np.r_[special.logit(np.cumsum(np.bincount(codes, minlength=k))[:-1] / n), np.zeros(m)]
    now = ll(q)
    for _ in range(200):
        step = np.linalg.solve(-hess(q), grad(q))
        size = 1.0
        while not ll(q + size * step) >= now - 1e-9 and size > 1e-6:
            size /= 2
        q = q + size * step
        now = ll(q)
        if np.abs(size * step).max() < 1e-11:
            break
    else:
        if np.abs(grad(q)).max() > 1e-5:
            raise APART
    return q, np.linalg.inv(-hess(q)), now


def run(df, p):
    is_ord = p.get("model", "ordinal") == "ordinal"
    name = "Ordinal" if is_ord else "Multinomial"
    res = Result("Ordinal logistic regression (proportional odds)" if is_ord else "Multinomial logistic regression")
    y, xs, a = p["y"], reg.names(p, "predictors"), util.alpha_of(p)
    d = data.complete(df, [y, *xs], res)
    s = reg.labels(d[y])
    levels = [str(v) for v in dict.fromkeys(reg.labels(d[y].sort_values()))]
    if not 3 <= len(levels) <= 10:
        raise AnalysisError("level_count", f"The outcome needs 3 to 10 different categories; '{y}' has {len(levels)}. For two categories, use binary logistic regression.")
    typed = [v.strip() for v in str(p.get("order") or "").split(",") if v.strip()]
    if typed:
        if sorted(typed) != sorted(levels):
            raise AnalysisError("order", f"Please list each category of '{y}' once: {', '.join(levels)}.")
        levels = typed
    codes = s.map({v: i for i, v in enumerate(levels)}).to_numpy()
    X, _ = reg.design(d, xs, res)
    Z = X.drop(columns="Intercept")
    m, sd = Z.mean().to_numpy(), Z.std(ddof=0).to_numpy()
    U, k, terms = ((Z - m) / sd).to_numpy(), len(levels), list(Z.columns)
    count = np.bincount(codes)
    null = float((count * np.log(count / len(codes))).sum())

    def multinomial():
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            f = sm.MNLogit(codes, np.column_stack([np.ones(len(U)), U])).fit(disp=0, method="newton", maxiter=200, tol=1e-12)
        if not f.mle_retvals["converged"] or not np.isfinite(f.llf) or not np.abs(np.asarray(f.params)).max() <= 30:
            raise APART
        return f
    try:
        if is_ord:
            q, V, ll = ordinal(codes, U, k)
            back = np.diag(np.r_[np.ones(k - 1), 1 / sd])
            back[:k - 1, k - 1:] = m / sd
            est, se = back @ q, np.sqrt(np.diag(back @ V @ back.T))
            names, cat = [f"{levels[i]} | {levels[i + 1]}" for i in range(k - 1)] + terms, None
            if np.abs(q[k - 1:]).max() > 30:
                raise APART
        else:
            f = multinomial()
            back = np.diag(np.r_[1.0, 1 / sd])
            back[0, 1:] = -m / sd
            c, w = np.asarray(f.cov_params()), len(terms) + 1
            est = np.concatenate([back @ np.asarray(f.params)[:, j] for j in range(k - 1)])
            se = np.concatenate([np.sqrt(np.diag(back @ c[j * w:(j + 1) * w, j * w:(j + 1) * w] @ back.T)) for j in range(k - 1)])
            names, cat, ll = ["Intercept", *terms] * (k - 1), np.repeat(levels[1:], w), f.llf
    except (np.linalg.LinAlgError, sm.tools.sm_exceptions.PerfectSeparationError):
        raise APART
    if not (np.isfinite(est).all() and np.isfinite(se).all()):
        raise APART
    z, h = est / se, stats.norm.ppf(1 - a / 2) * se
    t = pd.DataFrame({"Term": names, "Coefficient": est, "SE": se, "z": z, "p": 2 * stats.norm.sf(np.abs(z)), "Odds ratio": np.exp(est), "OR CI low": np.exp(est - h), "OR CI high": np.exp(est + h)})
    if cat is not None:
        t.insert(0, y, cat)
    dfm = len(terms) * (1 if is_ord else k - 1)
    npar = dfm + k - 1
    chi2 = 2 * (ll - null)
    pv = stats.chi2.sf(chi2, dfm)
    res.num(y=y, model=name, predictors=", ".join(xs), levels=", ".join(levels), base=levels[0], n=len(d), chi2=chi2, df=dfm, p=pv, r2=1 - ll / null, loglik=ll, aic=2 * npar - 2 * ll)
    res.flag(significant=pv < a, ordinal=is_ord)
    slopes = t.iloc[k - 1:] if is_ord else t[t["Term"] != "Intercept"]
    res.table("Coefficients and odds ratios", slopes)
    res.table("Cut points" if is_ord else "Intercepts", (t.iloc[:k - 1] if is_ord else t[t["Term"] == "Intercept"]).iloc[:, :5 if is_ord else 6])
    res.table("Model fit", util.one_row(**{"n": len(d), "Log-likelihood": ll, "Chi-square": chi2, "df": dfm, "p": pv, "McFadden R squared": 1 - ll / null, "AIC": 2 * npar - 2 * ll}))
    res.table("Rows in each category", pd.DataFrame({y: levels, "n": count}))
    if is_ord:
        try:
            free = multinomial().llf
            g, gd = max(0.0, 2 * (free - ll)), len(terms) * (k - 2)
            res.table("Check: is one odds ratio per predictor enough? (approximate)", util.one_row(**{"Chi-square": g, "df": gd, "p": stats.chi2.sf(g, gd)}))
            res.note("The check compares this model with a multinomial one. A small p value suggests that a predictor works differently at different cut points; the multinomial model is then safer.")
        except (AnalysisError, np.linalg.LinAlgError):
            res.note("The check of the proportional odds assumption could not be calculated for these data.")
    if count.min() < 10:
        res.note("At least one category has fewer than ten rows. Its estimates are uncertain.")
    label = list(slopes["Term"]) if is_ord else [f"{c}: {v}" for c, v in zip(slopes[y], slopes["Term"])]
    res.figure("odds", "Odds ratios", reg.forest(label, slopes["Odds ratio"], slopes["OR CI low"], slopes["OR CI high"], f"Odds ratio ({100 * (1 - a):g}% CI, log scale)", 1.0, True))
    return res
