import math
import numpy as np
import pandas as pd
from rda import Result, AnalysisError, text, theme


def mtld(words, limit=0.72):
    """Mean number of words in a row before the type-token ratio falls to the limit."""
    def one(ws):
        factors, seen, n = 0.0, set(), 0
        for w in ws:
            seen.add(w)
            n += 1
            if len(seen) / n < limit:
                factors, seen, n = factors + 1, set(), 0
        if n:
            factors += (1 - len(seen) / n) / (1 - limit)
        return len(ws) / factors if factors else math.nan
    return (one(words) + one(words[::-1])) / 2


def mattr(words, k):
    if len(words) < k:
        return math.nan
    n = text.count([words[:k]])
    total = t = len(n)
    for old, new in zip(words, words[k:]):
        n[old] -= 1
        t -= n[old] == 0
        n[new] = n.get(new, 0) + 1
        t += n[new] == 1
        total += t
    return total / (len(words) - k + 1) / k


def measure(docs, k, english):
    w = [x for d in docs for x in d.words]
    n, c, s = len(w), text.count([w]), sum(max(1, len(text.sentences(d.raw))) for d in docs)
    o = {"Words": n, "Sentences": s, "Words per sentence": n / s, "Different words": len(c), "TTR": len(c) / n, "Guiraud R": len(c) / n ** 0.5,
         "Yule K": 1e4 * (sum(v * v for v in c.values()) - n) / n ** 2, "MATTR": mattr(w, k), "MTLD": mtld(w)}
    if english:
        syl = np.array([text.syllables(x) for x in w])
        L, hard = sum(ch.isalnum() for x in w for ch in x) / n, (syl >= 3).mean()
        o |= {"Syllables per word": syl.mean(), "Flesch reading ease": 206.835 - 1.015 * n / s - 84.6 * syl.mean(), "Flesch-Kincaid grade": 0.39 * n / s + 11.8 * syl.mean() - 15.59, "Gunning fog": 0.4 * (n / s + 100 * hard),
              "SMOG": 1.043 * (30 * hard * n / s) ** 0.5 + 3.1291, "ARI": 4.71 * L + 0.5 * n / s - 21.43, "Coleman-Liau": 5.88 * L - 29.6 * s / n - 15.8}
    return o


LEVELS = [(90, "very easy"), (80, "easy"), (70, "fairly easy"), (60, "plain English"), (50, "fairly difficult"), (30, "difficult"), (-1e9, "very difficult")]


def run(df, p):
    group, k = p.get("group") or None, int(float(p.get("window", 50)))
    res = Result("Lexical diversity and readability")
    docs = text.read(df, p, res, group)
    english = p.get("lang", "en") == "en"
    if english and sum(not x.isascii() for d in docs for x in d.words) > 0.2 * sum(len(d.words) for d in docs):
        english = False
        res.note("Many words here are not in English letters. The readability formulas were made for English, so they were left out.")
    U = text.units(docs, group)
    if len(U) > 2000:
        raise AnalysisError("too_many", "Please use at most 2,000 texts, or choose a group so that texts are joined.")
    a = measure(docs, k, english)
    T = pd.DataFrame([{"Text or group": u, **measure(ds, k, english)} for u, ds in U.items()])
    res.num(words=a["Words"], sentences=a["Sentences"], types=a["Different words"], ttr=a["TTR"], guiraud=a["Guiraud R"], yule=a["Yule K"], mattr=a["MATTR"], mtld=a["MTLD"], window=k, pct=100 * a["MATTR"], per_sentence=a["Words per sentence"], texts=len(docs))
    if english:
        res.num(syllables=a["Syllables per word"], fre=a["Flesch reading ease"], fk=a["Flesch-Kincaid grade"], fog=a["Gunning fog"], smog=a["SMOG"], ari=a["ARI"], cli=a["Coleman-Liau"], level=next(l for v, l in LEVELS if a["Flesch reading ease"] >= v))
        if a["Sentences"] < 30:
            res.note("SMOG was made for samples of at least 30 sentences; there are fewer here.")
    res.flag(english=english, long=math.isfinite(a["MATTR"]), has_mtld=math.isfinite(a["MTLD"]))
    short = int((T["Words"] < 100).sum())
    if short:
        res.note(f"{short} of the {len(T)} texts or groups have fewer than 100 words. Their own values are unstable; rely on the values for longer texts.")
    if a["Words"] < k:
        res.note(f"MATTR needs at least {k} words, the size of the window.")
    div = ["Text or group", "Words", "Different words", "TTR", "Guiraud R", "Yule K", "MATTR", "MTLD"]
    res.table("Vocabulary", T[div])
    if english:
        res.table("Readability", T[["Text or group", "Sentences"] + [c for c in T.columns if c not in div and c != "Sentences"]])

    def draw(c, label, id, title, bands=False):
        s = T[T[c].notna()]
        if s.empty:
            return
        if len(s) > 25:
            fig, ax = theme.new()
            ax.hist(s[c], bins="auto" if s[c].nunique() > 1 else 1, color=theme.COLORS[0], alpha=0.6, edgecolor="white")
            ax.set_xlabel(label)
            ax.set_ylabel("Number of texts")
        else:
            fig = text.bars(text.drawable(list(s["Text or group"]), res), s[c], label)
            ax = fig.axes[0]
        if bands:
            for v in (30, 60, 90):
                ax.axvline(v, color="#999999", linewidth=0.8, linestyle="--")
        res.figure(id, title, fig)
    if english:
        draw("Flesch reading ease", "Flesch reading ease (higher is easier; lines at 30, 60, 90)", "reading", "Reading ease", True)
    m = "MATTR" if T["MATTR"].notna().sum() >= max(1, len(T) / 2) else "TTR"
    draw(m, f"Share of different words ({m})", "vocabulary", "Vocabulary")
    return res
