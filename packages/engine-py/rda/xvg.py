"""GROMACS .xvg files: the values GROMACS already calculated, read as a table."""
import re
import pandas as pd
from .result import AnalysisError


def _plain(s):
    """Grace markup to plain text: 'nm\\S2\\N' becomes 'nm²'."""
    s = re.sub(r"\\S2\\N", "²", s)
    s = re.sub(r"\\S3\\N", "³", s)
    return re.sub(r"\\(f\{[^}]*\}|x|[a-zA-Z0-9])", "", s).strip()


def read(text, filename):
    xlab, ylab, legends, blocks = "X", "Value", {}, [[]]
    for i, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("@"):
            m = re.match(r'@\s*(xaxis|yaxis)\s+label\s+"(.*)"', line)
            if m:
                if m[1] == "xaxis":
                    xlab = _plain(m[2]) or xlab
                else:
                    ylab = _plain(m[2]) or ylab
            m = re.match(r'@\s*s(\d+)\s+legend\s+"(.*)"', line)
            if m:
                legends[int(m[1])] = _plain(m[2])
            continue
        if line.startswith("&"):
            blocks.append([])
            continue
        try:
            blocks[-1].append([float(v) for v in line.split()])
        except ValueError:
            raise AnalysisError("parse", f"Line {i} of {filename} is not a row of numbers.")
    blocks = [b for b in blocks if b]
    if not blocks:
        raise AnalysisError("empty", f"{filename} has no data rows.")
    if any(len(r) != len(b[0]) or len(r) < 2 for b in blocks for r in b):
        raise AnalysisError("parse", f"The rows of {filename} do not all have the same number of columns. The file may be cut off.")
    x = [r[0] for r in blocks[0]]
    if any([r[0] for r in b] != x for b in blocks[1:]):
        raise AnalysisError("parse", f"{filename} holds several data sets with different X values. Please save them as separate files.")
    cols = [list(c) for b in blocks for c in list(zip(*b))[1:]]
    unit = re.search(r"\([^()]*\)\s*$", ylab)
    names = []
    for i in range(len(cols)):
        n = legends.get(i) or (ylab if len(cols) == 1 else f"{ylab} {i + 1}")
        if unit and "(" not in n:
            n = f"{n} {unit[0].strip()}"
        names.append(n)
    names = [n if names.count(n) == 1 else f"{i + 1} {n}" for i, n in enumerate(names)]
    return pd.DataFrame(dict(zip(names, cols))).pipe(lambda d: (d.insert(0, xlab, x), d)[1])


def join(tables):
    """Several files side by side, matched on time. `tables` is [(filename, frame)]."""
    label = tables[0][1].columns[0]
    out, stems = None, [n.rsplit("/", 1)[-1].rsplit(".", 1)[0] for n, _ in tables]
    if len(set(stems)) != len(stems):
        raise AnalysisError("duplicate_column", "Two of the files have the same name. Please rename one, because the names label the lines.")
    for (name, d), stem in zip(tables, stems):
        if d.columns[0] != label:
            raise AnalysisError("units", f"The first columns differ: '{label}' and '{d.columns[0]}' in {name}. Please export all files with the same time unit.")
        if d[label].duplicated().any():
            raise AnalysisError("duplicate_time", f"{name} lists the same time twice, so it cannot be matched with the other files.")
        ren = {}
        for c in d.columns[1:]:
            unit = re.search(r"\([^()]*\)\s*$", c)
            ren[c] = f"{stem} {unit[0]}" if len(d.columns) == 2 and unit else stem if len(d.columns) == 2 else f"{stem} {c}"
        d = d.rename(columns=ren)
        out = d if out is None else out.merge(d, on=label, how="outer")
    return out.sort_values(label, ignore_index=True)
