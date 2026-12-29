import warnings
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import optimize, special, stats
from rda import Result, AnalysisError, data, reg, theme, util


def loglik(y, mu, theta):
    return stats.poisson.logpmf(y, mu).sum() if theta is None else stats.nbinom.logpmf(y, theta, theta / (theta + mu)).sum()


def glm(y, X, off, theta):
    fam = sm.families.Poisson() if theta is None else sm.families.NegativeBinomial(alpha=1 / theta)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        f = sm.GLM(y, X, family=fam, offset=off).fit(maxiter=200, tol=1e-13)
    if not np.isfinite(f.params).all() or np.abs(f.params).max() > 500:
        raise AnalysisError("no_fit", "The model could not be fitted. A category with only zero counts can cause this.")
    return f


def negbin(y, X, off):
    """Finds the dispersion where the likelihood is flat, refitting the coefficients each time."""
    def slope(lt):
        t = np.exp(lt)
        mu = np.asarray(glm(y, X, off, t).fittedvalues)
        return t * (special.digamma(y + t) - special.digamma(t) + lt + 1 - np.log(t + mu) - (y + t) / (mu + t)).sum()
    lo, hi = -5.0, 9.0
    if slope(lo) <= 0 or slope(hi) >= 0:
        raise AnalysisError("no_overdispersion", "These counts are not more variable than a Poisson model allows, so the negative binomial model does not apply. Please choose Poisson.")
    theta = float(np.exp(optimize.brentq(slope, lo, hi, xtol=1e-11, rtol=1e-13)))
    return glm(y, X, off, theta), theta


def run(df, p):
    nb = p.get("model", "poisson") == "negbin"
    name = "negative binomial" if nb else "Poisson"
    res = Result(f"{name[0].upper()}{name[1:]} regression (log link, maximum likelihood)")
    y, xs, e, a = p["y"], reg.names(p, "predictors"), p.get("exposure") or None, util.alpha_of(p)
    d = data.complete(df, [y, *xs] + ([e] if e else []), res, [y] + ([e] if e else []))
    Y = d[y].to_numpy(float)
    if (Y < 0).any() or (Y % 1 != 0).any():
        raise AnalysisError("not_count", f"'{y}' must hold whole numbers from zero up.")
    if len(np.unique(Y)) < 2:
        raise AnalysisError("constant", f"'{y}' has the same value in every row.")
    if e and (d[e] <= 0).any():
        raise AnalysisError("exposure", f"'{e}' must be above zero in every row.")
    off = np.log(d[e].to_numpy(float)) if e else np.zeros(len(d))
    X, _ = reg.design(d, xs, res)
    M, one = X.to_numpy(), np.ones((len(d), 1))
    pois = glm(Y, M, off, None)
    f, theta = negbin(Y, M, off) if nb else (pois, None)
    f0, t0 = negbin(Y, one, off) if nb else (glm(Y, one, off, None), None)
    ll, ll0 = loglik(Y, f.fittedvalues, theta), loglik(Y, f0.fittedvalues, t0)
    k = X.shape[1] - 1
    chi2 = 2 * (ll - ll0)
    pv = stats.chi2.sf(chi2, k)
    aic = 2 * (k + 1 + nb) - 2 * ll
    spread = pois.pearson_chi2 / pois.df_resid
    b, se = np.asarray(f.params), np.sqrt(np.diag(np.linalg.inv((M * (f.fittedvalues / (1 + f.fittedvalues / theta if nb else 1))[:, None]).T @ M)))
    z, h = b / se, stats.norm.ppf(1 - a / 2) * se
    t = pd.DataFrame({"Term": list(X.columns), "Coefficient": b, "SE": se, "z": z, "p": 2 * stats.norm.sf(np.abs(z)), "Rate ratio": np.exp(b), "RR CI low": np.exp(b - h), "RR CI high": np.exp(b + h)})
    res.num(y=y, model=name, predictors=", ".join(xs), exposure=e or "", n=len(d), chi2=chi2, df=k, p=pv, aic=aic, loglik=ll, theta=theta, dispersion=spread)
    res.flag(significant=pv < a, over=not nb and spread > 1.5, offset=bool(e))
    res.table("Coefficients and rate ratios", t)
    res.table("Model fit", util.one_row(**{"n": len(d), "Log-likelihood": ll, "Chi-square": chi2, "df": k, "p": pv, "AIC": aic, **({"Theta": theta} if nb else {})}))
    if nb:
        lr = 2 * (ll - loglik(Y, pois.fittedvalues, None))
        res.table("Check: is a Poisson model enough?", util.one_row(**{"Chi-square": lr, "p": stats.chi2.sf(lr, 1) / 2, "Poisson dispersion": spread}))
    else:
        res.table("Check: are the counts too variable for Poisson?", util.one_row(**{"Pearson chi-square": pois.pearson_chi2, "df": pois.df_resid, "Dispersion": spread}))
        res.note("The dispersion should be close to 1. Values well above 1 mean the counts vary more than a Poisson model allows.")
    v = t.iloc[1:]
    res.figure("rates", "Rate ratios", reg.forest(list(v["Term"]), v["Rate ratio"], v["RR CI low"], v["RR CI high"], f"Rate ratio ({100 * (1 - a):g}% CI, log scale)", 1.0, True))
    top = int(min(Y.max(), 60))
    at = np.arange(top + 1)
    mu = np.asarray(f.fittedvalues)
    want = [np.sum(stats.nbinom.pmf(i, theta, theta / (theta + mu)) if nb else stats.poisson.pmf(i, mu)) for i in at]
    fig, ax = theme.new(4.8)
    ax.bar(at, [(Y == i).sum() for i in at], color=theme.COLORS[0], alpha=0.5, width=0.8, label="Observed")
    ax.plot(at, want, color=theme.COLORS[1], label="Expected from the model")
    ax.set_xlabel(y)
    ax.set_ylabel("Number of rows")
    ax.legend()
    res.figure("counts", "Observed and expected counts", fig)
    return res
