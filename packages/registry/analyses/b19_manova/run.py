import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, theme, util


def run(df, p):
    res = Result("One-way MANOVA")
    cols, g, a = p["values"], p["group"], util.alpha_of(p)
    if len(cols) < 2:
        raise AnalysisError("few_columns", "Choose at least two outcome columns.")
    d = data.complete(df, [g] + cols, res, cols)
    Y, grp = d[cols].astype(float).to_numpy(), d[g].astype(str).to_numpy()
    names = np.unique(grp)
    n, q, k = len(Y), len(cols), len(names)
    if k < 2 or n - k < q:
        raise AnalysisError("group_size", "There are too few rows for this many outcomes and groups.")
    M = Y.mean(0)
    H = sum((grp == l).sum() * np.outer(Y[grp == l].mean(0) - M, Y[grp == l].mean(0) - M) for l in names)
    E = sum((Y[grp == l] - Y[grp == l].mean(0)).T @ (Y[grp == l] - Y[grp == l].mean(0)) for l in names)
    if np.linalg.matrix_rank(E) < q:
        raise AnalysisError("collinear", "Some outcomes are exact combinations of others. Remove one of them.")
    e = np.clip(np.sort(np.linalg.eigvals(np.linalg.solve(E, H)).real)[::-1], 0, None)
    vh, ve = k - 1, n - k
    s, m, N = min(q, vh), (abs(q - vh) - 1) / 2, (ve - q - 1) / 2
    V, W, T, R = (e / (1 + e)).sum(), np.prod(1 / (1 + e)), e.sum(), e[0]
    rows = []

    def add(name, stat, F, d1, d2):
        rows.append({"Statistic": name, "Value": stat, "Approx. F": F, "df1": d1, "df2": d2, "p": stats.f.sf(F, d1, d2)})
    t1, t2 = 2 * m + s + 1, 2 * N + s + 1
    add("Pillai's trace", V, t2 / t1 * V / (s - V), s * t1, s * t2)
    z = q * q + vh * vh - 5
    t = np.sqrt((q * q * vh * vh - 4) / z) if z > 0 else 1.0
    r, u = ve - (q - vh + 1) / 2, (q * vh - 2) / 4
    L = W ** (1 / t)
    add("Wilks' lambda", W, (1 - L) / L * (r * t - 2 * u) / (q * vh), q * vh, r * t - 2 * u)
    add("Hotelling-Lawley trace", T, 2 * (s * N + 1) * T / (s * s * t1), s * t1, 2 * (s * N + 1))
    b = max(q, vh)
    add("Roy's largest root (upper bound)", R, R * (ve - b + vh) / b, b, ve - b + vh)
    f = rows[0]
    res.num(group=g, n=n, k=k, q=q, pillai=V, wilks=W, hotelling=T, roy=R, F=f["Approx. F"], df1=f["df1"], df2=f["df2"], p=f["p"],
            p_wilks=rows[1]["p"], p_hotelling=rows[2]["p"], F_wilks=rows[1]["Approx. F"], eta_p=V / s)
    res.flag(significant=f["p"] < a)
    res.table("MANOVA", pd.DataFrame(rows))
    uni = [stats.f_oneway(*[Y[grp == l, i] for l in names]) for i in range(q)]
    res.table("Follow-up one-way ANOVAs (Holm-adjusted)", pd.DataFrame({"Outcome": cols, "F": [x.statistic for x in uni], "df1": vh, "df2": ve,
              "p": [x.pvalue for x in uni], "Adjusted p": util.adjust([x.pvalue for x in uni], "holm")}))
    fig, ax = theme.new(max(4.4, 1.2 * q + 1.5))
    z = (Y - M) / Y.std(0, ddof=1)
    for i, l in enumerate(names):
        ax.errorbar(np.arange(q) + (i - (k - 1) / 2) * 0.12, z[grp == l].mean(0), yerr=z[grp == l].std(0, ddof=1), marker="o", ls="", capsize=3, label=l)
    ax.axhline(0, color="#999999", lw=0.8)
    ax.set_xticks(range(q), cols)
    ax.set_ylabel("Standardised value (mean, SD)")
    ax.legend(title=g)
    res.figure("profile", "Group profile across outcomes", fig)
    return res
