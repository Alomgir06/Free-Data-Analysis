import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, reg, survey, theme, util


def run(df, p):
    a, turn = util.alpha_of(p), p.get("rotation", "promax")
    res = Result("Exploratory factor analysis, maximum likelihood")
    d = survey.items(df, p, res, 4)
    cs, (n, k) = list(d), d.shape
    if n <= k:
        raise AnalysisError("too_few_rows", f"More complete rows than items are needed; there are {n} rows and {k} items.")
    R = survey.correlation(d)
    eig = np.linalg.eigvalsh(R)[::-1]
    m = int(float(p.get("factors", 0) or 0)) or max(1, int((eig > 1).sum()))
    dof = ((k - m) ** 2 - k - m) // 2
    if dof < 0:
        raise AnalysisError("factor_count", f"{m} factors are too many for {k} items.")
    inv = np.linalg.inv(R)
    P = -inv / np.sqrt(np.outer(np.diag(inv), np.diag(inv)))
    off = ~np.eye(k, dtype=bool)
    r2, q2 = np.where(off, R, 0) ** 2, np.where(off, P, 0) ** 2
    kmo, msa = r2.sum() / (r2.sum() + q2.sum()), r2.sum(0) / (r2.sum(0) + q2.sum(0))
    bx, bd = -(n - 1 - (2 * k + 5) / 6) * np.linalg.slogdet(R)[1], k * (k - 1) // 2
    bp = stats.chi2.sf(bx, bd)
    L, psi, miss = survey.ml_factors(R, m)
    phi = None
    if m > 1 and turn == "varimax":
        L = survey.tidy(survey.varimax(L))
    elif m > 1 and turn == "promax":
        L, phi = survey.tidy(*survey.promax(L))
    named = [f"Factor {i + 1}" for i in range(m)]
    h2 = 1 - psi
    res.num(n=n, k=k, m=m, kmo=kmo, bartlett=bx, bartlett_df=bd, bartlett_p=bp, explained=100 * h2.sum() / k, rotation=turn if m > 1 else "no")
    res.flag(suitable=kmo >= 0.6 and bp < a, counted=not float(p.get("factors", 0) or 0))
    res.table("Suitability", util.one_row(**{"KMO": kmo, "Bartlett chi-square": bx, "df": bd, "p": bp}))
    res.table("Loadings", pd.DataFrame(L, columns=named).assign(Item=cs, Communality=h2, Uniqueness=psi, KMO=msa)[["Item", *named, "Communality", "Uniqueness", "KMO"]])
    res.table("Eigenvalues", pd.DataFrame({"Number": range(1, k + 1), "Eigenvalue": eig, "Variance %": 100 * eig / k, "Cumulative %": 100 * np.cumsum(eig) / k}))
    ss = (L ** 2).sum(0)
    if phi is None:
        res.table("Variance of each factor", pd.DataFrame({"Factor": named, "Sum of squared loadings": ss, "Variance %": 100 * ss / k}))
    else:
        res.table("Correlations between factors", pd.DataFrame(phi, columns=named).assign(Factor=named)[["Factor", *named]])
    if dof > 0:
        x = (n - 1 - (2 * k + 5) / 6 - 2 * m / 3) * miss
        res.table("Test: are this many factors enough?", util.one_row(**{"Chi-square": x, "df": dof, "p": stats.chi2.sf(x, dof)}))
        res.note("With a large sample the test of enough factors is almost always significant, so do not add factors for that reason alone.")
    if (psi < 0.006).any():
        res.note("An item has almost no unique variance (a Heywood case). The solution is unreliable; try fewer factors or leave that item out.")
    if n < 100 or n < 5 * k:
        res.note("The sample is small for factor analysis. At least 100 people and five per item are usually advised.")
    fig, ax = theme.new()
    ax.plot(range(1, k + 1), eig, marker="o", markersize=4, color=theme.COLORS[0])
    ax.axhline(1, color="black", linewidth=0.8, linestyle="--")
    ax.set_xlabel("Number of the factor")
    ax.set_ylabel("Eigenvalue")
    res.figure("scree", "Scree plot", fig)
    res.figure("loadings", "Loadings", theme.heat(L, cs, named, "Loading", cmap="RdBu_r", lo=-1, hi=1))
    return res
