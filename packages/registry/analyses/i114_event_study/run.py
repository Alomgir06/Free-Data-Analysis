import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, reg, theme, ts, util


def run(df, p):
    mk, fs, a = p["market"], reg.names(p, "firms", "share"), util.alpha_of(p)
    before, after, est, gap = (int(p.get(k, v)) for k, v in (("before", 5), ("after", 5), ("estimate", 120), ("gap", 10)))
    if len(fs) > 50:
        raise AnalysisError("too_many", "Please choose at most 50 shares.")
    res = Result("Event study with the market model")
    d, clock = ts.series(df, p, res, [mk, *fs], 30, need=True)
    R, lost = ts.returns(d, p.get("kind", "price"), res)
    if R[mk].std() == 0:
        raise AnalysisError("constant", f"'{mk}' has the same return every day.")
    clock = clock.part(lost)
    want = str(p.get("event") or "").strip()
    if not want:
        raise AnalysisError("event", "Please type the day of the event.")
    try:
        w = pd.Timestamp(ts.dates(pd.Series([want]), "event", res)[0]) if clock.dated else float(want)
    except (TypeError, ValueError):
        raise AnalysisError("event", f"The event day '{want}' could not be read. Please write it as in the time column.")
    late = np.flatnonzero(clock.when >= w)
    if len(late) == 0 or w < clock.when[0]:
        raise AnalysisError("event", f"The event day '{want}' lies outside the data ({clock.labels[0]} to {clock.labels[-1]}).")
    e = int(late[0])
    if clock.when[e] != w:
        res.step(f"The event day is not in the data; the next day, {clock.labels[e]}, was used.")
    s, t = e - before, e + after
    end = s - gap
    m = min(est, end)
    if t >= len(R) or m < 20:
        raise AnalysisError("window", f"There are not enough days around the event: {after} are needed after it, and at least {20 + gap + before} before it.")
    if m < est:
        res.step(f"Only {m} days were available to learn the normal return.")
    X = np.column_stack([np.ones(m), R[mk][end - m:end]])
    Z = np.column_stack([np.ones(t - s + 1), R[mk][s:t + 1]])
    Y, W = R[fs].to_numpy()[end - m:end], R[fs].to_numpy()[s:t + 1]
    B = np.linalg.lstsq(X, Y, rcond=None)[0]
    E, AR = Y - X @ B, W - Z @ B
    dof = m - 2
    S = E.T @ E / dof
    if (np.diag(S) <= 1e-16 * Y.var(0)).any():
        raise AnalysisError("no_variation", "A share follows the market exactly, so nothing abnormal can be measured.")
    H = np.eye(len(Z)) + Z @ np.linalg.inv(X.T @ X) @ Z.T
    one, L = np.ones(len(fs)) / len(fs), np.tril(np.ones((len(Z), len(Z))))
    avg, var = AR @ one, one @ S @ one
    cum, cse = L @ avg, np.sqrt(var * np.diag(L @ H @ L.T))
    CAR, se = AR.sum(0), np.sqrt(np.diag(S) * H.sum())
    pt = lambda v: 2 * stats.t.sf(np.abs(v), dof)
    tt = cum[-1] / cse[-1]
    q = stats.t.ppf(1 - a / 2, dof)
    days = np.arange(-before, after + 1)
    res.num(k=len(fs), before=before, after=after, m=m, gap=gap, caar=100 * cum[-1], se=100 * cse[-1], t=tt, df=dof, p=pt(tt))
    res.flag(significant=pt(tt) < a)
    res.table("Each share over the event window", pd.DataFrame({"Share": fs, "Alpha %": 100 * B[0], "Beta": B[1], "Cumulative abnormal return %": 100 * CAR, "SE": 100 * se, "t": CAR / se, "p": pt(CAR / se)}))
    dse = np.sqrt(var * np.diag(H))
    res.table("Average abnormal return by day", pd.DataFrame({"Day": days, "Time": clock.labels[s:t + 1], "Abnormal return %": 100 * avg, "t": avg / dse, "p": pt(avg / dse), "Cumulative %": 100 * cum, "CI low": 100 * (cum - q * cse), "CI high": 100 * (cum + q * cse)}))
    if len(fs) == 1:
        res.note("With a single share, one unrelated piece of news can produce the whole result.")
    res.note("The test assumes that returns vary as much around the event as before it. Events often raise the variation, which makes p values too small.")
    fig, ax = theme.new(5)
    ax.fill_between(days, 100 * (cum - q * cse), 100 * (cum + q * cse), color=theme.COLORS[0], alpha=0.2, linewidth=0)
    ax.plot(days, 100 * cum, color=theme.COLORS[0], marker="o", markersize=4)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.axvline(0, color="black", linewidth=0.8, linestyle="--")
    ax.set_xlabel("Days from the event")
    ax.set_ylabel("Cumulative abnormal return, %")
    res.figure("car", "Cumulative abnormal return", fig)
    return res
