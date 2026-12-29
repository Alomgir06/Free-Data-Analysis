import itertools
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.inter_rater import cohens_kappa
from rda import Result, AnalysisError, data, reg, theme, util


def run(df, p):
    cs, how, a = reg.names(p, "raters", "rater", 2), p.get("method", "cohen"), util.alpha_of(p)
    weights, scale = p.get("weights", "none"), p.get("scale", "nominal")
    if how == "cohen" and len(cs) != 2:
        raise AnalysisError("rater_count", f"Cohen's kappa compares exactly two raters; {len(cs)} were chosen. Use Fleiss' kappa or Krippendorff's alpha.")
    name = {"cohen": "Cohen's kappa" + ("" if weights == "none" else f" with {weights} weights"), "fleiss": "Fleiss' kappa", "kripp": f"Krippendorff's alpha ({scale})"}[how]
    res = Result(name)
    if how == "kripp":
        data.need(df, *cs)
        d = df[cs].dropna(how="all")
        few = int((d.notna().sum(axis=1) < 2).sum())
        d = d[d.notna().sum(axis=1) >= 2]
        res.step(f"Left out {few} items coded by fewer than two raters; other gaps were kept as gaps.")
    else:
        d = data.complete(df, cs, res)
    if len(d) < 2:
        raise AnalysisError("too_few_rows", "At least two items coded by two raters are needed.")
    long = reg.labels(d.melt()["value"].dropna())
    raw = d.melt()["value"].dropna()
    levels = list(dict.fromkeys(reg.labels(raw.sort_values()))) if pd.api.types.is_numeric_dtype(raw) else sorted(long.unique())
    typed = [v.strip() for v in str(p.get("order") or "").split(",") if v.strip()]
    if typed:
        if len(set(typed)) != len(typed) or not set(levels) <= set(typed):
            raise AnalysisError("order", f"Please list every category once: {', '.join(levels)}.")
        levels = typed
    if long.nunique() < 2:
        raise AnalysisError("constant", "Every rater always used the same category, so agreement beyond chance cannot be measured.")
    if len(levels) > 30:
        raise AnalysisError("level_count", f"These columns hold {len(levels)} different values. For measurements on a numeric scale, use the intraclass correlation.")
    code = {v: i for i, v in enumerate(levels)}
    M = np.full(d.shape, np.nan)
    M[d.notna().to_numpy()] = [code[v] for v in reg.labels(pd.Series(d.to_numpy().ravel()).dropna().infer_objects())]
    n, k, c = *M.shape, len(levels)
    count = np.array([[(row == j).sum() for j in range(c)] for row in M], float)
    m = count.sum(1)
    raw_agree = ((count * (count - 1)).sum(1) / (m * (m - 1))).mean()
    z = pv = lo = hi = None
    if how == "cohen":
        tab = np.zeros((c, c))
        np.add.at(tab, (M[:, 0].astype(int), M[:, 1].astype(int)), 1)
        if not (tab.sum(0) * tab.sum(1)).any():
            raise AnalysisError("no_shared", "The two raters have no category in common. Check that both columns use the same words for the categories.")
        r = cohens_kappa(tab, wt=None if weights == "none" else weights)
        kap = r.kappa
        z, pv = (r.z_value, r.pvalue_two_sided) if r.std_kappa0 > 1e-12 else (None, None)
        h = stats.norm.ppf(1 - a / 2) * r.std_kappa
        lo, hi = kap - h, min(kap + h, 1)
        res.table("Result", util.one_row(**{"Kappa": kap, "SE": r.std_kappa, "CI low": lo, "CI high": hi, "z": z, "p": pv}))
        res.table("How the two raters coded", pd.DataFrame(tab.astype(int), columns=levels).assign(**{f"{cs[0]} / {cs[1]}": levels})[[f"{cs[0]} / {cs[1]}", *levels]])
    elif how == "fleiss":
        share = count.sum(0) / (n * k)
        pe = (share ** 2).sum()
        kap = (raw_agree - pe) / (1 - pe)
        s = share * (1 - share)
        se = np.sqrt(2) / (s.sum() * np.sqrt(n * k * (k - 1))) * np.sqrt(s.sum() ** 2 - (s * (1 - 2 * share)).sum())
        z = kap / se
        pv = 2 * stats.norm.sf(abs(z))
        res.table("Result", util.one_row(**{"Kappa": kap, "SE if there were no agreement": se, "z": z, "p": pv}))
        with np.errstate(all="ignore"):
            each = 1 - (count * (k - count)).sum(0) / (n * k * (k - 1) * s)
        res.table("Each category against the rest", pd.DataFrame({"Category": levels, "Share %": 100 * share, "Kappa": each}))
    else:
        o = (count.T / (m - 1)) @ count - np.diag((count / (m - 1)[:, None]).sum(0))
        tot = o.sum(0)
        N = tot.sum()
        i, j = np.indices((c, c))
        if scale == "nominal":
            dist = (i != j).astype(float)
        elif scale == "ordinal":
            cum = np.r_[0, np.cumsum(tot)]
            a_, b_ = np.minimum(i, j), np.maximum(i, j)
            dist = (cum[b_ + 1] - cum[a_] - (tot[i] + tot[j]) / 2) ** 2
        else:
            try:
                v = np.array([float(x) for x in levels])
            except ValueError:
                raise AnalysisError("not_numeric", "Numbers with equal steps were chosen, but some categories are text.")
            dist = (v[i] - v[j]) ** 2
        kap = 1 - (N - 1) * (o * dist).sum() / (np.outer(tot, tot) * dist).sum()
        res.table("Result", util.one_row(**{"Alpha": kap, "Pairable values": N}))
        res.note("Krippendorff suggests relying only on data with alpha of at least 0.8, and drawing tentative conclusions from 0.667.")
    if how == "cohen" and z is None:
        res.note("One rater used a single category throughout, so kappa is 0 by definition and cannot be tested.")
    res.num(name=name, kappa=kap, z=z, p=pv, ci_low=lo, ci_high=hi, n=n, k=k, cats=int(long.nunique()), agree=100 * raw_agree, conf=100 * (1 - a))
    res.flag(interval=how == "cohen", tested=z is not None)
    pairs = np.eye(k) * 100
    for i, j in itertools.combinations(range(k), 2):
        ok = ~np.isnan(M[:, i]) & ~np.isnan(M[:, j])
        pairs[i, j] = pairs[j, i] = 100 * (M[ok, i] == M[ok, j]).mean() if ok.any() else np.nan
    res.table("Same code given, % of items", pd.DataFrame(pairs, columns=cs).assign(Rater=cs)[["Rater", *cs]])
    if how == "cohen":
        fig = theme.heat(tab, levels, levels, "Number of items", "{:.0f}", xlabel=cs[1], ylabel=cs[0])
    else:
        fig = theme.heat(pairs, cs, cs, "Same code, % of items", "{:.0f}", lo=0, hi=100)
    res.figure("agreement", "Agreement", fig)
    return res
