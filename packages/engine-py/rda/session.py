"""What the browser worker calls: one open table and one latest result."""
import io
import json
import zipfile
import pandas as pd
from . import data, easy, report, runner, xvg
from .result import AnalysisError, clean

raw = table = None
steps = []
source = ""
last = {}


def _view(df):
    return {"rows": len(df), "columns": data.describe_columns(df),
            "head": [[clean(None if pd.isna(v) else v) for v in r] for r in df.head(50).itertuples(index=False)],
            "duplicates": int(df.duplicated().sum()), "steps": steps}


def _guard(f):
    try:
        return json.dumps({"ok": True, **f()}, allow_nan=False)
    except AnalysisError as e:
        return json.dumps({"ok": False, "code": e.code, "message": e.message})


def sheets(blob, name):
    if not name.lower().endswith((".xlsx", ".xlsm", ".xls")):
        return json.dumps([])
    try:
        return json.dumps(pd.ExcelFile(io.BytesIO(bytes(blob))).sheet_names)
    except Exception:
        return json.dumps([])


def load(blob, name, sheet=0):
    global raw, table, steps, source

    def go():
        global raw, table, steps, source
        df = data.read_table(bytes(blob), name, sheet or 0)
        raw, table, steps, source, = df, df, [], name
        last.clear()
        return _view(df)
    return _guard(go)


def load_many(blobs, names):
    """Several .xvg files opened together become one table, matched on time; several documents, one row per file."""
    global raw, table, steps, source

    def go():
        global raw, table, steps, source
        ns = list(names)
        if all(n.lower().endswith(data.WORDS) for n in ns):
            df = data.read_documents([(n, bytes(b)) for b, n in zip(blobs, ns)])
        else:
            df = xvg.join([(n, data.read_table(bytes(b), n)) for b, n in zip(blobs, ns)])
        raw, table, steps, source = df, df, [], ", ".join(ns)
        last.clear()
        return _view(df)
    return _guard(go)


def qc(actions_json):
    def go():
        global table, steps
        t, s = data.apply_qc(raw, json.loads(actions_json))
        if t.empty:
            raise AnalysisError("empty", "These choices would remove every row, so they were not applied.")
        table, steps = t, s
        return {"before": len(raw), **_view(t)}
    return _guard(go)


def look(cols_json, numeric_json):
    return _guard(lambda: easy.look(table, json.loads(cols_json), json.loads(numeric_json)))


def facts(kind, cols_json):
    return _guard(lambda: easy.facts(table, kind, json.loads(cols_json)))


def run(aid, params_json, packages_json, style):
    path = f"/engine/analyses/{aid}/run.py"
    df = table if table is not None else pd.DataFrame()
    out = runner.run_json(path, df, params_json, packages_json, style, json.dumps(steps))
    last.clear()
    last.update(aid=aid, params=json.loads(params_json), packages=json.loads(packages_json), style=style, df=df, out=json.loads(out), edits={})
    if last["out"]["ok"]:
        for f, e in zip(last["out"]["figures"], runner.describe_figures()):
            f["edit"] = e
    return json.dumps(last["out"])


def edit_figure(i, state_json):
    out = runner.edit_figure(i, state_json)
    if json.loads(out)["ok"]:
        last["edits"][str(i)] = json.loads(state_json)
    return out


def excel(tables_json, renamed, details):
    """The tables as shown, including names the user changed; numbers keep full precision."""
    b = io.BytesIO()
    o = last["out"]
    with pd.ExcelWriter(b, engine="openpyxl") as w:
        for i, t in enumerate(json.loads(tables_json)):
            name = "".join(c for c in t["title"] if c not in "[]:*?/\\'")[:27]
            pd.DataFrame(t["rows"], columns=t["columns"]).to_excel(w, sheet_name=f"{i + 1} {name}".strip(), index=False)
        if details:
            info = [("Test", o["test"])] + [("Step", s) for s in o["steps"]] + [("Note", s) for s in o["notes"]] + [(k, v) for k, v in o["versions"].items()]
            if renamed:
                info.append(("Note", "Names in the tables were changed by the user after the analysis. The numbers were not."))
            pd.DataFrame(info, columns=["Item", "Detail"]).to_excel(w, sheet_name="How it was done", index=False)
    return b.getvalue()


def word(m_json):
    """The result as shown on the page, with the figures as the user edited them."""
    figs = [(f["title"], bytes(runner.figure_bytes(i, "png", 200))) for i, f in enumerate(last["out"]["figures"])]
    return report.build(json.loads(m_json), figs, 200)


MAIN = '''"""Reproduces the result. Needs Python {py} and: pip install -r requirements.txt
Then: python reproduce.py"""
import json
import pandas as pd
from rda import edit, runner

conf = json.load(open("settings.json", encoding="utf8"))
df = pd.read_csv("data.csv") if conf["has_data"] else pd.DataFrame()
res = runner.run("analysis.py", df, conf["params"], conf["packages"], conf["style"], conf["steps"])
print(json.dumps(res.payload(conf["packages"]), indent=2))
for i, f in enumerate(res.figures):
    if str(i) in conf["figure_edits"]:
        edit.apply(f["fig"], conf["figure_edits"][str(i)])
    f["fig"].savefig(f["id"] + ".png", dpi=300)
'''


def code():
    """The exact code that ran, with the cleaned data and settings."""
    import glob
    b = io.BytesIO()
    v = last["out"]["versions"]
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(f"/engine/analyses/{last['aid']}/run.py", "analysis.py")
        for f in glob.glob("/engine/rda/*.py"):
            z.write(f, "rda/" + f.rsplit("/", 1)[1])
        z.writestr("reproduce.py", MAIN.format(py=v["python"]))
        z.writestr("requirements.txt", "\n".join(f"{k}=={x}" for k, x in v.items() if k != "python") + "\n")
        has = len(last["df"].columns) > 0
        z.writestr("settings.json", json.dumps({"params": last["params"], "packages": last["packages"], "style": last["style"], "steps": steps, "has_data": has, "figure_edits": last["edits"]}, indent=2))
        if has:
            z.writestr("data.csv", last["df"].to_csv(index=False))
    return b.getvalue()
