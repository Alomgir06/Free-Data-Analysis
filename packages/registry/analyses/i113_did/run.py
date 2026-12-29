import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from rda import Result, AnalysisError, data, reg, theme, ts, util


def fit(y, X, c):
    if c is None:
        return sm.OLS(y, X).fit(cov_type="HC1", use_t=True), len(y) - X.shape[1]
    return sm.OLS(y, X).fit(cov_type="cluster", cov_kwds={"groups": c}, use_t=True), len(np.unique(c)) - 1


def run(df, p):
    y, tr, po, cv, cl, tm, a = p["y"], p["treated"], p["post"], list(p.get("controls") or []), p.get("cluster") or None, p.get("time") or None, util.alpha_of(p)
    res = Result("Difference-in-differences regression")
    d = data.complete(df, [y, tr, po, *cv, *([cl] if cl else []), *([tm] if tm else [])], res, [y])
    if len(d) < 8:
        raise AnalysisError("too_few_rows", "At least eight complete rows are needed.")
    T, yes, no = reg.two_values(d[tr], p.get("yes"), tr)
    A, after, before = reg.two_values(d[po], p.get("after"), po)
    if min((T & A).sum(), (T & ~A).sum(), (~T & A).sum(), (~T & ~A).sum()) < 2:
        raise AnalysisError("group_size", "Each of the four combinations of group and period needs at least two rows.")
    v = d[y].astype(float)
    parts = pd.DataFrame({"Intercept": 1.0, f"{tr}: {yes}": T.astype(float), f"{po}: {after}": A.astype(float), "Difference-in-differences": (T & A).astype(float)}, index=d.index)
    if cv:
        parts = pd.concat([parts, reg.design(d, cv, res)[0].drop(columns="Intercept")], axis=1)
    X = parts.to_numpy()
    if len(d) <= X.shape[1] or np.linalg.matrix_rank(X / np.sqrt((X ** 2).sum(0))) < X.shape[1]:
        raise AnalysisError("collinear", "Some control variables carry the same information as the group or the period. Please remove them.")
    c = pd.factorize(reg.labels(d[cl]))[0] if cl else None
    if cl and len(np.unique(c)) < 4:
        raise AnalysisError("clusters", f"Clustered errors need at least four units; '{cl}' has {len(np.unique(c))}.")
    f, dof = fit(v.to_numpy(), X, c)
    if not f.bse[3] > 1e-12 * max(abs(v).max(), 1e-300):
        raise AnalysisError("no_variation", "The outcome does not vary within the groups, so the effect cannot be tested.")
    q = stats.t.ppf(1 - a / 2, dof)
    t = f.params / f.bse
    pv = 2 * stats.t.sf(np.abs(t), dof)
    m = np.array([[v[T & ~A].mean(), v[T & A].mean()], [v[~T & ~A].mean(), v[~T & A].mean()]])
    pre = None
    if tm:
        w = ts.dates(d[tm], tm, res)
        when = ((w - w.min()) / pd.Timedelta(days=1)).to_numpy(float) if w is not None else d[tm].to_numpy(float) if pd.api.types.is_numeric_dtype(d[tm]) else None
        if when is None:
            raise AnalysisError("time", f"'{tm}' must hold numbers or dates.")
        if when[~A].max() > when[A].min():
            res.note(f"Some rows marked '{before}' are later than some rows marked '{after}'. Please check the period column.")
        if len(np.unique(when[~A])) > 1:
            u = when[~A] - when[~A].min()
            u = u / u.max()
            Z = np.column_stack([np.ones(len(u)), T[~A], u, T[~A] * u])
            cc = None if c is None else c[~A]
            if len(u) > 5 and np.linalg.matrix_rank(Z) == 4 and (c is None or len(np.unique(cc)) > 3):
                g, gd = fit(v.to_numpy()[~A], Z, cc)
                if g.bse[3] > 0:
                    pre = 2 * stats.t.sf(abs(g.params[3] / g.bse[3]), gd)
                    res.table("Trends before the treatment", util.one_row(**{"Difference in change over the whole time before": g.params[3], "SE": g.bse[3], "t": g.params[3] / g.bse[3], "p": pre}))
    res.num(y=y, n=len(d), did=f.params[3], se=f.bse[3], low=f.params[3] - q * f.bse[3], high=f.params[3] + q * f.bse[3], t=t[3], p=pv[3], pre_p=pre, conf=100 * (1 - a), errors=f"clustered (by {cl})" if cl else "heteroskedasticity-robust (HC1)")
    res.flag(significant=pv[3] < a, apart=pre is not None and pre < a, alike=pre is not None and pre >= a)
    res.table("Regression", pd.DataFrame({"Term": list(parts.columns), "Coefficient": f.params, "SE": f.bse, "t": t, "p": pv, "CI low": f.params - q * f.bse, "CI high": f.params + q * f.bse}))
    res.table("Means", pd.DataFrame({"Group": [yes, no, "Difference"], f"{before}": [*m[:, 0], m[0, 0] - m[1, 0]], f"{after}": [*m[:, 1], m[0, 1] - m[1, 1]], "Change": [*(m[:, 1] - m[:, 0]), (m[0, 1] - m[0, 0]) - (m[1, 1] - m[1, 0])]}))
    if cl and len(np.unique(c)) < 30:
        res.note(f"There are only {len(np.unique(c))} units. Clustered errors tend to be too small with fewer than about 30.")
    if not cl:
        res.note("If the same units appear before and after, choose the unit column. Otherwise the standard error is usually wrong.")
    fig, ax = theme.new(5.2)
    if tm and len(np.unique(when)) > 2:
        xs, name = np.unique(when), tm
        for i, (g, k) in enumerate(((T, yes), (~T, no))):
            ax.plot(xs, [v.to_numpy()[g & (when == u)].mean() if (g & (when == u)).any() else np.nan for u in xs], color=theme.COLORS[i], marker="o", markersize=4, label=k)
        ax.axvline((when[~A].max() + when[A].min()) / 2, color="black", linewidth=0.8, linestyle="--")
        if w is not None:
            i = np.unique(np.linspace(0, len(xs) - 1, min(6, len(xs))).astype(int))
            ax.set_xticks(xs[i], [(w.min() + pd.Timedelta(days=u)).strftime("%b %Y") for u in xs[i]], rotation=30, ha="right")
    else:
        name = po
        for i, k in enumerate((yes, no)):
            ax.plot([0, 1], m[i], color=theme.COLORS[i], marker="o", markersize=5, label=k)
        ax.plot([0, 1], [m[0, 0], m[0, 0] + m[1, 1] - m[1, 0]], color=theme.COLORS[0], linestyle="--", linewidth=1, label=f"{yes}, had it changed alike")
        ax.set_xticks([0, 1], [before, after])
        ax.set_xlim(-0.2, 1.2)
    ax.set_xlabel(name)
    ax.set_ylabel(f"Mean {y}")
    ax.legend(title=tr)
    res.figure("means", "Group means over time", fig)
    return res
