import numpy as np
import pandas as pd
from rda import Result, AnalysisError, multi, reg, theme, util


def run(df, p):
    gr, lb, a = p.get("group") or None, p.get("label") or None, util.alpha_of(p)
    res = Result("Principal component analysis")
    d, cs, X = multi.table(df, p, res, [gr] + ([lb] if lb != gr else []))
    X = multi.scaled(X, p.get("scale", True), res)
    S, V, var = multi.principal(X)
    if S.shape[1] < 2:
        raise AnalysisError("singular", "These columns all carry the same information, so there is only one component.")
    pct, m = 100 * var / var.sum(), min(len(var), 10)
    pcs = [f"PC{i + 1}" for i in range(m)]
    z, names = multi.classes(d[gr], gr, 1, 20, 1) if gr else (np.zeros(len(d), int), ["Samples"])
    res.num(n=len(d), k=len(cs), pc1=pct[0], pc2=pct[1], pc12=pct[:2].sum(), top1=cs[int(np.abs(V[:, 0]).argmax())], over1=int((var > var.sum() / len(cs)).sum()), conf=100 * (1 - a), scaling="each scaled to unit variance" if p.get("scale", True) else "centred but not scaled")
    res.flag(grouped=bool(gr), weak=pct[:2].sum() < 50)
    res.table("Variance explained", pd.DataFrame({"Component": [f"PC{i + 1}" for i in range(len(var))], "Eigenvalue": var, "Variance %": pct, "Cumulative %": np.cumsum(pct)}))
    res.table("Loadings", pd.DataFrame(V[:, :m], columns=pcs).assign(Variable=cs)[["Variable", *pcs]])
    corr = V * np.sqrt(var) / X.std(0, ddof=1)[:, None]
    res.table("Correlation of each variable with the components", pd.DataFrame(corr[:, :m], columns=pcs).assign(Variable=cs)[["Variable", *pcs]])
    names_of = reg.labels(d[lb]).to_numpy() if lb else (d.index + 1).astype(str)
    s = pd.DataFrame(S[:, :m], columns=pcs)
    s.insert(0, "Sample", names_of)
    if gr:
        s.insert(1, "Group", [names[i] for i in z])
    res.table("Scores", s)
    res.note("The direction of a component is arbitrary: another program may show it mirrored, with all its signs reversed.")
    ax_name = [f"PC{i + 1} ({pct[i]:.1f}% of variance)" for i in (0, 1)]
    fig = multi.cloud(S[:, :2], z, names, *ax_name, gr, 1 - a if gr else None)
    ax = fig.axes[0]
    if lb and len(d) <= 60:
        for t, q in zip(names_of, S):
            ax.annotate(str(t), q[:2], xytext=(3, 2), textcoords="offset points", fontsize="x-small")
    ax.axhline(0, color="#bbbbbb", linewidth=0.6, zorder=0)
    ax.axvline(0, color="#bbbbbb", linewidth=0.6, zorder=0)
    res.figure("scores", "Score plot", fig)
    fig, ax = theme.new(4.4, 4)
    big = np.argsort(-(V[:, :2] ** 2 @ var[:2]), kind="stable")[:40]
    for i in big:
        ax.plot([0, V[i, 0]], [0, V[i, 1]], color=theme.COLORS[0], linewidth=1)
        if len(big) <= 30:
            ax.annotate(cs[i], V[i, :2], xytext=(4 if V[i, 0] >= 0 else -4, 3), textcoords="offset points", ha="left" if V[i, 0] >= 0 else "right", fontsize="small")
    ax.scatter(V[big, 0], V[big, 1], s=14, color=theme.COLORS[0], linewidths=0)
    if len(cs) > 40:
        res.note("The loading plot shows the 40 variables that weigh most on the first two components.")
    ax.axhline(0, color="#bbbbbb", linewidth=0.6, zorder=0)
    ax.axvline(0, color="#bbbbbb", linewidth=0.6, zorder=0)
    ax.margins(0.32, 0.18)
    ax.set_xlabel(f"Loading on {ax_name[0]}")
    ax.set_ylabel(f"Loading on {ax_name[1]}")
    res.figure("loadings", "Loading plot", fig)
    fig, ax = theme.new()
    at = np.arange(1, min(len(var), 20) + 1)
    ax.bar(at, pct[:20], color=theme.COLORS[0], alpha=0.6, label="Each component")
    ax.plot(at, np.cumsum(pct)[:20], color=theme.COLORS[1], marker="o", markersize=4, label="Cumulative")
    ax.xaxis.get_major_locator().set_params(integer=True)
    ax.set_ylim(0, 104)
    ax.set_xlabel("Component")
    ax.set_ylabel("Variance %")
    ax.legend()
    res.figure("scree", "Scree plot", fig)
    return res
