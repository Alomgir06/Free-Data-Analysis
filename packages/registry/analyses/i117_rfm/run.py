import numpy as np
import pandas as pd
from rda import Result, AnalysisError, data, reg, theme, ts

SEGMENTS = [("Champions", "Bought lately and often", lambda r, f: (r >= 4) & (f >= 4)), ("Loyal", "Buy often, seen fairly recently", lambda r, f: (r == 3) & (f >= 4)), ("Promising", "Bought lately, not often yet", lambda r, f: (r >= 4) & (f >= 2) & (f <= 3)),
            ("New", "Bought lately, only once or seldom", lambda r, f: (r >= 4) & (f == 1)), ("Need attention", "Middling on both", lambda r, f: (r == 3) & (f <= 3)), ("At risk", "Bought often, but not lately", lambda r, f: (r <= 2) & (f >= 4)), ("Lost or asleep", "Seldom bought, long ago", lambda r, f: (r <= 2) & (f <= 3))]


def run(df, p):
    c, w, m = p["customer"], p["date"], p["amount"]
    res = Result("RFM segmentation")
    d = data.complete(df, [c, w, m], res, [m])
    when = ts.dates(d[w], w, res) if len(d) else None
    if when is None:
        raise AnalysisError("dates", f"'{w}' could not be read as dates. Please write them like 2026-03-31.")
    d = pd.DataFrame({"c": reg.labels(d[c]).to_numpy(), "t": when.normalize(), "m": d[m].to_numpy(float)})
    back = d["m"] <= 0
    if back.any():
        res.step(f"{int(back.sum())} rows with a zero or negative amount, such as returns, were subtracted from spending but not counted as purchases.")
    end = str(p.get("today") or "").strip()
    try:
        now = d["t"].max() + pd.Timedelta(days=1) if not end else ts.dates(pd.Series([end]), "end date", res)[0].normalize()
    except TypeError:
        raise AnalysisError("dates", f"The date '{end}' could not be read. Please write it like 2026-03-31.")
    if now < d["t"].max():
        raise AnalysisError("dates", f"There are purchases after {now.date()}. Please choose a later date.")
    buy = d[~back]
    g = buy.groupby("c").agg(last=("t", "max"), Frequency=("t", "size"))
    g["Monetary"] = d.groupby("c")["m"].sum().reindex(g.index)
    if len(g) < 10:
        raise AnalysisError("too_few_rows", f"At least ten customers with a purchase are needed; there are {len(g)}.")
    n = len(g)
    g["Recency"] = (now - g["last"]).dt.days
    fifth = lambda s: np.ceil(5 * s.rank(method="average") / n - 1e-9).astype(int)
    R, F, M = fifth(-g["Recency"]), fifth(g["Frequency"]), fifth(g["Monetary"])
    seg = pd.Series("", index=g.index)
    for k, _, f in SEGMENTS:
        seg[f(R, F)] = k
    total = g["Monetary"].sum()
    t = pd.DataFrame([{"Segment": k, "Meaning": why, "Customers": int((seg == k).sum()), "Customers %": 100 * (seg == k).mean(), "Share of money %": 100 * g["Monetary"][seg == k].sum() / total if total else None, "Median days since": g["Recency"][seg == k].median(), "Median purchases": g["Frequency"][seg == k].median(), "Mean spent": g["Monetary"][seg == k].mean()} for k, why, _ in SEGMENTS])
    top = g["Monetary"].sort_values(ascending=False).iloc[:int(np.ceil(n / 5))].sum()
    ch, risk = t.iloc[0], int((seg == "At risk").sum())
    res.num(n=n, orders=len(buy), recency=g["Recency"].median(), freq=g["Frequency"].median(), money=g["Monetary"].median(), champions=ch["Customers"], champ_pct=ch["Customers %"], champ_share=ch["Share of money %"], top20=100 * top / total if total else None, risk=risk, today=str(now.date()))
    res.flag(champions=ch["Customers"] > 0 and total > 0, risk=risk > 0)
    res.table("Segments", t)
    o = g.assign(R=R, F=F, M=M, s=seg).sort_values(["R", "F", "M", "Monetary"], ascending=False, kind="stable")
    res.table("Customers", pd.DataFrame({"Customer": o.index, "Days since last purchase": o["Recency"], "Purchases": o["Frequency"], "Spent": o["Monetary"], "R": o["R"], "F": o["F"], "M": o["M"], "Score": o["R"].astype(str) + o["F"].astype(str) + o["M"].astype(str), "Segment": o["s"]}))
    if g["Frequency"].nunique() < 5:
        res.note("Many customers bought equally often. Equal values always get the same score, so some scores are not used.")
    res.note("The limits between segments are a common convention, not a law. Agree on what each segment means before acting on it.")
    fig, ax = theme.new(5.4, 3.2)
    s = t[::-1]
    y = np.arange(len(s))
    ax.barh(y + 0.2, s["Customers %"], height=0.38, color=theme.COLORS[0], alpha=0.7, label="Customers")
    if total:
        ax.barh(y - 0.2, s["Share of money %"].astype(float), height=0.38, color=theme.COLORS[1], alpha=0.7, label="Money")
    ax.set_yticks(y, s["Segment"])
    ax.set_xlabel("% of the total")
    ax.legend()
    res.figure("segments", "Customers per segment", fig)
    H = np.array([[int(((F == f) & (R == r)).sum()) for r in range(1, 6)] for f in range(5, 0, -1)])
    res.figure("grid", "Recency and frequency", theme.heat(H, [str(v) for v in range(5, 0, -1)], [str(v) for v in range(1, 6)], "Customers", "{:.0f}", lo=0, xlabel="Recency score (5: latest)", ylabel="Frequency score (5: most often)"))
    return res
