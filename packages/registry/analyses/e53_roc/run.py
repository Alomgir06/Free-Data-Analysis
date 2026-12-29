import itertools
import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, reg, theme, util


def run(df, p):
    truth, ms, a = p["truth"], reg.names(p, "markers", "marker"), util.alpha_of(p)
    if len(ms) > 7:
        raise AnalysisError("too_many", "Please choose at most seven markers.")
    res = Result("ROC curve, AUC with DeLong standard error")
    d = data.complete(df, [truth, *ms], res, ms)
    y, yes, _ = reg.two_values(d[truth], p.get("yes"), truth)
    n1, n0 = int(y.sum()), int((~y).sum())
    if min(n1, n0) < 2:
        raise AnalysisError("group_size", "At least two people with and two without the condition are needed.")
    sign = -1.0 if p.get("direction") == "lower" else 1.0
    V1, V0, rows, lines, points = [], [], [], {}, []
    q = stats.norm.ppf(1 - a / 2)
    for m in ms:
        x = sign * d[m].to_numpy(float)
        if np.ptp(x) == 0:
            raise AnalysisError("constant", f"'{m}' has the same value in every row, so it cannot separate anything.")
        r = stats.rankdata(x)
        v1, v0 = (r[y] - stats.rankdata(x[y])) / n0, 1 - (r[~y] - stats.rankdata(x[~y])) / n1
        auc = v1.mean()
        V1.append(v1)
        V0.append(v0)
        se = np.sqrt(v1.var(ddof=1) / n1 + v0.var(ddof=1) / n0)
        u = np.unique(x)
        cut = np.r_[-np.inf, (u[1:] + u[:-1]) / 2, np.inf]
        sens, spec = np.array([(x[y] > c).mean() for c in cut]), np.array([(x[~y] <= c).mean() for c in cut])
        b = 1 + int(np.argmax(np.round(sens + spec, 12)[1:-1]))
        z = (auc - 0.5) / se if se > 0 else np.nan
        rows.append({"Marker": m, "AUC": auc, "SE": se, "CI low": max(auc - q * se, 0), "CI high": min(auc + q * se, 1), "p (against 0.5)": 2 * stats.norm.sf(abs(z)),
                     "Best cut-off": sign * cut[b], "Sensitivity %": 100 * sens[b], "Specificity %": 100 * spec[b], "Youden index": sens[b] + spec[b] - 1})
        lines[m] = (1 - spec, sens)
        points.append(pd.DataFrame({"Marker": m, "Cut-off": sign * cut[1:-1], "Sensitivity %": 100 * sens[1:-1], "Specificity %": 100 * spec[1:-1]}))
    t = pd.DataFrame(rows)
    b = t.iloc[int(t["AUC"].argmax())]
    res.num(truth=truth, yes=yes, best=b["Marker"], auc=b["AUC"], se=b["SE"], ci_low=b["CI low"], ci_high=b["CI high"], p=b["p (against 0.5)"], cut=b["Best cut-off"], sens=b["Sensitivity %"], spec=b["Specificity %"], events=n1, others=n0, conf=100 * (1 - a))
    if (t["SE"] == 0).any():
        res.note("A marker separates these people perfectly. Its standard error is then zero, so no p value can be given and the interval has no width; the true AUC may be lower.")
    res.flag(tested=b["SE"] > 0, many=len(ms) > 1, reversed=b["AUC"] < 0.5)
    res.table("Area under the curve", t)
    if len(ms) > 1:
        S = np.cov(np.array(V1)) / n1 + np.cov(np.array(V0)) / n0
        pr = []
        for i, j in itertools.combinations(range(len(ms)), 2):
            diff, v = t["AUC"][i] - t["AUC"][j], S[i, i] + S[j, j] - 2 * S[i, j]
            z = diff / np.sqrt(v) if v > 1e-15 else 0.0
            pr.append({"Marker 1": ms[i], "Marker 2": ms[j], "Difference in AUC": diff, "z": z, "p": 2 * stats.norm.sf(abs(z))})
        pr = pd.DataFrame(pr)
        pr["Adjusted p"] = util.adjust(pr["p"], "holm")
        res.table("Markers compared", pr)
    res.table("Every cut-off", pd.concat(points))
    res.note(f"A value {'below' if sign < 0 else 'above'} the cut-off counts as a positive test. The cut-off lies midway between two observed values.")
    if min(n1, n0) < 10:
        res.note("One of the two conditions has fewer than ten people, so the AUC is uncertain.")
    fig, ax = theme.new(4.2, 4)
    for i, (m, (fx, tx)) in enumerate(lines.items()):
        ax.plot(fx, tx, color=theme.COLORS[i], label=f"{m} (AUC {t['AUC'][i]:.2f})")
    ax.plot([0, 1], [0, 1], color="black", linewidth=0.8, linestyle="--")
    ax.set_xlabel("1 - specificity")
    ax.set_ylabel("Sensitivity")
    ax.legend(loc="lower right")
    res.figure("roc", "ROC curve", fig)
    return res
