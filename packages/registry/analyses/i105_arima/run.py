import warnings
import numpy as np
import pandas as pd
from scipy import optimize, signal, stats
from statsmodels.tsa.statespace.sarimax import SARIMAX
from statsmodels.tsa.stattools import acf, kpss
from rda import Result, AnalysisError, theme, ts, util


def diff(x, d, D, m):
    for _ in range(D):
        x = x[m:] - x[:-m]
    return np.diff(x, d)


def poly(short, long, m, sign):
    """Coefficients of the product of an ordinary and a seasonal lag polynomial."""
    a, b = np.r_[1, sign * np.asarray(short)], np.zeros(m * len(long) + 1)
    b[0] = 1
    b[m * np.arange(1, len(long) + 1)] = sign * np.asarray(long)
    return np.convolve(a, b)


def quick(w, o, s, const):
    """Conditional least squares: a fast stand-in for the likelihood while searching. Returns AICc and starting values."""
    p, q, P, Q, m = o[0], o[2], s[0], s[2], s[3]
    cut = np.cumsum([p, q, P, Q])

    def split(b):
        return poly(b[:p], b[cut[1]:cut[2]], m, -1), poly(b[p:cut[1]], b[cut[2]:cut[3]], m, 1), b[-1] if const else 0.0

    def left(b):
        ar, ma, c = split(b)
        if np.abs(np.roots(ar)).max(initial=0) > 0.995 or np.abs(np.roots(ma)).max(initial=0) > 0.995:
            return np.full(len(w), 1e3 * w.std() + 1)
        return signal.lfilter(ar, ma, w - c)
    k = cut[3] + const
    f = lambda b: np.log((left(b) ** 2).mean() + 1e-300)
    b0 = np.r_[np.full(cut[3], 0.05), [w.mean()] if const else []]
    r = optimize.minimize(f, b0, method="L-BFGS-B") if k else None
    v, n = (r.fun if k else f(b0)), len(w)
    if n - k - 2 <= 0:
        return np.inf
    return n * v + 2 * (k + 1) * n / (n - k - 2)


def exact(x, o, s, const, polish=True):
    """Exact maximum likelihood for the differenced series. Steps are scaled so that the search is well behaved."""
    unit = max(diff(x, o[1], s[1], s[3]).std(), 1e-300)
    mod = SARIMAX(x / unit, order=o, seasonal_order=s if s[3] > 1 else (0, 0, 0, 0), trend="c" if const else "n", simple_differencing=True)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        r = mod.fit(disp=0, maxiter=200, cov_type="none")
        if polish:
            r = mod.fit(start_params=r.params, disp=0, maxiter=200, method="bfgs", gtol=1e-7, cov_type="approx")
    return r, unit


def ahead(x, o, s, const, r, unit, h):
    """Forecast on the scale of x, from the whole undifferenced series."""
    full = SARIMAX(x / unit, order=o, seasonal_order=s if s[3] > 1 else (0, 0, 0, 0), trend="c" if const else "n", use_exact_diffuse=o[1] + s[1] > 0)
    f = full.filter(r.params).get_forecast(h)
    return np.asarray(f.predicted_mean) * unit, np.asarray(f.se_mean) * unit


def aicc(r, n):
    k = len(r.params)
    return -2 * r.llf + 2 * k * n / max(n - k - 1, 1)


def typed(text, what):
    try:
        v = [int(t) for t in str(text).replace(";", ",").split(",")]
    except ValueError:
        v = []
    if len(v) != 3 or min(v) < 0 or v[0] > 5 or v[1] > 2 or v[2] > 5:
        raise AnalysisError("order", f"Please type the {what} order as three whole numbers, such as 1,1,1; at most 5, 2 and 5.")
    return tuple(v)


def search(x, m, may, res):
    D = 0
    if m > 1 and len(x) >= 3 * m:
        _, se, re = ts.stl(x, m)
        D = int(re.var() < 0.36 * (se + re).var())
    d, w = 0, diff(x, 0, D, m)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        while d < 2 and np.ptp(w) > 0 and kpss(w, regression="c", nlags=int(3 * np.sqrt(len(w)) / 13))[1] < 0.05:
            d, w = d + 1, np.diff(w)
    w = diff(x, d, D, m)
    if np.ptp(w) <= 1e-9 * max(np.abs(x).max(), 1e-300):
        raise AnalysisError("no_variation", "After differencing nothing is left to model; the series follows a perfectly regular pattern.")
    top = 2 if m > 1 and len(w) > 3 * m else 0
    seen = {}

    def go(p, q, P, Q, c):
        k = (p, q, P, Q, c)
        if k not in seen and 0 <= p <= 4 and 0 <= q <= 4 and 0 <= P <= top and 0 <= Q <= top and p + q + P + Q <= 5 and (not c or may and d + D < 2):
            seen[k] = quick(w, (p, d, q), (P, D, Q, m), c)
        return seen.get(k, np.inf)
    c0 = bool(may and d + D < 2)
    T = min(top, 1)
    for k in ((2, 2, T, T), (0, 0, 0, 0), (1, 0, T, 0), (0, 1, 0, T)):
        go(*k, c0)
    go(0, 0, 0, 0, False)
    while True:
        b = min(seen, key=seen.get)
        p, q, P, Q, c = b
        for e in ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1), (1, 1, 0, 0), (0, 0, 1, 1), (1, -1, 0, 0), (0, 0, 1, -1)):
            for g in (1, -1):
                go(p + g * e[0], q + g * e[1], P + g * e[2], Q + g * e[3], c)
        go(p, q, P, Q, not c)
        if min(seen, key=seen.get) == b:
            break
    best = sorted(seen, key=seen.get)[:4]
    fits = []
    for p, q, P, Q, c in best:
        try:
            r, unit = exact(x, (p, d, q), (P, D, Q, m), c, False)
            fits.append((aicc(r, len(w)), (p, d, q), (P, D, Q, m), c))
        except (np.linalg.LinAlgError, ValueError):
            pass
    if not fits:
        raise AnalysisError("no_fit", "No model could be fitted to this series.")
    res.step(f"Compared {len(seen)} models by a fast approximation and the best {len(fits)} by exact likelihood; d = {d}, D = {D}.")
    o, s, c = min(fits, key=lambda f: f[0])[1:]
    return o, s, c, *exact(x, o, s, c)


def run(df, p):
    y, h, a, log = p["value"], int(p.get("ahead", 12)), util.alpha_of(p), bool(p.get("log"))
    res = Result("ARIMA model, exact maximum likelihood")
    d, clock = ts.series(df, p, res, [y], 20, most=2000)
    v = d[y].to_numpy()
    if log and (v <= 0).any():
        raise AnalysisError("not_positive", "The logarithm needs values above zero.")
    x, n, auto = np.log(v) if log else v, len(v), p.get("choose", "auto") == "auto"
    if auto:
        m = 1 if not float(p.get("period", 0) or 0) and clock.season() is None else ts.period(p, clock, res)
    else:
        o, S = typed(p.get("order"), "model"), typed(p.get("seasonal") or "0,0,0", "seasonal")
        m = ts.period(p, clock, res) if any(S) else 1
        if any(S) and m < 2:
            raise AnalysisError("period", "A seasonal order needs a season of at least 2 points.")
    if m > 60:
        raise AnalysisError("period", f"A season of {m} points is too long for this model in a browser. Please use at most 60, or 1 for no season.")
    if auto:
        o, s, const, r, unit = search(x, m, p.get("constant", True), res)
    else:
        s = (*S, m)
        w = diff(x, o[1], s[1], m)
        if len(w) < 10 + sum(o) + sum(S) or np.ptp(w) <= 1e-9 * max(np.abs(x).max(), 1e-300):
            raise AnalysisError("order", "Too little is left of the series after taking these differences.")
        const = bool(p.get("constant", True)) and o[1] + s[1] < 2
        try:
            r, unit = exact(x, o, s, const)
        except np.linalg.LinAlgError:
            raise AnalysisError("no_fit", "This model could not be fitted. Please try a smaller order.")
    seasonal = m > 1 and any(s[:3])
    model = f"ARIMA({o[0]},{o[1]},{o[2]})" + (f"({s[0]},{s[1]},{s[2]})[{m}]" if seasonal else "") + ((" with mean" if o[1] + s[1] == 0 else " with drift") if const else "")
    nw = len(diff(x, o[1], s[1], m))
    k = len(r.params)
    llf = r.llf - nw * np.log(unit)
    f, se = ahead(x, o, s, const, r, unit, h)
    back = np.exp if log else (lambda q: q)
    out = pd.DataFrame({"Time": clock.ahead(h).labels, "Forecast": back(f)})
    for c in sorted({0.8, 1 - a}):
        z = stats.norm.ppf((1 + c) / 2)
        out[f"{100 * c:g}% low"], out[f"{100 * c:g}% high"] = back(f - z * se), back(f + z * se)
    lo, hi = out[f"{100 * (1 - a):g}% low"], out[f"{100 * (1 - a):g}% high"]
    e = np.asarray(r.standardized_forecasts_error[0]) * np.sqrt(r.params[-1])
    lags = min(2 * m if m > 1 else 10, nw // 5)
    free = k - 1 - const
    lags = max(lags, free + 3)
    rho = acf(e, nlags=lags, fft=False)
    lb = nw * (nw + 2) * (rho[1:] ** 2 / (nw - np.arange(1, lags + 1))).sum()
    lb_p = stats.chi2.sf(lb, lags - free)
    # Trial: refit the same model without the last points and compare with a simple rule.
    q = min(h, n // 5)
    mape = naive = None
    if q >= 1 and len(diff(x[:-q], o[1], s[1], m)) >= 10 + k and (v[-q:] != 0).all():
        try:
            g = ahead(x[:-q], o, s, const, *exact(x[:-q], o, s, const, False), q)[0]
            old = v[:-q]
            rule = np.array([old[len(old) - m + i % m] for i in range(q)]) if m > 1 and len(old) >= m else np.full(q, old[-1])
            off = lambda t: 100 * np.abs((v[-q:] - t) / v[-q:]).mean()
            mape, naive = off(back(g)), off(rule)
        except (np.linalg.LinAlgError, ValueError):
            pass
    res.num(value=y, n=n, model=model, loglik=llf, aic=-2 * llf + 2 * k, bic=-2 * llf + k * np.log(nw), sigma2=r.params[-1] * unit ** 2, next=out["Forecast"][0], next_time=out["Time"][0], next_low=lo[0], next_high=hi[0], end=out["Forecast"].iloc[-1], end_time=out["Time"].iloc[-1], end_low=lo.iloc[-1], end_high=hi.iloc[-1],
            lb=lb, lb_df=lags - free, lb_p=lb_p, tested=q, mape=mape, naive=naive, conf=100 * (1 - a), scale=f"the logarithm of {y}" if log else y)
    res.flag(auto=auto, pattern=lb_p < a, trial=mape is not None, useless=mape is not None and mape >= naive)
    res.table("Forecast", out)
    names, est, err = [], np.array(r.params, float), np.array(r.bse, float)
    shown = {"c": "Constant", "L": ""}
    phi = 1 - est[const:const + o[0]].sum()
    for i, t in enumerate(r.model.param_names[:-1]):
        if t == "intercept":
            big = est[const + o[0] + o[2]:const + o[0] + o[2] + s[0]].sum() if seasonal else 0
            C, V, slot = est[i], np.asarray(r.cov_params()), slice(const + o[0] + o[2], const + o[0] + o[2] + s[0])
            g = np.zeros(len(est))
            g[i], g[const:const + o[0]] = 1 / (phi * (1 - big)), C / (phi ** 2 * (1 - big))
            if seasonal:
                g[slot] = C / (phi * (1 - big) ** 2)
            est[i], err[i] = C * unit / (phi * (1 - big)), unit * np.sqrt(g @ V @ g)
            names.append("Mean" if o[1] + s[1] == 0 else "Drift" if s[1] == 0 else "Drift per season")
        else:
            part, lag = t.rsplit(".L", 1) if ".S.L" not in t else (t.split(".S.L")[0] + " seasonal", t.split(".S.L")[1])
            names.append(f"{part.replace('ar', 'AR').replace('ma', 'MA')}, lag {lag}")
    if names:
        with np.errstate(all="ignore"):
            z = est[:-1] / err[:-1]
        res.table("Coefficients", pd.DataFrame({"Term": names, "Estimate": est[:-1], "SE": err[:-1], "z": z, "p": 2 * stats.norm.sf(np.abs(z))}))
    res.table("Fit", util.one_row(**{"Log-likelihood": llf, "AIC": -2 * llf + 2 * k, "AICc": aicc(r, nw) + 2 * nw * np.log(unit), "BIC": -2 * llf + k * np.log(nw), "Residual variance": est[-1] * unit ** 2, "Ljung-Box": lb, "df": lags - free, "p": lb_p}))
    if mape is not None:
        res.table(f"Trial on the last {q} known points", pd.DataFrame([{"Method": model, "Mean error %": mape}, {"Method": "Repeat the last season" if m > 1 else "Repeat the last value", "Mean error %": naive}]))
    if log:
        res.note("Forecasts of the logarithm were turned back with the exponential, which gives the middle (median) of the likely values, not their mean.")
    if auto:
        res.note("Intervals do not include the uncertainty from choosing the model, so they are somewhat too narrow.")
    nxt = clock.ahead(h)
    fig, ax = theme.new(6.2, 3.4)
    ax.plot(clock.x, v, color=theme.COLORS[0], linewidth=1.2, label="Observed")
    fx = nxt.x
    ax.fill_between(fx, lo, hi, color=theme.COLORS[1], alpha=0.2, linewidth=0, label=f"{100 * (1 - a):g}% interval")
    ax.plot(fx, back(f), color=theme.COLORS[1], linewidth=1.4, marker="o" if h == 1 else "", label="Forecast")
    clock.ticks(ax, nxt)
    ax.set_ylabel(y)
    ax.legend(loc="upper left")
    res.figure("forecast", "Forecast", fig)
    fig, axs = theme.new(7, 2.8, ncols=2)
    axs[0].plot(clock.x[-nw:], e * unit, color=theme.COLORS[0], linewidth=0.9)
    axs[0].axhline(0, color="black", linewidth=0.8)
    axs[0].set_ylabel("Residual")
    clock.ticks(axs[0])
    axs[1].bar(range(1, lags + 1), rho[1:], color=theme.COLORS[0], width=0.4)
    for b in (-1.96 / np.sqrt(nw), 0, 1.96 / np.sqrt(nw)):
        axs[1].axhline(b, color="black", linewidth=0.8, linestyle="--" if b else "-")
    axs[1].set_xlabel("Lag")
    axs[1].set_ylabel("Autocorrelation of residuals")
    res.figure("residuals", "Residual checks", fig)
    return res
