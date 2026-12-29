import itertools
import numpy as np
import pandas as pd
from scipy import stats
from rda import Result, AnalysisError, data, text, theme, util


def run(df, p):
    c, unit, group, a = p["codes"], p.get("unit") or None, p.get("group") or None, util.alpha_of(p)
    sep = str(p.get("sep") or "").strip() or None
    res = Result("Content analysis")
    data.need(df, *[x for x in (c, unit, group) if x])
    d = data.complete(df, [x for x in (c, unit, group) if x], res)
    names, spelled, merged = [], {}, set()
    for v in d[c]:
        row = []
        for s in (str(v).split(sep) if sep else [str(v)]):
            s = text.tidy(s)
            if s:
                k = s.lower()
                if spelled.setdefault(k, s) != s:
                    merged.add(spelled[k])
                if spelled[k] not in row:
                    row.append(spelled[k])
        names.append(row)
    if not spelled:
        raise AnalysisError("no_codes", f"'{c}' contains no codes.")
    if len(spelled) > 200:
        raise AnalysisError("too_many_codes", f"'{c}' holds {len(spelled)} different entries, which looks like running text rather than codes. Please choose the column with the codes" + (" and check the sign between them." if sep else "."))
    if merged:
        res.step(f"Codes that differ only in capital letters were joined: {', '.join(sorted(merged))}.")
    if sep:
        res.step(f"Cells were split into codes at '{sep}'.")
    what = "documents or persons" if unit else "rows"
    ids = d[unit].astype(str).tolist() if unit else list(range(len(d)))
    U = {}
    for u, row in zip(ids, names):
        U.setdefault(u, set()).update(row)
    order = text.count(names)
    codes = sorted(order, key=lambda k: (-order[k], k))
    M = pd.DataFrame([[k in s for k in codes] for s in U.values()], index=list(U), columns=codes).astype(int)
    given, n = sum(order.values()), len(M)
    T = pd.DataFrame({"Rank": range(1, len(codes) + 1), "Code": codes, "Times given": [order[k] for k in codes], "% of all codes": [100 * order[k] / given for k in codes], f"Found in {what}": M.sum().to_numpy(), f"% of {what}": 100 * M.mean().to_numpy()})
    res.table("Codes", T)
    f = T.iloc[0]
    res.num(first=f["Code"], first_n=f["Times given"], first_units=f.iloc[4], first_pct=f.iloc[5], units=n, what=what, given=given, kinds=len(codes))
    names_ = text.drawable(codes, res)
    k = min(len(codes), 25)
    res.figure("codes", "Codes", text.bars(names_[:k], T["Times given"][:k], "Times given"))
    X = M.to_numpy()
    C = X.T @ X
    pairs = sorted(((-C[i, j], i, j) for i, j in itertools.combinations(range(len(codes)), 2) if C[i, j]))
    res.flag(pairs=bool(pairs))
    if pairs:
        v, i, j = pairs[0]
        res.num(pair=f"{codes[i]}' and '{codes[j]}", pair_n=-v)
        res.table("Codes that occur together", pd.DataFrame([{"Code": codes[i], "With": codes[j], f"Together in {what}": -v, "Jaccard index": -v / (C[i, i] + C[j, j] + v)} for v, i, j in pairs[:500]]))
        q = min(len(codes), 12)
        fig = theme.heat(C[:q, :q], names_[:q], names_[:q], f"Number of {what}", "{:.0f}")
        res.figure("together", "Codes that occur together", fig)
    grouped = False
    if group:
        G = d[group].astype(str).groupby(pd.Series(ids, index=d.index)).agg(lambda s: s.iloc[0] if s.nunique() == 1 else None)
        if G.isna().any():
            raise AnalysisError("group_changes", f"'{G[G.isna()].index[0]}' belongs to more than one group in '{group}'. Every document or person must have one group.")
        g = G.reindex(M.index).to_numpy()
        levels = sorted(set(g))
        if len(levels) < 2:
            raise AnalysisError("group_count", f"'{group}' has only one group, so there is nothing to compare.")
        if len(levels) > 12:
            raise AnalysisError("group_count", f"'{group}' has {len(levels)} groups; at most 12 can be compared.")
        size = np.array([(g == l).sum() for l in levels])
        rows, low = [], False
        for i, k in enumerate(codes):
            yes = np.array([X[g == l, i].sum() for l in levels])
            t = np.array([yes, size - yes])
            if yes.sum() in (0, n):
                pv = 1.0
            elif len(levels) == 2:
                pv = stats.fisher_exact(t).pvalue
            else:
                r = stats.chi2_contingency(t, correction=False)
                pv, low = r.pvalue, low or (r.expected_freq < 5).any()
            rows.append({"Code": k, **{f"{l} (of {s})": int(y) for l, s, y in zip(levels, size, yes)}, **{f"{l} %": 100 * y / s for l, s, y in zip(levels, size, yes)}, "p": pv})
        R = pd.DataFrame(rows)
        R["Adjusted p"] = util.adjust(R["p"], "fdr_bh")
        res.table("Codes by group", R)
        if low:
            res.note("Some expected counts are below 5, so the chi-square p values are only approximate.")
        b = R.sort_values(["Adjusted p", "p"], kind="stable").iloc[0]
        grouped, differs = True, b["Adjusted p"] < a
        res.num(test="Fisher's exact test" if len(levels) == 2 else "the chi-square test", top=b["Code"], top_p=b["Adjusted p"])
        if differs:
            res.num(diff=b["Code"])
        q = min(len(codes), 15)
        fig, ax = theme.new(5.4, q * (0.12 * len(levels) + 0.14) + 1.2)
        h = 0.8 / len(levels)
        for i, l in enumerate(levels):
            ax.barh(np.arange(q) + (i - (len(levels) - 1) / 2) * h, R[f"{l} %"][:q], h, color=theme.COLORS[i % 7], alpha=0.6, label=l)
        ax.set_yticks(range(q), names_[:q])
        ax.set_ylim(q - 0.4, -0.6)
        ax.set_xlabel(f"% of {what}")
        ax.legend(title=group, loc="center left", bbox_to_anchor=(1, 0.5))
        res.figure("groups", "Codes by group", fig)
    res.flag(grouped=grouped, differs=grouped and differs, same=grouped and not differs)
    return res
