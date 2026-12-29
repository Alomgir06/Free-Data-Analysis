import warnings
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from rda import Result, AnalysisError, data, reg, theme, util


def run(df, p):
    res = Result("Binary logistic regression (maximum likelihood)")
    y, xs, a = p["y"], reg.names(p, "predictors"), util.alpha_of(p)
    d = data.complete(df, [y, *xs], res)
    whole = pd.api.types.is_numeric_dtype(d[y]) and (d[y] % 1 == 0).all()
    s = d[y].astype(int).astype(str) if whole else d[y].astype(str)
    levels = sorted(s.unique())
    if len(levels) != 2:
        raise AnalysisError("two_values", f"The outcome needs exactly two different values; '{y}' has {len(levels)}.")
    event = str(p.get("event") or "").strip() or levels[1]
    if event not in levels:
        raise AnalysisError("event", f"The event must be one of the two values in '{y}': {levels[0]} or {levels[1]}.")
    Y = (s == event).astype(float)
    X, _ = reg.design(d, xs, res)
    # Fitted on standardised columns for a stable search, then returned to the original units.
    m, sd = X.mean(), X.std(ddof=0)
    m["Intercept"], sd["Intercept"] = 0.0, 1.0
    apart = AnalysisError("separation", "The predictors split the two outcomes perfectly or almost perfectly, so odds ratios cannot be estimated. More data or fewer predictors are needed.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            f = sm.Logit(Y, (X - m) / sd).fit(disp=0, method="newton", maxiter=200, tol=1e-12)
    except (np.linalg.LinAlgError, sm.tools.sm_exceptions.PerfectSeparationError):
        raise apart
    fitted = np.asarray(f.predict())
    if not f.mle_retvals["converged"] or np.abs(f.params.to_numpy()[1:]).max() > 30 or ((fitted < 1e-8) | (fitted > 1 - 1e-8)).any():
        raise apart
    back = np.diag(1 / sd.to_numpy())
    back[0, 1:] = -(m / sd).to_numpy()[1:]
    b, se = back @ f.params.to_numpy(), np.sqrt(np.diag(back @ f.cov_params().to_numpy() @ back.T))
    z = b / se
    h, pz = stats.norm.ppf(1 - a / 2) * se, 2 * stats.norm.sf(np.abs(z))
    conf = f"{100 * (1 - a):g}%"
    t = pd.DataFrame({"Term": list(X.columns), "Coefficient": b, "SE": se, "z": z, "p": pz, "Odds ratio": np.exp(b), "OR CI low": np.exp(b - h), "OR CI high": np.exp(b + h)})
    n1 = int(Y.sum())
    n0 = len(Y) - n1
    auc = (stats.rankdata(np.round(fitted, 12))[Y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
    res.num(y=y, event=event, predictors=", ".join(xs), n=len(d), events=n1, chi2=f.llr, df=f.df_model, p=f.llr_pvalue, r2=f.prsquared, auc=auc, aic=f.aic, loglik=f.llf)
    res.flag(significant=f.llr_pvalue < a)
    res.table("Coefficients and odds ratios", t)
    res.table("Model fit", util.one_row(**{"n": len(d), "Events": n1, "Log-likelihood": f.llf, "Chi-square": f.llr, "df": f.df_model, "p": f.llr_pvalue, "McFadden R squared": f.prsquared, "AIC": f.aic, "AUC": auc}))
    if min(n1, n0) < 10 * f.df_model:
        res.note("There are fewer than ten events, or non-events, per coefficient. Odds ratios can then be too large and the intervals unreliable.")
    res.note("The AUC is measured on the same rows the model was fitted to, so it will usually be lower in new data.")
    k = t.iloc[1:]
    res.figure("odds", "Odds ratios", reg.forest(list(k["Term"]), k["Odds ratio"], k["OR CI low"], k["OR CI high"], f"Odds ratio ({conf} CI, log scale)", 1.0, True))
    cut = np.r_[np.inf, np.unique(np.round(fitted, 12))[::-1]]
    fr = np.round(fitted, 12)
    fig, ax = theme.new(3.8, 3.6)
    ax.plot([(fr[Y == 0] >= c).mean() for c in cut], [(fr[Y == 1] >= c).mean() for c in cut], color=theme.COLORS[0])
    ax.plot([0, 1], [0, 1], color="black", linewidth=0.8, linestyle="--")
    ax.set_xlabel("1 - specificity")
    ax.set_ylabel("Sensitivity")
    res.figure("roc", "ROC curve", fig)
    return res
