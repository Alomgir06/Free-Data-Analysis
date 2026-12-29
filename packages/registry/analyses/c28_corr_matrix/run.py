from itertools import combinations
import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, reg, theme, util


def run(df, p):
    m = "Spearman" if p.get("method") == "spearman" else "Pearson"
    res = Result(f"{m} correlation matrix, two-sided")
    v, a, adj = reg.names(p, "values", "numeric", 2), util.alpha_of(p), p.get("adjust", "holm")
    d = data.complete(df, v, res, v).astype(float)
    n, k = len(d), len(v)
    if n < 4:
        raise AnalysisError("too_few_rows", "At least four rows complete for every chosen column are needed.")
    flat = [c for c in v if d[c].nunique() < 2]
    if flat:
        raise AnalysisError("constant", f"'{flat[0]}' has the same value in every row used.")
    r = np.corrcoef((d.rank() if m == "Spearman" else d).to_numpy().T)
    pairs = list(combinations(range(k), 2))
    rs = np.array([r[i, j] for i, j in pairs])
    raw = 2 * stats.t.sf(np.abs(rs) * np.sqrt((n - 2) / np.maximum(1 - rs ** 2, 1e-300)), n - 2)
    pa = raw if adj == "none" else util.adjust(raw, adj)
    top = int(np.argmax(np.abs(rs)))
    name = "not corrected for multiple tests" if adj == "none" else f"{util.ADJ[adj]} correction"
    res.num(n=n, k=k, pairs=len(pairs), k_sig=int((pa < a).sum()), alpha=a, adjust_name=name, method_name=m, top_x=v[pairs[top][0]], top_y=v[pairs[top][1]], top_r=rs[top])
    res.table("Correlation matrix", pd.DataFrame(r, columns=v).assign(**{"": v})[["", *v]])
    t = pd.DataFrame({"Variable 1": [v[i] for i, _ in pairs], "Variable 2": [v[j] for _, j in pairs], "r": rs, "p": raw})
    if adj != "none":
        t["Adjusted p"] = pa
    res.table("Each pair", t)
    if adj == "none" and len(pairs) > 1:
        res.note("With many pairs, some small p values appear by chance alone. A correction for the number of pairs is usually expected.")
    size = max(3.6, 0.62 * k + 1.6)
    fig, ax = theme.new(size + 0.6, size)
    im = ax.imshow(r, cmap="RdBu_r", vmin=-1, vmax=1)
    for i in range(k):
        for j in range(k):
            ax.text(j, i, f"{r[i, j]:.2f}", ha="center", va="center", fontsize="small", color="white" if abs(r[i, j]) > 0.6 else "black")
    ax.set_xticks(range(k), v, rotation=45, ha="right")
    ax.set_yticks(range(k), v)
    ax.spines[:].set_visible(False)
    fig.colorbar(im, ax=ax, shrink=0.8, label=f"{m} r")
    res.figure("heatmap", "Correlation heatmap", fig)
    return res
