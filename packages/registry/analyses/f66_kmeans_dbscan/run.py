import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from rda import Result, AnalysisError, multi, theme


def polish(X, z, k):
    """Hartigan's step: moves single samples for as long as that lowers the variation within clusters."""
    z = z.copy()
    for _ in range(1000):
        size = np.bincount(z, minlength=k)
        C = np.array([X[z == j].mean(0) for j in range(k)])
        D = cdist(X, C, "sqeuclidean")
        i = np.arange(len(X))
        gain = np.where(size[z] > 1, size[z] / np.maximum(size[z] - 1, 1), 0) * D[i, z]
        cost = D * size / (size + 1)
        cost[i, z] = np.inf
        best = (gain[:, None] - cost).max(1)
        q = int(best.argmax())
        if best[q] <= 1e-10:
            break
        z[q] = cost[q].argmin()
    return ((X - np.array([X[z == j].mean(0) for j in range(k)])[z]) ** 2).sum(), z


def kmeans(X, k, seed, starts=50):
    """Lloyd's method from many spread-out starts, then Hartigan's refinement of the best five."""
    rng, ends = np.random.default_rng(seed), {}
    for _ in range(starts):
        C = X[[rng.integers(len(X))]]
        while len(C) < k:
            near = cdist(X, C, "sqeuclidean").min(1)
            C = np.vstack([C, X[rng.choice(len(X), p=near / near.sum())]])
        z = None
        for _ in range(300):
            D = cdist(X, C, "sqeuclidean")
            new = D.argmin(1)
            for j in set(range(k)) - set(new):  # an empty cluster takes the worst-placed sample
                q = D[range(len(X)), new].argmax()
                new[q] = j
                D[q] = 0
            if z is not None and (new == z).all():
                break
            z = new
            C = np.array([X[z == j].mean(0) for j in range(k)])
        ends[round(float(((X - C[z]) ** 2).sum()), 9)] = z
    return min((polish(X, ends[c], k) for c in sorted(ends)[:5]), key=lambda r: r[0])


def dbscan(D, eps, least):
    near = D <= eps
    core = near.sum(1) >= least
    z, c = np.full(len(D), -1), 0
    for i in np.flatnonzero(core):
        if z[i] >= 0:
            continue
        z[i], todo = c, [i]
        while todo:
            q = np.flatnonzero(near[todo.pop()] & (z < 0))
            z[q] = c
            todo += list(q[core[q]])
        c += 1
    return z, core


def bend(v):
    """The point of a rising curve that lies furthest below the straight line between its ends."""
    x = np.linspace(0, 1, len(v))
    return float(v[int(np.argmax(v[0] + (v[-1] - v[0]) * x - v))])


def run(df, p):
    how, seed = p.get("method", "kmeans"), int(p.get("seed", 1))
    res = Result("K-means clustering" if how == "kmeans" else "DBSCAN clustering")
    d, cs, X = multi.table(df, p, res, rows=5, most=4000)
    Z = multi.scaled(X, p.get("scale", True), res)
    n, D = len(Z), cdist(Z, Z)
    ask, eps, least = int(float(p.get("k", 0) or 0)), float(p.get("eps", 0) or 0), int(p.get("minpts", 5))
    extra = {}
    if how == "kmeans":
        same = len(np.unique(Z, axis=0))
        if ask == 1 or ask >= same:
            raise AnalysisError("cluster_count", f"The number of clusters must be between 2 and {same - 1}, or 0.")
        tried = []
        for c in range(1, min(10, same - 1) + 1):
            cost, z = kmeans(Z, c, seed, 20) if c > 1 else (((Z - Z.mean(0)) ** 2).sum(), None)
            tried.append({"Clusters": c, "Variation within clusters": cost, "Mean silhouette": multi.silhouette(D, z).mean() if c > 1 else None})
        t = pd.DataFrame(tried)
        if len(t) < 2:
            raise AnalysisError("no_variation", "There are too few different samples to form clusters.")
        c = ask or int(t["Clusters"][t["Mean silhouette"].astype(float).idxmax()])
        cost, z = kmeans(Z, c, seed)
        res.step(f"Kept the best of 50 random starts (seed {seed}).")
        extra = dict(within=cost, between=100 * (1 - cost / t["Variation within clusters"][0]))
    else:
        if least > n:
            raise AnalysisError("minpts", f"There are only {n} samples; please ask for fewer in a dense area.")
        kd = np.sort(np.sort(D, axis=1)[:, least - 1])
        if not eps:
            eps = bend(kd)
            res.step(f"Took the neighbour distance {eps:.6g} from the bend in the sorted distances to the {least}th nearest sample, counting the sample itself.")
        if eps <= 0:
            raise AnalysisError("eps", "Many samples are identical, so no distance could be suggested. Please type one.")
        z, core = dbscan(D, eps, least)
        extra = dict(eps=eps, minpts=least)
    z = multi.by_size(z)
    c, inside = z.max() + 1, z >= 0
    sil = np.full(n, np.nan)
    if c > 1:
        sil[inside] = multi.silhouette(D[np.ix_(inside, inside)], z[inside])
    mean = float(np.nanmean(sil)) if c > 1 else None
    res.num(n=n, k=len(cs), clusters=int(c), noise=int((~inside).sum()), sil=mean, scaling="after scaling every column to unit variance" if p.get("scale", True) else "without scaling", **extra)
    res.flag(density=how == "dbscan", found=c > 1, weak=mean is not None and mean < 0.25, chosen_k=how == "kmeans" and not ask, chosen_eps=how == "dbscan" and not float(p.get("eps", 0) or 0))
    parts = [("Cluster " + str(i + 1), z == i) for i in range(c)] + ([("No cluster", ~inside)] if not inside.all() else [])
    res.table("Clusters", pd.DataFrame([{"Cluster": k, "Samples": int(m.sum()), "Silhouette": np.nan if np.isnan(sil[m]).all() else np.nanmean(sil[m]), **{f"Mean {v}": X[m, j].mean() for j, v in enumerate(cs)}} for k, m in parts]))
    if how == "kmeans":
        res.table("Choosing the number of clusters", t)
    res.table("Cluster of every sample", pd.DataFrame({"Row": d.index + 1, "Cluster": [str(v + 1) if v >= 0 else "none" for v in z], "Silhouette": sil}))
    if how == "dbscan":
        res.note("The result depends strongly on the neighbour distance. Try values around the bend in the second figure and report the one you used.")
        if c > 1:
            res.note("Silhouettes favour round clusters and leave out unassigned samples, so they say little about long or curved DBSCAN clusters.")
    xy, xl, yl = multi.plane(Z, [f"{v} (SD)" if p.get("scale", True) else v for v in cs])
    res.figure("clusters", "Clusters", multi.cloud(np.asarray(xy), z, [f"Cluster {i + 1}" for i in range(c)], xl, yl))
    fig, ax = theme.new()
    if how == "kmeans":
        ax.plot(t["Clusters"][1:], t["Mean silhouette"][1:].astype(float), color=theme.COLORS[0], marker="o", markersize=4)
        ax.axvline(c, color="black", linewidth=0.8, linestyle="--")
        ax.set_xlabel("Number of clusters")
        ax.set_ylabel("Mean silhouette width")
    else:
        ax.plot(range(1, n + 1), kd, color=theme.COLORS[0])
        ax.axhline(eps, color="black", linewidth=0.8, linestyle="--")
        ax.set_xlabel("Samples, sorted")
        ax.set_ylabel(f"Distance to {least}th nearest sample")
    res.figure("choice", "Choosing the setting", fig)
    return res
