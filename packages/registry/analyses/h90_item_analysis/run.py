import numpy as np
import pandas as pd
from rda import Result, AnalysisError, data, reg, survey


def run(df, p):
    cs = reg.names(p, "items", "question", 3)
    res = Result("Classical item analysis")
    d = data.complete(df, cs, res)
    if len(d) < 10:
        raise AnalysisError("too_few_rows", "At least ten complete students are needed.")
    key = [v.strip() for v in str(p.get("key") or "").split(",") if v.strip()]
    given = d.apply(reg.labels)
    if key:
        if len(key) != len(cs):
            raise AnalysisError("key", f"The answer key has {len(key)} entries for {len(cs)} questions.")
        X = pd.DataFrame({c: (given[c].str.strip().str.lower() == k.lower()).astype(float) for c, k in zip(cs, key)})
        res.step("Each answer was marked 1 when it matched the key and 0 otherwise.")
    else:
        if not set(np.unique(given.to_numpy())) <= {"0", "1"}:
            raise AnalysisError("not_scored", "The columns must hold only 0 and 1, or an answer key must be given.")
        X = given.astype(float)
    n, k = X.shape
    total = X.sum(axis=1)
    if total.var() == 0:
        raise AnalysisError("no_variation", "Every student has the same total, so the questions cannot be compared.")
    g = max(1, int(round(0.27 * n)))
    order = np.argsort(total.to_numpy(), kind="stable")
    up, down = X.iloc[order[-g:]].mean(), X.iloc[order[:g]].mean()
    diff = X.mean()
    with np.errstate(all="ignore"):
        r = np.array([np.corrcoef(X[c], total - X[c])[0, 1] if 0 < diff[c] < 1 and (total - X[c]).var() > 0 else np.nan for c in cs])
    kr = k / (k - 1) * (1 - (diff * (1 - diff)).sum() / total.var(ddof=0))
    bad = np.isnan(r) | (r < 0.2)
    say = ["always right" if v == 1 else "always wrong" if v == 0 else "runs the wrong way" if q < 0 else "separates poorly" if q < 0.2 else "very easy" if v > 0.9 else "very hard" if v < 0.2 else "" for v, q in zip(diff, r)]
    res.num(k=k, n=n, mean=total.mean(), sd=total.std(ddof=1), mean_pct=100 * total.mean() / k, kr20=kr, weak=int(bad.sum()), negative=int((r < 0).sum()))
    res.flag(negative=(r < 0).any())
    res.table("Questions", pd.DataFrame({"Question": cs, "Difficulty (share correct)": diff.to_numpy(), "Discrimination (corrected r)": r, "Top 27% minus bottom 27%": (up - down).to_numpy(), "Remark": say}))
    res.table("Scores", pd.DataFrame([{"Students": n, "Mean": total.mean(), "SD": total.std(ddof=1), "Lowest": total.min(), "Highest": total.max(), "KR-20": kr, "Standard error of measurement": total.std(ddof=1) * np.sqrt(max(1 - kr, 0))}]))
    if key:
        rows = []
        for c, right in zip(cs, key):
            for o in sorted(given[c].str.strip().unique()):
                m = given[c].str.strip() == o
                rows.append({"Question": c, "Option": o, "Correct": "yes" if o.lower() == right.lower() else "", "Chosen by %": 100 * m.mean(), "Mean total of those who chose it": total[m].mean()})
        res.table("Options", pd.DataFrame(rows))
    res.note(f"The top and bottom groups hold {g} students each. When totals are tied, the order in the file decides who falls into a group, so prefer the corrected r.")
    if n < 50:
        res.note("With fewer than about 50 students these figures change a lot from class to class.")
    ok = ~np.isnan(r)
    fig = reg.scatter(diff.to_numpy()[ok], r[ok], "Difficulty (share correct)", "Discrimination (corrected r)")
    ax = fig.axes[0]
    for c, x, y in zip(np.array(cs)[ok], diff.to_numpy()[ok], r[ok]):
        ax.annotate(c, (x, y), xytext=(4, 3), textcoords="offset points", fontsize="small")
    ax.axhline(0.2, color="black", linewidth=0.8, linestyle="--")
    ax.set_xlim(-0.03, 1.08)
    res.figure("items", "Difficulty and discrimination", fig)
    return res
