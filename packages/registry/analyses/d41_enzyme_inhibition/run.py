import numpy as np
from rda import Result, AnalysisError, curve, data, theme, util


def competitive(z, v, km, ki):
    return v * z[0] / (km * (1 + z[1] / ki) + z[0])


def uncompetitive(z, v, km, ki):
    return v * z[0] / (km + z[0] * (1 + z[1] / ki))


def noncompetitive(z, v, km, ki):
    return v * z[0] / ((km + z[0]) * (1 + z[1] / ki))


def mixed(z, v, km, ki, kiu):
    return v * z[0] / (km * (1 + z[1] / ki) + z[0] * (1 + z[1] / kiu))


def run(df, p):
    s, i, r, want, a = p["substrate"], p["inhibitor"], p["rate"], p.get("model", "best"), util.alpha_of(p)
    res = Result("Enzyme inhibition models, nonlinear least squares")
    d = data.complete(df, [s, i, r], res, [s, i, r]).astype(float)
    if len(d) and (d[[s, i]] < 0).any().any():
        raise AnalysisError("negative", "Concentrations cannot be negative.")
    levels = np.unique(d[i])
    if len(levels) < 2 or not (levels > 0).any() or (d.loc[d[s] > 0, s].nunique() < 3) or d[r].nunique() < 2:
        raise AnalysisError("no_variation", f"At least two values of '{i}' and three values of '{s}' above zero are needed.")
    z, y = np.vstack([d[s], d[i]]), d[r].to_numpy()
    V, K, I = 1.2 * y.max(), np.median(z[0][z[0] > 0]), np.median(levels[levels > 0])
    three = [(V, K * m, I * n) for m in (0.5, 1.5) for n in (0.3, 1, 3)]
    names = ["Vmax", "Km", "Ki"]
    models = {"Competitive": (competitive, names, three), "Uncompetitive": (uncompetitive, names, three), "Noncompetitive": (noncompetitive, names, three),
              "Mixed": (mixed, names + ["Ki (with substrate bound)"], [(*q, q[2] * n) for q in three for n in (1, 5)])}
    name, f, compared = curve.best_of(models, z, y, None if want == "best" else want, lambda est: (est > 0).all())
    lo, hi = f.ci("Ki", a)
    res.num(model=name, ki=f["Ki"], ki_se=f.se[2], ki_low=lo, ki_high=hi, km=f["Km"], vmax=f["Vmax"], conf=100 * (1 - a), r2=f.r2, s=f.s, n=f.n, aicc=f.aicc, ssr=f.ssr)
    res.flag(compared=want == "best", close=want == "best" and len(compared) > 1 and compared["Difference in AICc"][1] < 2)
    curve.caution(res, f)
    res.table("Fitted constants", f.table(a))
    if want == "best":
        res.table("Types compared", compared)
        if len(compared) < 4:
            res.note("Types that could not be fitted with positive constants are left out of the comparison.")
        res.note("A lower AICc means a better balance between closeness of fit and number of constants. A difference below 2 is not convincing.")
    fig, ax = theme.new(4.8)
    fig2, ax2 = theme.new(4.8)
    for j, c in enumerate(levels[:7]):
        k = z[1] == c
        col, lab = theme.COLORS[j], f"{c:g}"
        ax.scatter(z[0][k], y[k], s=18, color=col, linewidths=0, alpha=0.8, label=lab)
        xs = np.linspace(0, z[0].max(), 200)
        ax.plot(xs, f.f(np.vstack([xs, np.full(200, c)]), *f.est), color=col)
        ok = k & (z[0] > 0) & (y > 0)
        if ok.any():
            ax2.scatter(1 / z[0][ok], 1 / y[ok], s=18, color=col, linewidths=0, alpha=0.8, label=lab)
            x2 = np.array([z[0][ok].min(), z[0][ok].max()])
            ax2.plot(1 / x2, 1 / f.f(np.vstack([x2, np.full(2, c)]), *f.est), color=col)
    if len(levels) > 7:
        res.note("Only the first seven inhibitor concentrations are drawn; all were used in the fit.")
    ax.set_xlabel(s)
    ax.set_ylabel(r)
    ax2.set_xlabel(f"1 / {s}")
    ax2.set_ylabel(f"1 / {r}")
    ax.legend(title=i)
    ax2.legend(title=i)
    res.figure("curve", "Rate curves at each inhibitor concentration", fig)
    res.figure("double", "Lineweaver-Burk plot", fig2)
    return res
