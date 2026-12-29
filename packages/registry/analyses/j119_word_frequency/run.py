import pandas as pd
from rda import Result, AnalysisError, text


def run(df, p):
    size, top = int(p.get("size", 1)), int(float(p.get("top", 20)))
    what = "word" if size == 1 else f"phrase of {['two', 'three'][size - 2]} words"
    res = Result("Word frequency" if size == 1 else "Phrase frequency")
    docs = text.read(df, p, res)
    stop = text.stops(p, res)
    # A phrase is dropped when its first or last word is left out, so "quality of life" stays.
    runs = [[" ".join(w[i:i + size]) for i in range(len(w) - size + 1) if w[i] not in stop and w[i + size - 1] not in stop] for w in (x.words for x in docs)]
    n, inside = text.count(runs), text.count(set(r) for r in runs)
    if not n:
        raise AnalysisError("nothing_left", "No words are left to count. Please leave out fewer words.")
    total, counted = sum(len(x.words) for x in docs), sum(n.values())
    order = sorted(n, key=lambda w: (-n[w], w))
    c = [n[w] for w in order]
    t = pd.DataFrame({"Rank": range(1, len(order) + 1), what.split()[0].capitalize(): order, "Count": c, "Per 1,000 words": [1000 * v / total for v in c],
                      "Texts containing it": [inside[w] for w in order], "% of texts": [100 * inside[w] / len(docs) for w in order]})
    k = min(top, len(order))
    res.num(what=what, texts=len(docs), words=total, types=len({w for x in docs for w in x.words}), counted=counted, different=len(order), shown=k, share=100 * sum(c[:k]) / counted,
            first=order[0], first_n=c[0], first_docs=inside[order[0]], first_rate=1000 * c[0] / total)
    res.flag(stopped=bool(stop), phrases=size > 1)
    if len(order) > 1000:
        res.note(f"The table lists the 1,000 most frequent of {len(order)} different entries.")
    if len(order) > 1 and c[0] == c[1]:
        res.note(f"{sum(v == c[0] for v in c)} entries share the highest count; they are listed in alphabetical order.")
    res.table("Frequencies", t.head(1000))
    names = text.drawable(order[:max(k, 60)], res)
    res.figure("frequent", "Most frequent words", text.bars(names[:k], c[:k], "Count"))
    m = min(len(order), max(k, 60 if size == 1 else 25))
    res.figure("cloud", "Word cloud", text.cloud(names[:m], c[:m]))
    return res
