import numpy as np
import pandas as pd
from rda import Result, survey, theme, util


def run(df, p):
    res = Result("Harman's single-factor test, unrotated")
    d = survey.items(df, p, res, 4)
    n, k = d.shape
    R = survey.correlation(d)
    e = np.linalg.eigvalsh(R)[::-1]
    L = survey.ml_factors(R, 1)[0]
    first, ml = 100 * e[0] / k, 100 * (L ** 2).sum() / k
    res.num(first=first, ml=ml, over1=int((e > 1).sum()), k=k, n=n)
    res.flag(over=first > 50)
    res.table("Share of one factor", pd.DataFrame([{"Method": "Principal component (usual report)", "Variance %": first}, {"Method": "One common factor, maximum likelihood", "Variance %": ml}]))
    res.table("Components", pd.DataFrame({"Component": range(1, k + 1), "Eigenvalue": e, "Variance %": 100 * e / k, "Cumulative %": 100 * np.cumsum(e) / k}))
    res.note("Reviewers often expect more than this test. Planning the study well (separate sources or times, anonymous answers) and a marker variable or common latent factor are stronger.")
    fig, ax = theme.new(max(4.2, 0.3 * k + 1))
    ax.bar(range(1, k + 1), 100 * e / k, color=theme.COLORS[0], alpha=0.6)
    ax.axhline(50, color="black", linewidth=0.8, linestyle="--")
    ax.set_xlabel("Component")
    ax.set_ylabel("Variance %")
    res.figure("share", "Variance of each component", fig)
    return res
