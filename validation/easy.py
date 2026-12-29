"""The easy mode's checks and the Word report, in the engine the browser uses.
Run: node scripts/pyodide-node.mjs validation/easy.py"""
import io, json, zipfile
from xml.etree import ElementTree
import pandas as pd
from rda import easy, report, runner
R = "/repo/packages/registry/"
D = "/repo/validation/datasets/"
PK = ["numpy", "scipy", "pandas", "matplotlib"]
bad = []
def same(what, got, want):
    if got != want:
        bad.append(f"{what}: {got} != {want}")

d = pd.DataFrame({"y": ["1", "2", "x", None, "5"], "g": ["a", "a", "b", "b", None], "z": range(5)})
k = easy.look(d, ["y", "g"], ["y"])
same("look", (k["rows"], k["missingRows"], k["stray"], k["missing"]), (5, 2, {"y": ["x"]}, {"y": 1, "g": 1}))
same("bad cells", [r["n"] for r in k["sample"] if any(r["bad"])], [3, 4, 5])
far = pd.DataFrame({"y": [1.0] * 50 + [None]})
same("a far problem row is shown", easy.look(far, ["y"], ["y"])["sample"][-1]["n"], 51)
json.dumps(k, allow_nan=False)

p = pd.read_csv(D + "plants.csv")
f = easy.facts(p, "groups", ["weight", "group"])["shapes"]
o = runner.run(R + "analyses/a03_normality/run.py", p, {"value": "weight", "group": "group"}, PK, "journal", [])
t = o.tables[0]
i = t["columns"].index("p")
same("Shapiro as in the normality analysis", [round(s["p"], 12) for s in f], [round(r[i], 12) for r in t["rows"]])
same("constant and tiny groups", [s["p"] for s in easy.facts(pd.DataFrame({"y": [1, 1, 1, 1, 2], "g": list("aaabb")}), "groups", ["y", "g"])["shapes"]], [None, None])
c = pd.DataFrame({"r": list("aaabbbbb"), "c": list("xxyxyyyy")})
same("smallest expected count", easy.facts(c, "counts", ["r", "c"]), {"shape": [2, 2], "minExpected": 9 / 8})
same("Bangla", easy.facts(pd.read_csv(D + "comments_bangla.csv"), "text", [pd.read_csv(D + "comments_bangla.csv").columns[-1]])["bangla"], True)

figs = [("Means <&> \"groups\" গড়", bytes(runner.figure_bytes(0, "png", 200)))]
runner.run(R + "analyses/b14_one_way_anova/run.py", p, {"value": "weight", "group": "group"}, PK, "journal", [])
m = {"title": "ANOVA <b>", "lead": "A & B \x01", "why": "Because", "notes": ["n"], "steps": ["s1", "s2"], "versions": {"python": "3"}, "tables": [
    {"title": "Wide", "columns": [f"c{i}" for i in range(16)], "rows": [["1.23"] * 16] * 80, "right": [True] * 16}, {"title": "Empty", "columns": ["a"], "rows": [], "right": [False]},
    {"title": "বাংলা", "columns": ["Group", "p"], "rows": [["দল", "< 0.0001"]], "right": [False, True]}], "drafts": [{"title": "Results", "text": "One\nTwo"}], "made": "Made"}
b = report.build(m, figs, 200)
z = zipfile.ZipFile(io.BytesIO(b))
for n in z.namelist():
    if not n.endswith(".png"):
        ElementTree.fromstring(z.read(n))
same("picture", z.read("word/media/figure1.png") == figs[0][1], True)
import os
os.makedirs("/repo/.pyodide-cache", exist_ok=True)
open("/repo/.pyodide-cache/report-test.docx", "wb").write(b)
print("easy mode:", "all as expected" if not bad else "\n".join(bad))
if bad:
    raise SystemExit(1)
