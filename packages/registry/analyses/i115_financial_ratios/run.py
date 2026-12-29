import numpy as np
import pandas as pd
from rda import Result, AnalysisError, theme, ts

NAMES = {"revenue": "revenue", "cogs": "cost of goods sold", "ebit": "operating profit", "interest": "interest", "net": "net profit", "current_assets": "current assets", "inventory": "inventory", "receivables": "receivables", "current_liabilities": "current liabilities", "assets": "total assets", "equity": "equity"}
# name, group, items needed, formula, how it is shown in words
RATIOS = [
    ("Gross margin %", "Profitability", ("revenue", "cogs"), lambda v: 100 * (v["revenue"] - v["cogs"]) / v["revenue"], "Net of cost of goods, per 100 of revenue"),
    ("Operating margin %", "Profitability", ("revenue", "ebit"), lambda v: 100 * v["ebit"] / v["revenue"], "Operating profit / revenue"),
    ("Net margin %", "Profitability", ("revenue", "net"), lambda v: 100 * v["net"] / v["revenue"], "Net profit / revenue"),
    ("Return on assets %", "Profitability", ("net", "assets"), lambda v: 100 * v["net"] / v["assets"], "Net profit / total assets"),
    ("Return on equity %", "Profitability", ("net", "equity"), lambda v: 100 * v["net"] / v["equity"], "Net profit / equity"),
    ("Current ratio", "Liquidity", ("current_assets", "current_liabilities"), lambda v: v["current_assets"] / v["current_liabilities"], "Current assets / current liabilities"),
    ("Quick ratio", "Liquidity", ("current_assets", "inventory", "current_liabilities"), lambda v: (v["current_assets"] - v["inventory"]) / v["current_liabilities"], "(Current assets - inventory) / current liabilities"),
    ("Debt to equity", "Debt", ("assets", "equity"), lambda v: (v["assets"] - v["equity"]) / v["equity"], "(Total assets - equity) / equity"),
    ("Debt ratio %", "Debt", ("assets", "equity"), lambda v: 100 * (v["assets"] - v["equity"]) / v["assets"], "(Total assets - equity) / total assets"),
    ("Interest cover", "Debt", ("ebit", "interest"), lambda v: v["ebit"] / v["interest"], "Operating profit / interest"),
    ("Asset turnover", "Efficiency", ("revenue", "assets"), lambda v: v["revenue"] / v["assets"], "Revenue / total assets"),
    ("Inventory turnover", "Efficiency", ("cogs", "inventory"), lambda v: v["cogs"] / v["inventory"], "Cost of goods / inventory"),
    ("Days to collect", "Efficiency", ("receivables", "revenue"), lambda v: 365 * v["receivables"] / v["revenue"], "365 x receivables / revenue"),
    ("Equity multiplier", "DuPont", ("assets", "equity"), lambda v: v["assets"] / v["equity"], "Total assets / equity"),
]


def run(df, p):
    have = {k: p[k] for k in NAMES if p.get(k)}
    if len(have) < 2:
        raise AnalysisError("column", "Please choose at least two items of the accounts.")
    res = Result("Financial ratios and trend analysis")
    if len(set(have.values())) != len(have):
        raise AnalysisError("same_column", "Please choose a different column for each field.")
    cols = list(have.values())
    for c in cols:
        if pd.api.types.is_numeric_dtype(df[c] if c in df else pd.Series(dtype=float)) and df[c].nunique() == 1:
            res.note(f"'{c}' is the same in every year.")
            df[c] = df[c] + np.linspace(0, 1e-9, len(df)) * max(abs(df[c].iloc[0]), 1)
    d, clock = ts.series(df, p, res, cols, 2, need=True)
    v = {k: d[c] for k, c in have.items()}
    years = clock.labels
    rows, words = [], []
    with np.errstate(all="ignore"):
        for name, group, need, f, how in RATIOS:
            if all(k in v for k in need):
                x = f(v).replace([np.inf, -np.inf], np.nan)
                if name == "Return on equity %" and (v["equity"] <= 0).any() or name == "Debt to equity" and (v["equity"] <= 0).any():
                    x = x.where(v["equity"] > 0)
                rows.append((name, group, how, x))
        if not rows:
            raise AnalysisError("no_ratio", "No ratio can be formed from these items. Net profit with revenue, or current assets with current liabilities, would work.")
        for name in ("Net margin %", "Return on equity %", "Current ratio", "Debt to equity"):
            x = next((r[3].iloc[-1] for r in rows if r[0] == name), None)
            if x is not None and np.isfinite(x):
                words.append(f"{name.replace(' %', '').lower()} {x:.1f}%" if "%" in name else f"{name.lower()} {x:.2f}")
        main = "revenue" if "revenue" in v else next(iter(v))
        x, span = v[main], len(d) - 1
        if clock.dated or p.get("time"):
            span = (clock.x[-1] - clock.x[0]) / (365.25 if clock.dated else 1)
        rate = lambda s: 100 * ((s.iloc[-1] / s.iloc[0]) ** (1 / span) - 1) if s.iloc[0] > 0 and s.iloc[-1] > 0 and span > 0 else None
        cagr = rate(x)
        growth = pd.DataFrame({"Item": cols, f"{years[0]}": [s.iloc[0] for s in v.values()], f"{years[-1]}": [s.iloc[-1] for s in v.values()], "Growth per year %": [rate(s) for s in v.values()]})
    if not words:
        words = [f"{r[0]} {r[3].iloc[-1]:.2f}" for r in rows[:3] if np.isfinite(r[3].iloc[-1])] or ["no ratio could be formed for the last year"]
    res.num(**{"from": years[0], "to": years[-1]}, years=len(d), main=have[main], cagr=cagr, latest=", ".join(words))
    res.flag(growth=cagr is not None)
    t = pd.DataFrame([{"Ratio": n, "About": g, **dict(zip(years, x)), "Formula": h} for n, g, h, x in rows])
    res.table("Ratios", t)
    res.table("Growth", growth)
    with np.errstate(all="ignore"):
        res.table("Change from the year before, %", pd.DataFrame([{"Item": c, **dict(zip(years[1:], (100 * (s / s.shift(1) - 1).where(s.shift(1) > 0)).iloc[1:]))} for c, s in zip(cols, v.values())]))
        index = {c: 100 * s / s.iloc[0] for c, s in zip(cols, v.values()) if s.iloc[0] > 0}
        res.table(f"Trend ({years[0]} = 100)", pd.DataFrame([{"Item": c, **dict(zip(years, s))} for c, s in index.items()]))
        if "revenue" in v:
            res.table("Share of revenue, %", pd.DataFrame([{"Item": c, **dict(zip(years, 100 * s / v["revenue"]))} for (k, c), s in zip(have.items(), v.values()) if k in ("cogs", "ebit", "interest", "net")]) if any(k in v for k in ("cogs", "ebit", "interest", "net")) else pd.DataFrame({"Item": [have["revenue"]], years[-1]: [100.0]}))
        if all(k in v for k in ("net", "revenue", "assets", "equity")):
            res.note("Return on equity = net margin x asset turnover x equity multiplier (DuPont). The table shows which of the three moved it.")
    res.note("Ratios use the balance at the end of each year. Some textbooks use the average of two years, which gives slightly different figures.")

    def plot(named, ylabel):
        fig, ax = theme.new(5.2, 3.4)
        for i, (k, s) in enumerate(named.items()):
            ax.plot(clock.x, s, color=theme.COLORS[i % 8], marker="o", markersize=4, label=k)
        ax.set_xticks(clock.x if len(d) <= 12 else clock.x[::int(np.ceil(len(d) / 10))], years if len(d) <= 12 else years[::int(np.ceil(len(d) / 10))])
        ax.set_ylabel(ylabel)
        ax.legend(loc="center left", bbox_to_anchor=(1, 0.5))
        return fig
    pick = {c: index[c] for k, c in have.items() if c in index and k in ("revenue", "ebit", "net", "assets", "equity")} or index
    if pick:
        fig = plot(dict(list(pick.items())[:6]), f"{years[0]} = 100")
        fig.axes[0].axhline(100, color="black", linewidth=0.7, linestyle="--")
        res.figure("trend", f"Trend, {years[0]} = 100", fig)
    prof = {n.replace(" %", ""): x for n, g, _, x in rows if g == "Profitability"}
    if prof:
        res.figure("profit", "Profitability", plot(prof, "%"))
    return res
