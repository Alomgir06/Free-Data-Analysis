import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from scipy.cluster import hierarchy as h
from scipy.spatial.distance import pdist, squareform
from rda import Result, AnalysisError, multi, reg, theme

NAME = {"euclidean": "Euclidean", "manhattan": "Manhattan", "correlation": "correlation (1 - r)"}


def gaps(X, how):
    if how == "correlation" and (X.std(1) <= 1e-12 * np.abs(X).max()).any():
        raise AnalysisError("flat_rows", "A sample has the same value everywhere, so its correlation with others cannot be calculated. Please choose another distance.")
    return np.maximum(pdist(X, {"manhattan": "cityblock"}.get(how, how)), 0)


def tree(ax, link, n, side):
    """Draws the joins next to the heatmap; `side` is 'left' or 'top'."""
    t = h.dendrogram(link, no_plot=True)
    at, up = (np.array(t["icoord"]) - 5) / 10, np.array(t["dcoord"])
    line = np.stack([up, at] if side == "left" else [at, up], axis=-1)
    ax.add_collection(LineCollection(line, colors="black", linewidths=0.8))
    top = up.max() * 1.03 or 1
    (ax.set_xlim if side == "left" else ax.set_ylim)(*((top, 0) if side == "left" else (0, top)))
    (ax.set_ylim if side == "left" else ax.set_xlim)(*((n - 0.5, -0.5) if side == "left" else (-0.5, n - 0.5)))
    ax.set_xticks([])
    ax.set_yticks([])
    ax.spines[:].set_visible(False)


def run(df, p):
    lb, how, link = p.get("label") or None, p.get("distance", "euclidean"), p.get("linkage", "ward")
    if link == "ward" and how != "euclidean":
        raise AnalysisError("ward", "Ward's method needs Euclidean distances. Please choose average or complete linkage, or the Euclidean distance.")
    res = Result("Hierarchical cluster analysis")
    d, cs, X = multi.table(df, p, res, [lb], most=2000)
    Z = multi.scaled(X, p.get("scale", True), res)
    n, k = Z.shape
    if how == "correlation" and k < 3:
        raise AnalysisError("too_few_columns", "The correlation distance needs at least three measurements.")
    D = gaps(Z, how)
    if D.max() == 0:
        raise AnalysisError("no_variation", "All samples are identical.")
    L = h.linkage(D, link)
    full = squareform(D)
    cut = lambda c: h.cut_tree(L, c)[:, 0]
    want = int(float(p.get("clusters", 0) or 0))
    if want == 1 or want >= n:
        raise AnalysisError("cluster_count", f"The number of clusters must be between 2 and {n - 1}, or 0.")
    tried = {c: multi.silhouette(full, cut(c)).mean() for c in range(2, min(10, n - 1) + 1)}
    c = want or max(tried, key=tried.get)
    z = multi.by_size(cut(c))
    sil = multi.silhouette(full, z)
    names = reg.labels(d[lb]).to_numpy() if lb else (d.index + 1).astype(str).to_numpy()
    res.num(n=n, k=k, clusters=c, largest=int((z == 0).sum()), sil=sil.mean(), coph=np.corrcoef(h.cophenet(L), D)[0, 1], dist_name=NAME[how], link_name={"ward": "Ward"}.get(link, link), scaling="after scaling every column to unit variance" if p.get("scale", True) else "without scaling")
    res.flag(chosen=not want, weak=sil.mean() < 0.25)
    res.table("Clusters", pd.DataFrame([{"Cluster": i + 1, "Samples": int((z == i).sum()), "Silhouette": sil[z == i].mean(), **{f"Mean {v}": X[z == i, j].mean() for j, v in enumerate(cs)}} for i in range(c)]))
    leaves = h.leaves_list(L)
    res.table("Samples in the order of the heatmap", pd.DataFrame({"Sample": names[leaves], "Cluster": z[leaves] + 1, "Silhouette": sil[leaves]}))
    res.table("Silhouette by number of clusters", pd.DataFrame({"Clusters": list(tried), "Mean silhouette": list(tried.values())}))
    res.table("Joins", pd.DataFrame({"Step": range(1, n), "Height": L[:, 2], "Samples joined": L[:, 3].astype(int)}))
    turn = p.get("columns", True) and k > 2
    CL = None
    if turn:
        C = Z.T
        CL = h.linkage(gaps(C, how), link)
        res.step("Reordered the measurements with the same distance and linkage.")
    order = h.leaves_list(CL) if turn else np.arange(k)
    H = Z[leaves][:, order]
    show = n <= 80
    fig, axs = theme.new(min(12, max(4.6, 0.45 * k + 3)), min(12, max(3.6, (0.15 if show else 0.02) * n + 1.6)), nrows=2, ncols=3, gridspec_kw={"width_ratios": [0.8, max(2.5, 0.45 * k), 0.12], "height_ratios": [0.5 if turn else 0.02, max(2.4, 0.15 * min(n, 60))]})
    fig.delaxes(axs[0, 0])
    fig.delaxes(axs[0, 2])
    ax = axs[1, 1]
    if p.get("scale", True):
        top = np.abs(H).max()
        im = ax.imshow(H, cmap="RdBu_r", vmin=-top, vmax=top, aspect="auto", interpolation="nearest")
    else:
        im = ax.imshow(H, cmap="viridis", aspect="auto", interpolation="nearest")
    for i in np.flatnonzero(np.diff(z[leaves])):
        ax.axhline(i + 0.5, color="white", linewidth=2.5)
    ax.spines[:].set_visible(False)
    long = max(len(cs[i]) for i in order) > 6 or k > 12
    ax.set_xticks(range(k), [cs[i] for i in order], rotation=45 if long else 0, ha="right" if long else "center")
    ax.yaxis.tick_right()
    if show:
        ax.set_yticks(range(n), names[leaves], fontsize="small" if n < 30 else "xx-small")
    else:
        ax.set_yticks([])
        res.note("Sample names are not drawn when there are more than 80; the table lists them in order.")
    ax.tick_params(length=0)
    tree(axs[1, 0], L, n, "left")
    if turn:
        tree(axs[0, 1], CL, k, "top")
    else:
        fig.delaxes(axs[0, 1])
    fig.colorbar(im, cax=axs[1, 2], label="Scaled value (SD)" if p.get("scale", True) else "Value")
    res.figure("heatmap", "Clustered heatmap", fig)
    return res
