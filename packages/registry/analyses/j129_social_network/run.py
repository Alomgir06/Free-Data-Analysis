import networkx as nx
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from scipy.sparse.csgraph import shortest_path
from rda import Result, AnalysisError, data, text, theme


def run(df, p):
    s, t, w, directed = p["source"], p["target"], p.get("weight") or None, bool(p.get("directed"))
    res = Result("Social network analysis")
    d = data.complete(df, [s, t] + ([w] if w else []), res, [w] if w else [])
    if w and (d[w] <= 0).any():
        raise AnalysisError("weight", f"'{w}' must hold numbers above zero. Remove rows with a strength of zero, as they are not ties.")
    name = lambda v: str(int(v)) if isinstance(v, float) and v.is_integer() else str(v).strip()
    G, loops, again = nx.DiGraph() if directed else nx.Graph(), 0, 0
    for a, b, k in zip(d[s], d[t], d[w] if w else [1.0] * len(d)):
        a, b = name(a), name(b)
        G.add_node(a)
        G.add_node(b)
        if a == b:
            loops += 1
        elif G.has_edge(a, b):
            again += 1
            G[a][b]["weight"] += float(k) if w else 0
        else:
            G.add_edge(a, b, weight=float(k))
    n, m = G.number_of_nodes(), G.number_of_edges()
    if loops:
        res.step(f"Left out {loops} ties of a member with itself.")
    if again:
        res.step(f"{again} rows repeat a tie already listed" + ("; their strengths were added up." if w else " and were counted once."))
    if n < 3 or m < 2:
        raise AnalysisError("too_small", "At least three members and two ties are needed.")
    if n > 2000 or m > 20000:
        raise AnalysisError("too_large", f"This network has {n} members and {m} ties. At most 2,000 members and 20,000 ties can be analysed in the browser.")
    H = G.to_undirected() if directed else G
    if directed:  # a tie in both directions counts with both strengths
        H = nx.Graph()
        H.add_nodes_from(G)
        for a, b, k in G.edges(data="weight"):
            H.add_edge(a, b, weight=k + (H[a][b]["weight"] if H.has_edge(a, b) else 0))
    comp = sorted(nx.connected_components(H), key=len, reverse=True)
    deg, btw = dict(G.degree()), nx.betweenness_centrality(G)
    steps = shortest_path(nx.to_scipy_sparse_array(G, weight=None, format="csr", dtype=float), directed=directed, unweighted=True)
    steps[~np.isfinite(steps)] = 0
    far, reach = steps[steps > 0], (steps > 0).sum(1)
    close = dict(zip(G, reach / np.maximum(steps.sum(1), 1)))
    rank = nx.pagerank(G, tol=1e-12, max_iter=2000)
    clus = nx.clustering(H)
    comm = sorted(map(sorted, nx.community.greedy_modularity_communities(H, weight="weight")), key=lambda c: (-len(c), c))
    which = {v: i + 1 for i, c in enumerate(comm) for v in c}
    q = nx.community.modularity(H, comm, weight="weight")
    nodes = sorted(G, key=lambda v: (-deg[v], -btw[v], v))
    T = pd.DataFrame({"Rank": range(1, n + 1), "Member": nodes, "Degree": [deg[v] for v in nodes]})
    if directed:
        T["Incoming"], T["Outgoing"] = [G.in_degree(v) for v in nodes], [G.out_degree(v) for v in nodes]
    if w:
        k = dict(G.degree(weight="weight"))
        T["Strength"] = [k[v] for v in nodes]
    T["Betweenness"], T["Closeness"] = [btw[v] for v in nodes], [close[v] for v in nodes]
    if not directed and len(comp) == 1:
        val, vec = np.linalg.eigh(nx.to_numpy_array(G, nodelist=nodes, weight="weight"))
        v = np.abs(vec[:, -1])
        T["Eigenvector centrality"] = v / v.max()
    T["PageRank"], T["Clustering"], T["Community"] = [rank[v] for v in nodes], [clus[v] for v in nodes], [which[v] for v in nodes]
    mid = max(nodes, key=lambda v: btw[v])
    grouped = 1 < len(comm) < n and q > 0
    res.num(nodes=n, edges=m, density=nx.density(G), density_pct=100 * nx.density(G), mean_k=np.mean(list(deg.values())), transitivity=nx.transitivity(H), clustering=np.mean(list(clus.values())), parts=len(comp), largest=len(comp[0]),
            path=far.mean(), diameter=int(far.max()), first=nodes[0], first_k=deg[nodes[0]], bridge=mid, bridge_v=btw[mid], groups=len(comm), q=q, kind="directed" if directed else "undirected")
    if directed:
        res.num(recip=100 * nx.reciprocity(G))
    res.flag(connected=len(comp) == 1, grouped=grouped, paths=True, directed=directed)
    if btw[mid] == 0:
        res.note("No member lies on a shortest path between two others, so every betweenness is 0.")
    if sum(deg[v] == deg[nodes[0]] for v in nodes) > 1:
        res.note(f"{sum(deg[v] == deg[nodes[0]] for v in nodes)} members share the highest degree.")
    if len(comp) > 1 or directed:
        res.note("Path lengths are averaged over the pairs that can reach each other.")
    res.table("Members", T)
    res.table("Communities", pd.DataFrame([{"Community": i + 1, "Members": len(c), "Ties inside": H.subgraph(c).number_of_edges(), "Who": ", ".join(c[:50]) + (" ..." if len(c) > 50 else "")} for i, c in enumerate(comm)]))
    show = nodes[:150]
    if n > 150:
        res.note(f"The network figure shows the 150 members with the most ties, out of {n}.")
    K = H.subgraph(show)
    seed = int(float(p.get("seed", 1)))
    pos = nx.spring_layout(nx.Graph(K), seed=seed, k=1.6 / len(show) ** 0.5, iterations=200, weight=None)
    label = dict(zip(nodes, text.drawable(nodes, res)))
    fig, ax = theme.new(6, 5)
    big = max(x for *_, x in K.edges(data="weight")) if K.number_of_edges() else 1
    if directed:
        for a, b in G.subgraph(show).edges():
            ax.annotate("", pos[b], pos[a], arrowprops={"arrowstyle": "-|>", "color": "#aaaaaa", "linewidth": 0.7, "shrinkA": 6, "shrinkB": 7, "mutation_scale": 7}, zorder=1)
    else:
        ax.add_collection(LineCollection([(pos[a], pos[b]) for a, b in K.edges()], colors="#bbbbbb", linewidths=[0.6 + 1.8 * x / big if w else 0.8 for *_, x in K.edges(data="weight")], zorder=1))
    many = len(comm) > 7
    for i, c in enumerate(comm[:7]):
        c = [v for v in c if v in pos]
        if c:
            ax.scatter([pos[v][0] for v in c], [pos[v][1] for v in c], s=[110 + 330 * deg[v] / deg[nodes[0]] for v in c], color=theme.COLORS[i], alpha=0.85, linewidths=0, zorder=3, label=f"Community {i + 1}")
    c = [v for g in comm[7:] for v in g if v in pos]
    if c:
        ax.scatter([pos[v][0] for v in c], [pos[v][1] for v in c], s=[110 + 330 * deg[v] / deg[nodes[0]] for v in c], color="#000000", alpha=0.5, linewidths=0, zorder=3, label="Others")
    for v in show if len(show) <= 60 else show[:25]:
        ax.annotate(label[v], pos[v], ha="center", va="center", fontsize="x-small", zorder=4)
    ax.margins(0.08)
    ax.axis("off")
    ax.set_xticks([])
    ax.set_yticks([])
    if len(comm) > 1:
        g = ax.legend(loc="center left", bbox_to_anchor=(1, 0.5))
        for h in g.legend_handles:
            h.set_sizes([40])
    res.figure("network", "Network", fig)
    k = min(n, 12)
    fig, axs = theme.new(6.4, 0.21 * k + 1, ncols=2)
    for i, (ax, c, l) in enumerate(zip(axs, ("Degree", "Betweenness"), ("Number of ties (degree)", "Betweenness"))):
        o = T.sort_values([c, "Rank"], ascending=[False, True]).head(k)
        ax.barh(range(k), o[c], color=theme.COLORS[i], alpha=0.6)
        ax.set_yticks(range(k), [label[v] for v in o["Member"]])
        ax.set_ylim(k - 0.4, -0.6)
        ax.set_xlabel(l)
    res.figure("central", "Central members", fig)
    return res
