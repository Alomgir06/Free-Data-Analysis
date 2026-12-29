import numpy as np
import pandas as pd
from rda import Result, data, theme


def run(df, p):
    row, col = p["row"], p.get("column")
    res = Result("Cross-tabulation" if col else "Frequency table")
    d = data.complete(df, [row, col] if col else [row], res)
    f = d[row].astype(str).value_counts().sort_index()
    top = f.idxmax()
    res.num(n=len(d), row=row, column=col, levels=len(f), top=top, top_n=int(f.max()), top_pct=100 * f.max() / len(d))
    res.flag(crossed=bool(col))
    fig, ax = theme.new(max(3.4, 0.7 * len(f) + 1.5))
    if col:
        t = pd.crosstab(d[row].astype(str), d[col].astype(str))
        res.table("Counts", t.assign(Total=t.sum(axis=1)).reset_index(names=row))
        res.table("Row percentages", (100 * t.div(t.sum(axis=1), axis=0)).reset_index(names=row))
        w = 0.8 / t.shape[1]
        for i, c in enumerate(t.columns):
            ax.bar(np.arange(len(t)) + (i - (t.shape[1] - 1) / 2) * w, t[c], w, label=c)
        ax.set_xticks(range(len(t)), t.index)
        ax.legend(title=col)
    else:
        res.table("Frequencies", pd.DataFrame({row: f.index, "Count": f.values, "Percent": 100 * f.values / len(d),
                                               "Cumulative percent": 100 * f.values.cumsum() / len(d)}))
        ax.bar(f.index, f.values, color=theme.COLORS[0])
    ax.set_xlabel(row)
    ax.set_ylabel("Count")
    res.figure("counts", "Counts by category", fig)
    return res
