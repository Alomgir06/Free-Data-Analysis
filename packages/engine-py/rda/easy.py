"""What the easy mode shows and asks before a test is chosen. No test between groups is run here."""
import pandas as pd
from scipy import stats
from scipy.stats.contingency import expected_freq
from . import data
from .result import clean


def _stray(s):
    if pd.api.types.is_numeric_dtype(s):
        return pd.Series(False, index=s.index)
    return pd.to_numeric(s, errors="coerce").isna() & s.notna()


def look(df, cols, numeric, first=8, extra=4):
    """The chosen columns: a few rows to show, always including rows with an empty cell or stray text."""
    data.need(df, *cols)
    d = df[cols]
    stray = pd.DataFrame({c: _stray(d[c]) if c in numeric else False for c in cols}, index=d.index)
    empty = d.isna()
    bad = (stray | empty).any(axis=1).to_numpy()
    at = sorted(set(range(min(first, len(d)))) | set([i for i, b in enumerate(bad) if b][:extra]))
    return {
        "rows": len(d), "missingRows": int(empty.any(axis=1).sum()), "duplicates": int(df.duplicated().sum()),
        "missing": {c: int(empty[c].sum()) for c in cols},
        "stray": {c: [str(v) for v in d[c][stray[c]].unique()[:4]] for c in cols if stray[c].any()},
        "strayCount": int(stray.to_numpy().sum()),
        "sample": [{"n": i + 1, "cells": [clean(None if pd.isna(v) else v) for v in d.iloc[i]],
                    "bad": [bool(stray.iat[i, j] or empty.iat[i, j]) for j in range(len(cols))]} for i in at],
    }


def _shape(name, v):
    v = v.dropna().astype(float)
    ok = 3 <= len(v) <= 5000 and v.nunique() > 1
    return {"name": str(name), "n": len(v), "p": clean(stats.shapiro(v).pvalue) if ok else None}


def facts(df, kind, cols):
    """What the choice of test rests on: group sizes, the shape of the values, expected counts."""
    data.need(df, *cols)
    d = df[cols].dropna()
    if kind == "groups":
        return {"shapes": [_shape(k, g[cols[0]]) for k, g in d.groupby(cols[1], sort=True)]}
    if kind == "paired":
        if len(cols) == 2:
            return {"shapes": [_shape(f"{cols[0]} - {cols[1]}", d[cols[0]] - d[cols[1]])]}
        return {"shapes": [_shape(c, d[c]) for c in cols]}
    if kind == "numbers":
        return {"shapes": [_shape(c, d[c]) for c in cols]}
    if kind == "counts":
        t = pd.crosstab(d[cols[0]], d[cols[1]])
        return {"shape": list(t.shape), "minExpected": clean(expected_freq(t).min()) if t.size else None}
    if kind == "text":
        t = "".join(d[cols[0]].astype(str))
        return {"bangla": sum("\u0980" <= c <= "\u09ff" for c in t) > 0.3 * max(1, sum(c.isalpha() for c in t))}
    return {}
