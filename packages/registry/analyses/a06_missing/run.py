import pandas as pd
from rda import Result, data, theme


def run(df, p):
    res = Result("Missing-value summary")
    cols = p.get("values") or list(df.columns)
    data.need(df, *cols)
    m = df[cols].isna()
    per = m.sum()
    full = int((~m.any(axis=1)).sum())
    res.num(rows=len(df), columns=len(cols), cells=int(m.size), missing=int(per.sum()), missing_pct=100 * per.sum() / m.size,
            complete=full, complete_pct=100 * full / len(df), worst=str(per.idxmax()), worst_pct=100 * per.max() / len(df))
    res.flag(any=per.sum() > 0)
    res.table("Missing values by column", pd.DataFrame({"Column": cols, "Present": len(df) - per.values, "Missing": per.values,
                                                         "Percent missing": 100 * per.values / len(df)}))
    pat = m.apply(lambda r: ", ".join(c for c in cols if r[c]) or "(complete)", axis=1).value_counts()
    res.table("Missing-data patterns", pd.DataFrame({"Missing in": pat.index, "Rows": pat.values}))
    res.note("No value was filled in here. Imputation is offered in the data check step and runs only if you accept it.")
    fig, ax = theme.new(max(3.6, 0.45 * len(cols) + 1.6))
    ax.imshow(m.to_numpy(), aspect="auto", cmap="Greys", vmin=0, vmax=1, interpolation="nearest")
    ax.set_xticks(range(len(cols)), cols, rotation=45, ha="right")
    ax.set_ylabel("Data row")
    res.figure("map", "Missing values (dark cells)", fig)
    return res
