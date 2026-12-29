import warnings
import numpy as np
import pandas as pd
from statsmodels.tsa.stattools import adfuller, kpss
from rda import Result, AnalysisError, reg, theme, ts, util


def run(df, p):
    vs, kind, a, ask = reg.names(p, "values", "series"), p.get("trend", "c"), util.alpha_of(p), int(float(p.get("lags", -1)))
    if len(vs) > 10:
        raise AnalysisError("too_many", "Please choose at most ten series.")
    res = Result("Augmented Dickey-Fuller and KPSS tests")
    d, clock = ts.series(df, p, res, vs, 15)
    if ask > (len(d) - 1) // 2 - 4:
        raise AnalysisError("lags", f"{ask} lags are too many for {len(d)} time points.")
    rows, orders, first = [], [], None
    for c in vs:
        x, found = d[c].to_numpy(), None
        for k, word in enumerate(("Level", "First difference", "Second difference")):
            z = np.diff(x, k)
            if np.ptp(z) < 1e-10 * max(np.abs(x).max(), 1e-300):
                raise AnalysisError("constant", f"'{c}' is a perfectly straight line, so it cannot be tested.")
            r = kind if k == 0 else "c"
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                s, pv, used, m, crit = adfuller(z, None if ask < 0 else ask, regression=r, autolag="AIC" if ask < 0 else None)[:5]
                short = int(4 * (len(z) / 100) ** 0.25)
                q, qp, _, qc = kpss(z, regression=r, nlags=short)
            t = dict(s=s, p=pv, lags=used, q=q, qp=qp)
            if first is None:
                first = t
            if found is None and pv < a and qp >= a:
                found = k
            if k < 2 or found == 2:
                rows.append({"Series": c, "Form": word, "ADF": s, "ADF lags": used, "ADF p": pv, "ADF 5% limit": crit["5%"], "KPSS": q, "KPSS lags": short, "KPSS p": f"< 0.01" if qp <= 0.01 else "> 0.1" if qp >= 0.1 else f"{qp:.3f}",
                             "KPSS 5% limit": qc["5%"], "Verdict": "stationary" if pv < a and qp >= a else "not stationary" if pv >= a and qp < a else "tests disagree"})
            if k == 1 and found is not None:
                break
        orders.append(f"{c} {found if found is not None else 'unclear'}")
    A, K = first["p"] < a, first["qp"] >= a
    res.num(series=vs[0], n=len(d), adf=first["s"], adf_p=first["p"], adf_lags=first["lags"], kpss=first["q"], kpss_p=first["qp"], kpss_word="< 0.01" if first["qp"] <= 0.01 else "> 0.1" if first["qp"] >= 0.1 else f"= {first['qp']:.3f}", orders=", ".join(orders), around="straight trend" if kind == "ct" else "constant level")
    res.flag(stationary=A and K, unit=not A and not K, mixed=A != K)
    res.table("Tests", pd.DataFrame(rows))
    res.note("The KPSS p value comes from a table that only covers 0.01 to 0.1.")
    res.note("A sudden break in the series, or a seasonal pattern, can make a stationary series look as if it were not.")
    if len(d) < 40:
        res.note("With fewer than about 40 time points these tests have little power.")
    show = vs[:5]
    fig, axs = theme.new(7, 1.5 * len(show) + 0.6, nrows=len(show), ncols=2, sharex=True, squeeze=False)
    for i, c in enumerate(show):
        axs[i, 0].plot(clock.x, d[c], color=theme.COLORS[0], linewidth=1.2)
        axs[i, 1].plot(clock.x[1:], np.diff(d[c]), color=theme.COLORS[1], linewidth=1)
        axs[i, 0].set_ylabel(c)
    axs[0, 0].set_title("Level")
    axs[0, 1].set_title("First difference")
    for ax in axs[-1]:
        clock.ticks(ax)
    res.figure("series", "Series and first differences", fig)
    return res
