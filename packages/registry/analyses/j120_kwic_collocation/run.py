import difflib
import re
import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, text, theme, util


def run(df, p):
    span, least, a = int(float(p.get("window", 5))), int(float(p.get("least", 3))), util.alpha_of(p)
    group = p.get("group") or None
    want = re.sub(r"[^\w\s*'" + text.MARK + "]|_", " ", text.tidy(p.get("keyword") or "").lower()).split()
    if not any(w.strip("*") for w in want):
        raise AnalysisError("keyword", "Please type the word or phrase to look for.")
    res = Result("Concordance and collocation")
    docs = text.read(df, p, res, group)
    pats = [re.compile(".*".join(map(re.escape, w.split("*")))) for w in want]
    k, at = len(want), []
    for i, d in enumerate(docs):
        j = 0
        while j <= len(d.words) - k:
            if all(q.fullmatch(d.words[j + m]) for m, q in enumerate(pats)):
                at.append((i, j))
                j += k
            else:
                j += 1
    name = " ".join(want)
    if not at:
        near = difflib.get_close_matches(want[0].strip("*"), sorted({w for d in docs for w in d.words}), 3)
        raise AnalysisError("not_found", f"'{name}' does not occur in these texts." + (f" Similar words that do: {', '.join(near)}." if near else ""))
    total = sum(len(d.words) for d in docs)
    # Every word outside the keyword itself is either near a keyword or not.
    near, far, starts = {}, {}, {}
    for i, j in at:
        starts.setdefault(i, []).append(j)
    for i, d in enumerate(docs):
        n = len(d.words)
        self_, close = np.zeros(n, bool), np.zeros(n, bool)
        for j in starts.get(i, []):
            self_[j:j + k] = True
            close[max(0, j - span):j + k + span] = True
        for w, s, c in zip(d.words, self_, close):
            if not s:
                t = near if c else far
                t[w] = t.get(w, 0) + 1
    stop = text.stops(p, res)
    N1, N2 = sum(near.values()), sum(far.values())
    ws = sorted(w for w in near if near[w] >= least and w not in stop)
    lines = []
    for i, j in at:
        d = docs[i]
        s, e = d.spans[j][0], d.spans[j + k - 1][1]
        lines.append({"Row": d.row, **({group: d.group} if group else {}), "Before": d.raw[d.spans[max(0, j - span)][0]:s].strip(), "Keyword": d.raw[s:e], "After": d.raw[e:d.spans[min(len(d.words), j + k + span) - 1][1]].strip(),
                      "l": d.words[j - 1] if j else "", "r": d.words[j + k] if j + k < len(d.words) else ""})
    L = pd.DataFrame(lines)
    if p.get("sort") in ("left", "right"):
        L = L.sort_values(p["sort"][0], kind="stable")
    if len(L) > 1000:
        res.note(f"The first table shows 1,000 of the {len(L)} lines.")
    res.table("Every use in its context", L.drop(columns=["l", "r"]).head(1000))
    res.num(keyword=name, hits=len(at), texts=len(docs), inside=len({i for i, _ in at}), words=total, rate=1000 * len(at) / total, window=span, least=least)
    found = False
    if ws and N2:
        o, f = np.array([near[w] for w in ws], float), np.array([far.get(w, 0) for w in ws], float)
        g, e = text.g2(o, f, N1 - o, N2 - f)
        pv = stats.chi2.sf(np.abs(g), 1)
        t = pd.DataFrame({"Word": ws, "Together": o.astype(int), "Expected": e, "In all texts": (o + f).astype(int), "G²": g, "p": pv, "Adjusted p": util.adjust(pv, "fdr_bh"), "MI": np.log2(o / e), "t": (o - e) / np.sqrt(o)})
        t = t.sort_values(["G²", "Word"], ascending=[False, True]).reset_index(drop=True)
        t.insert(0, "Rank", range(1, len(t) + 1))
        res.table("Words nearby (collocates)", t.head(500))
        b = t.iloc[0]
        found = b["G²"] > 0 and b["Adjusted p"] < a
        if found:
            res.num(first=b["Word"], first_n=b["Together"], first_e=b["Expected"], first_g=b["G²"], first_p=b["Adjusted p"], first_mi=b["MI"])
    elif not N2:
        res.note("Every word lies near the keyword, so there is nothing to compare the neighbourhood with. Choose fewer neighbouring words.")
    else:
        res.note(f"No word occurs near it at least {least} times" + (", apart from the words left out." if stop else "."))
    res.flag(found=found)
    parts = text.units(docs, group) if group else {"All texts": docs}
    fig, ax = theme.new(6, 0.45 * len(parts) + 1.3)
    if len(parts) > 40:
        raise AnalysisError("too_many_groups", f"'{group}' has {len(parts)} groups; the figure can show at most 40.")
    place = {}
    for y, (g_, ds) in enumerate(parts.items()):
        x = 0
        for d in ds:
            place[id(d)] = (y, x)
            x += len(d.words)
        ax.plot([0, x], [y, y], color="#cccccc", linewidth=0.8, zorder=1)
    for y in range(len(parts)):
        xs = [place[id(docs[i])][1] + j for i, j in at if place[id(docs[i])][0] == y]
        ax.vlines(xs, y - 0.32, y + 0.32, color=theme.COLORS[0], linewidth=1)
    ax.set_yticks(range(len(parts)), list(parts))
    ax.set_ylim(len(parts) - 0.4, -0.6)
    ax.set_xlabel("Place in the texts (words from the start)")
    res.figure("dispersion", "Where it occurs", fig)
    if ws and N2 and (t["G²"] > 0).any():
        s = t[t["G²"] > 0].head(15)
        res.figure("collocates", "Words nearby", text.bars(text.drawable(list(s["Word"]), res), s["G²"], "Strength of the tie (G²)"))
    return res
