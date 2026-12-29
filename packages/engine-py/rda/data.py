"""Reading files, describing columns, and preparing input for a test.

Nothing here removes or fills a value silently: every exclusion is written to the
Result's step log, and imputation only happens through `apply_qc`, which runs the
choices the user accepted."""
import io
import pandas as pd
from . import xvg
from .result import AnalysisError


def read_table(raw, filename, sheet=0):
    name = filename.lower()
    try:
        if name.endswith((".xlsx", ".xlsm")):
            df = pd.read_excel(io.BytesIO(raw), sheet_name=sheet, engine="openpyxl")
        elif name.endswith(".xls"):
            df = pd.read_excel(io.BytesIO(raw), sheet_name=sheet, engine="xlrd")
        elif name.endswith(".xvg"):
            df = xvg.read(raw.decode("utf-8", "replace"), filename)
        elif name.endswith((".csv", ".tsv", ".txt")):
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = raw.decode("cp1252")
            first = text.split("\n", 1)[0]
            sep = "\t" if name.endswith(".tsv") else max([",", ";", "\t"], key=first.count)
            df = pd.read_csv(io.StringIO(text), sep=sep)
        else:
            raise AnalysisError("format", "Please upload a CSV, TSV, Excel or GROMACS .xvg file.")
    except AnalysisError:
        raise
    except Exception as e:
        raise AnalysisError("parse", f"The file could not be read as a table: {e}")
    df.columns = [str(c).strip() for c in df.columns]
    if df.columns.duplicated().any():
        dup = df.columns[df.columns.duplicated()][0]
        raise AnalysisError("duplicate_column", f"Two columns are both named '{dup}'. Please rename one.")
    if df.empty:
        raise AnalysisError("empty", "The file has a header but no rows.")
    return df


def _n(k, one, many):
    return f"{int(k)} {one if k == 1 else many}"


def describe_columns(df):
    out = []
    for c in df.columns:
        s = df[c]
        levels = int(s.nunique())
        numeric = pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s)
        as_num = pd.to_numeric(s, errors="coerce")
        bad = 0 if numeric else int((as_num.isna() & s.notna()).sum())
        mostly = (not numeric) and s.notna().sum() > 0 and 0 < bad <= 0.2 * s.notna().sum()
        out.append({
            "name": c, "kind": "numeric" if numeric else "category",
            "missing": int(s.isna().sum()), "levels": levels, "n": int(s.notna().sum()),
            "suspectText": bad if mostly else 0,
            "integer": bool(numeric and (s.dropna() % 1 == 0).all()),
        })
    return out


def apply_qc(df, actions):
    """Run the accepted clean-up choices, returning the new table and a log."""
    log = []
    df = df.copy()
    for a in actions:
        c, kind = a.get("column"), a["kind"]
        if kind == "to_numeric":
            before = df[c].notna().sum()
            df[c] = pd.to_numeric(df[c], errors="coerce")
            log.append(f"Converted '{c}' to numbers; {_n(before - df[c].notna().sum(), 'text entry', 'text entries')} became missing.")
        elif kind == "drop_missing":
            n = len(df)
            df = df.dropna(subset=[c])
            log.append(f"Removed {_n(n - len(df), 'row', 'rows')} with a missing value in '{c}'.")
        elif kind in ("impute_mean", "impute_median"):
            n = int(df[c].isna().sum())
            v = df[c].mean() if kind == "impute_mean" else df[c].median()
            df[c] = df[c].fillna(v)
            log.append(f"Filled {_n(n, 'missing value', 'missing values')} in '{c}' with the column {kind[7:]} ({v:.6g}).")
        elif kind == "drop_duplicates":
            n = len(df)
            df = df.drop_duplicates()
            log.append(f"Removed {_n(n - len(df), 'exact duplicate row', 'exact duplicate rows')}.")
        else:
            raise AnalysisError("qc_action", f"Unknown clean-up step: {kind}")
    return df.reset_index(drop=True), log


def need(df, *cols):
    for c in cols:
        if not c or c not in df.columns:
            raise AnalysisError("column", "Please choose a column for every required field.")


def numeric(df, col):
    need(df, col)
    if not pd.api.types.is_numeric_dtype(df[col]) or pd.api.types.is_bool_dtype(df[col]):
        raise AnalysisError("not_numeric", f"'{col}' contains text. Convert it to numbers in the data check step first.")
    return df[col].astype(float)


def complete(df, cols, res, numeric_cols=()):
    """Complete cases for the columns in use, with the exclusion logged."""
    need(df, *cols)
    if len(set(cols)) != len(cols):
        raise AnalysisError("same_column", "Please choose a different column for each field.")
    for c in numeric_cols:
        numeric(df, c)
    d = df[list(cols)].dropna()
    k = len(df) - len(d)
    res.step(f"Excluded {k} of {len(df)} rows with a missing value in the columns used." if k
             else f"All {len(df)} rows were complete for the columns used; none were excluded.")
    return d


def groups(df, value, group, res, exactly=None, at_least=2, min_n=2):
    d = complete(df, [value, group], res, [value])
    out = {str(k): g[value].astype(float).to_numpy() for k, g in d.groupby(group, sort=True)}
    if exactly and len(out) != exactly:
        raise AnalysisError("group_count", f"This test needs exactly {exactly} groups; '{group}' has {len(out)}.")
    if len(out) < at_least:
        raise AnalysisError("group_count", f"This test needs at least {at_least} groups; '{group}' has {len(out)}.")
    small = [k for k, v in out.items() if len(v) < min_n]
    if small:
        raise AnalysisError("group_size", f"Every group needs at least {min_n} values; too few in: {', '.join(small)}.")
    return out
