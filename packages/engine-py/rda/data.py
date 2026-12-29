"""Reading files, describing columns, and preparing input for a test.

Nothing here removes or fills a value silently: every exclusion is written to the
Result's step log, and imputation only happens through `apply_qc`, which runs the
choices the user accepted."""
import csv
import io
import zipfile
from xml.etree import ElementTree
import pandas as pd
from . import xvg
from .result import AnalysisError


WORDS = (".docx", ".txt")


def _decode(raw):
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", "replace")


def _is_table(text):
    """Whether a .txt file holds a table: the same number of short cells in every line, or one column of numbers."""
    lines = [l for l in text.splitlines() if l.strip()][:200]
    if len(lines) < 2:
        return False
    sep = max([",", ";", "\t"], key=lines[0].count)
    rows = list(csv.reader(lines, delimiter=sep))
    k = len(rows[0])
    if k == 1:
        return bool(pd.to_numeric(pd.Series([r[0] if r else "" for r in rows[1:]]), errors="coerce").notna().mean() > 0.8)
    ends = lambda r: bool(r) and r[-1].rstrip().endswith((".", "?", "!", "।"))
    return all(len(c) <= 60 for c in rows[0]) and not ends(rows[0]) and sum(map(ends, rows)) < 0.3 * len(rows) and sum(len(r) == k for r in rows) >= 0.9 * len(rows)


def paragraphs(raw, filename):
    """The paragraphs of a Word or text file."""
    if filename.lower().endswith(".docx"):
        w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            root = ElementTree.fromstring(z.read("word/document.xml"))
        part = {w + "t": lambda e: e.text or "", w + "tab": lambda e: " ", w + "br": lambda e: " "}
        out = ["".join(part[e.tag](e) for e in p.iter() if e.tag in part) for p in root.iter(w + "p")]
    else:
        out = _decode(raw).splitlines()
    return [p.strip() for p in out if p.strip()]


def read_documents(files):
    """Several Word or text files: one row per file."""
    try:
        rows = [{"File": n, "Text": "\n".join(paragraphs(b, n))} for n, b in files]
    except Exception as e:
        raise AnalysisError("parse", f"One of the files could not be read as text: {e}")
    empty = [r["File"] for r in rows if not r["Text"]]
    if empty:
        raise AnalysisError("empty", f"'{empty[0]}' contains no text.")
    return pd.DataFrame(rows)


def read_table(raw, filename, sheet=0):
    name = filename.lower()
    try:
        if name.endswith((".xlsx", ".xlsm")):
            df = pd.read_excel(io.BytesIO(raw), sheet_name=sheet, engine="openpyxl")
        elif name.endswith(".xls"):
            df = pd.read_excel(io.BytesIO(raw), sheet_name=sheet, engine="xlrd")
        elif name.endswith(".xvg"):
            df = xvg.read(raw.decode("utf-8", "replace"), filename)
        elif name.endswith(".docx") or name.endswith(".txt") and not _is_table(_decode(raw)):
            text = paragraphs(raw, filename)
            df = pd.DataFrame({"Paragraph": range(1, len(text) + 1), "Text": text})
        elif name.endswith((".csv", ".tsv", ".txt")):
            text = _decode(raw)
            first = text.split("\n", 1)[0]
            sep = "\t" if name.endswith(".tsv") else max([",", ";", "\t"], key=first.count)
            df = pd.read_csv(io.StringIO(text), sep=sep)
        else:
            raise AnalysisError("format", "Please upload a CSV, TSV, Excel, Word (.docx), text or GROMACS .xvg file.")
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
