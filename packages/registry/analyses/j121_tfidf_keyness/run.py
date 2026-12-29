import math
import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, text, theme, util


def run(df, p):
    group, a = p.get("group") or None, util.alpha_of(p)
    least, top = int(float(p.get("least", 3))), int(float(p.get("top", 10)))
    res = Result("TF-IDF and keyness" if group else "TF-IDF")
    docs = text.read(df, p, res, group)
    stop = text.stops(p, res)
    U = text.units(docs, group)
    if len(U) < 2:
        raise AnalysisError("one_text", f"'{group}' has only one group; at least two are needed." if group else "At least two texts are needed.")
    if group and len(U) > 100:
        raise AnalysisError("too_many_groups", f"'{group}' has {len(U)} different values, which is too many for groups. Leave the group empty to treat every row as its own text.")
    N = {u: text.count([w for w in d.words if w not in stop] for d in ds) for u, ds in U.items()}
    N = {u: n for u, n in N.items() if n}
    if len(N) < 2:
        raise AnalysisError("nothing_left", "Fewer than two texts have words left. Please leave out fewer words.")
    df_, both = text.count(N.values()), {}
    for n in N.values():
        for w, c in n.items():
            both[w] = both.get(w, 0) + c
    rows, best = [], (0, "", "")
    for u, n in N.items():
        size = sum(n.values())
        s = sorted(((c / size * math.log(len(N) / df_[w]), w, c) for w, c in n.items() if both[w] >= least and df_[w] < len(N)), key=lambda x: (-x[0], x[1]))
        rows += [{"Text or group": u, "Rank": i + 1, "Word": w, "Count": c, "Share of its words %": 100 * c / size, "Found in": df_[w], "TF-IDF": v} for i, (v, w, c) in enumerate(s[:top])]
        if s and s[0][0] > best[0]:
            best = (*s[0][:2], u)
    res.num(texts=len(docs), units=len(N), least=least, alpha=a)
    if rows:
        res.num(best=best[1], best_v=best[0], best_in=best[2])
        T = pd.DataFrame(rows)
    else:
        res.note("Every word with enough uses is found in all texts or groups, so every TF-IDF is 0.")
    key = None
    if group:
        t = util.control_of(list(N), p.get("target"))
        A = N[t]
        na, nb = sum(A.values()), sum(sum(n.values()) for u, n in N.items() if u != t)
        ws = sorted(w for w in both if both[w] >= least)
        if not ws:
            raise AnalysisError("rare", f"No word is used at least {least} times. Please choose a smaller number.")
        x = np.array([A.get(w, 0) for w in ws], float)
        y = np.array([both[w] for w in ws]) - x
        g, _ = text.g2(x, y, na - x, nb - y)
        pv = stats.chi2.sf(np.abs(g), 1)
        inA, inB = (text.count(set(d.words) for d in docs if (d.group == t) == yes) for yes in (True, False))
        key = pd.DataFrame({"Word": ws, f"Count in {t}": x.astype(int), "Count in the rest": y.astype(int), f"Per 1,000 in {t}": 1000 * x / na, "Per 1,000 in the rest": 1000 * y / nb,
                            f"Texts in {t}": [inA.get(w, 0) for w in ws], "Texts in the rest": [inB.get(w, 0) for w in ws], "G² (minus: used less)": g, "p": pv, "Adjusted p": util.adjust(pv, "fdr_bh"),
                            "Log ratio": np.log2(np.where(x > 0, x, 0.5) / na) - np.log2(np.where(y > 0, y, 0.5) / nb)})
        G = "G² (minus: used less)"
        key = key.sort_values([G, "Word"], ascending=[False, True]).reset_index(drop=True)
        key.insert(0, "Rank", range(1, len(key) + 1))
        sig = key["Adjusted p"] < a
        f = key.iloc[0]
        found = bool(sig[0] and f[G] > 0)
        res.num(target=t, na=na, nb=nb, tested=len(key), keys=int((sig & (key[G] > 0)).sum()), anti=int((sig & (key[G] < 0)).sum()))
        if found:
            res.num(first=f["Word"], first_a=f[f"Count in {t}"], first_b=f["Count in the rest"], first_ra=f[f"Per 1,000 in {t}"], first_rb=f["Per 1,000 in the rest"], first_g=f[G], first_p=f["Adjusted p"], first_lr=f["Log ratio"])
        if len(key) > 1000:
            res.note(f"The keyness table shows the 500 most typical and the 500 least typical of {len(key)} words.")
        res.table(f"Keyness: {t} against the rest", key if len(key) <= 1000 else pd.concat([key.head(500), key.tail(500)]))
    res.flag(keyness=group is not None, found=group is not None and found, nokey=group is not None and not found, weighted=bool(rows))
    if rows:
        if len(T) > 2000:
            res.note("The TF-IDF table shows the first 2,000 lines.")
        res.table("Highest TF-IDF in each text or group", T.head(2000))
        show = list(dict.fromkeys(T["Text or group"]))[:6]
        if len(N) > 6:
            res.note("The TF-IDF figure shows the first six texts or groups.")
        k = min(top, 10)
        nc = min(3, len(show))
        nr = math.ceil(len(show) / nc)
        fig, axs = theme.new(2.4 * nc + 0.6, nr * (0.21 * k + 1), nrows=nr, ncols=nc, squeeze=False)
        for ax in axs.flat[len(show):]:
            ax.remove()
        for i, (ax, u) in enumerate(zip(axs.flat, show)):
            s = T[T["Text or group"] == u].head(k)
            ax.barh(range(len(s)), s["TF-IDF"], color=theme.COLORS[i % 7], alpha=0.6)
            ax.set_yticks(range(len(s)), text.drawable(list(s["Word"]), res))
            ax.set_ylim(k - 0.4, -0.6)
            ax.set_title(u)
            ax.set_xlabel("TF-IDF")
        res.figure("tfidf", "TF-IDF", fig)
    if key is not None:
        up, down = key[key[G] > 0].head(12), key[key[G] < 0].tail(12)
        names = text.drawable(list(key["Word"]), res)
        s = pd.concat([up, down])
        fig, ax = theme.new(4.8, 0.21 * len(s) + 1.1)
        c = [theme.COLORS[0] if v > 0 else theme.COLORS[1] for v in s[G]]
        ax.barh(range(len(s)), s[G], color=c, alpha=0.6)
        ax.axvline(0, color="black", linewidth=0.8)
        ax.set_yticks(range(len(s)), [names[i - 1] for i in s["Rank"]])
        ax.set_ylim(len(s) - 0.4, -0.6)
        ax.set_xlabel(f"G² (right: more in {t}; left: more in the rest)")
        res.figure("keyness", "Keyness", fig)
    return res
