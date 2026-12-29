import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, reg, theme, util


def curve(t, e, a):
    """Kaplan-Meier estimate at every distinct time, with log-scale limits."""
    at = np.unique(t)
    risk = np.array([(t >= v).sum() for v in at])
    died = np.array([(e & (t == v)).sum() for v in at])
    with np.errstate(all="ignore"):
        s = np.cumprod(1 - died / risk)
        se = np.sqrt(np.cumsum(died / (risk * (risk - died).astype(float))))
        z = stats.norm.ppf(1 - a / 2)
        lo, hi = np.exp(np.log(s) - z * se), np.minimum(np.exp(np.log(s) + z * se), 1)
    lo[s == 0], hi[s == 0] = np.nan, np.nan
    return pd.DataFrame({"Time": at, "At risk": risk, "Events": died, "Censored": [(~e & (t == v)).sum() for v in at], "Survival": s, "CI low": lo, "CI high": hi})


def half(k, col):
    """First time the curve is at or below one half; midway when it is flat at exactly one half."""
    s, t = k[col].to_numpy(), k["Time"].to_numpy(float)
    keep = np.flatnonzero(s < 0.5 + 1e-9)
    if len(keep) == 0:
        return None
    below = np.flatnonzero(s < s[keep[0]] - 1e-9)
    return (t[keep[0]] + t[below[0]]) / 2 if abs(s[keep[0]] - 0.5) < 1e-9 and len(below) else t[keep[0]]


def run(df, p):
    tm, ev, gr, a, when = p["time"], p["event"], p.get("group") or None, util.alpha_of(p), float(p.get("at", 0) or 0)
    res = Result("Kaplan-Meier estimate" + (" and log-rank test" if gr else ""))
    d = data.complete(df, [tm, ev] + ([gr] if gr else []), res, [tm])
    if len(d) < 2 or (d[tm] < 0).any():
        raise AnalysisError("time", "At least two complete rows are needed, and follow-up times cannot be negative.")
    e, yes, _ = reg.two_values(d[ev], p.get("yes"), ev)
    t, g = d[tm].to_numpy(float), reg.labels(d[gr]).to_numpy() if gr else np.full(len(d), "All")
    names = list(dict.fromkeys(reg.labels(d[gr].sort_values()))) if gr else ["All"]
    if gr and not 2 <= len(names) <= 8:
        raise AnalysisError("group_count", f"The group column needs 2 to 8 groups; '{gr}' has {len(names)}.")
    ks = {k: curve(t[g == k], e[g == k], a) for k in names}
    rows, some = [], []
    for k, c in ks.items():
        rows.append({"Group": k, "n": int((g == k).sum()), "Events": int(e[g == k].sum()), "Median": half(c, "Survival"), "CI low": half(c, "CI low"), "CI high": half(c, "CI high")})
        if when > 0:
            seen = c[c["Time"] <= when]
            last = seen.iloc[-1] if len(seen) else None
            past = when > c["Time"].max()
            some.append({"Group": k, "Time": when, "At risk": int((t[g == k] >= when).sum()), "Survival": None if past else 1.0 if last is None else last["Survival"], "CI low": None if past else 1.0 if last is None else last["CI low"], "CI high": None if past else 1.0 if last is None else last["CI high"]})
    res.num(time=tm, event=ev, yes=yes, group=gr or "", n=len(d), events=int(e.sum()), conf=100 * (1 - a), median=rows[0]["Median"])
    res.flag(grouped=bool(gr), significant=False, unclear=False, median=not gr and rows[0]["Median"] is not None, no_median=not gr and rows[0]["Median"] is None)
    res.table("Median survival", pd.DataFrame(rows))
    if some:
        res.table(f"Survival at {when:g}", pd.DataFrame(some))
    if gr:
        times = np.unique(t[e])
        O, E, V = np.zeros(len(names)), np.zeros(len(names)), np.zeros((len(names),) * 2)
        for v in times:
            n = np.array([((t >= v) & (g == k)).sum() for k in names], float)
            x = np.array([((t == v) & e & (g == k)).sum() for k in names], float)
            N, D = n.sum(), x.sum()
            O += x
            E += D * n / N
            if N > 1:
                V += D * (N - D) / (N - 1) * (np.diag(n / N) - np.outer(n, n) / N ** 2)
        u = (O - E)[:-1]
        if e.sum() == 0 or np.linalg.matrix_rank(V[:-1, :-1]) < len(u):
            raise AnalysisError("no_events", "There are too few events to compare these groups.")
        chi2 = float(u @ np.linalg.solve(V[:-1, :-1], u))
        pv = stats.chi2.sf(chi2, len(u))
        res.num(chi2=chi2, df=len(u), p=pv)
        res.flag(significant=pv < a, unclear=pv >= a)
        res.table("Log-rank test", pd.DataFrame({"Group": names, "Observed events": O, "Expected events": E}))
        res.table("Test result", util.one_row(**{"Chi-square": chi2, "df": len(u), "p": pv}))
    res.table("Survival at every time", pd.concat([c.assign(Group=k)[["Group", *c.columns]] for k, c in ks.items()]))
    res.note("The method assumes that people whose follow-up ended early had the same prospects as those who stayed." + (" The log-rank test is weak when the curves cross." if gr else ""))
    fig, ax = theme.new(5.2, 3.6)
    for i, (k, c) in enumerate(ks.items()):
        x, s = np.r_[0, c["Time"]], np.r_[1, c["Survival"]]
        col = theme.COLORS[i]
        ax.plot(x, s, drawstyle="steps-post", color=col, label=k)
        ax.fill_between(x, np.r_[1, c["CI low"].ffill()], np.r_[1, c["CI high"].ffill()], step="post", color=col, alpha=0.15, linewidth=0)
        q = c[c["Censored"] > 0]
        ax.scatter(q["Time"], q["Survival"], marker="|", s=22, color=col, linewidths=0.8)
    ax.set_ylim(0, 1.03)
    ax.set_xlim(0, t.max() * 1.02 or 1)
    ax.set_xlabel(tm)
    ax.set_ylabel("Survival probability")
    if gr:
        ax.legend(title=gr)
    res.figure("curves", "Survival curves", fig)
    return res
