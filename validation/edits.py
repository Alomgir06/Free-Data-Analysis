"""Editing a figure must change only what was asked, never the data, and must be reversible."""
import glob, io, json, re, time
import numpy as np
import pandas as pd
from matplotlib.image import imread
from rda import edit, runner, theme

ROOT = "/repo"
part, parts = map(int, SHARD.split("/"))
bad = figs = 0
begun = time.time()


def drawn(fig):
    out = []
    for ax in fig.axes:
        out += [np.asarray(l.get_xydata(), float) for l in ax.lines] + [np.asarray(c.get_offsets(), float) for c in ax.collections]
        out += [(ax.transData.inverted().transform(p.get_transform().transform(p.get_path().vertices))) for p in ax.patches]
    return out


def picture(fig):
    return imread(io.BytesIO(theme.export(fig, "png", 50)))


def words(axis):
    """Tick labels that are names rather than numbers."""
    return [t for t in (x.get_text() for x in axis.get_ticklabels()) if t and not re.fullmatch(r"[−-]?[\d.]+(e[−+-]?\d+)?", t)]


for n, f in enumerate(sorted(glob.glob(f"{ROOT}/packages/registry/analyses/*/entry.json"))):
    if n % parts != part - 1:
        continue
    e = json.load(open(f, encoding="utf8"))
    d = e["demo"]["dataset"]
    df = pd.read_csv(f"{ROOT}/validation/datasets/{d}.csv") if d else pd.DataFrame()
    p = {i["key"]: [] if i["type"] == "columns" else "" if i["type"] == "column" else i.get("default", "") for i in e["inputs"]}
    for style in ("journal", "prism"):
        res = runner.run(f.replace("entry.json", "run.py"), df, {**p, **e["demo"]["params"]}, [], style)
        for g in res.figures:
            fig, who = g["fig"], f"{e['id']} {g['id']} {style}"
            figs += 1
            try:
                s = edit.describe(fig)
                json.dumps(s, allow_nan=False)
                edit.apply(fig, s); first, before = picture(fig), drawn(fig)
                named = [(words(a.xaxis) and q["xnames"] is None) or (words(a.yaxis) and q["ynames"] is None) for a, q in zip(fig.axes, s["panels"])]
                t = json.loads(json.dumps(s))
                t.update(width=6.5, height=5, font=14)
                for q in t["panels"]:
                    q.update(title="New $ title", xlabel="Across", ylabel="Up")
                    for k in ("xnames", "ynames", "legend"):
                        if q[k]:
                            q[k] = [f"Name {i}" for i in range(len(q[k]))]
                    if q["legend"]:
                        q.update(legendTitle="Key", legendPlace="outside")
                for i, c in enumerate(t["colors"]):
                    c["to"] = f"#12345{i}"
                edit.apply(fig, t)
                ax, q = fig.axes[0], t["panels"][0]
                ok = [not any(named), ax.get_title() == "New $ title", ax.get_ylabel() == "Up", list(fig.get_size_inches()) == [6.5, 5],
                      all(a.shape == b.shape and np.allclose(a, b, rtol=1e-6, atol=1e-6 * (np.nanmax(np.abs(a)) if a.size else 1), equal_nan=True) for a, b in zip(before, drawn(fig)))]
                if q["xnames"]:
                    ok.append([x.get_text() for x in ax.get_xticklabels()] == q["xnames"])
                if q["legend"]:
                    ok.append([x.get_text() for x in ax.get_legend().get_texts()] == q["legend"])
                if t["colors"]:
                    svg = theme.export(fig, "svg").decode()
                    ok.append(all(c["to"] in svg and c["from"] not in svg for c in t["colors"]))
                edit.apply(fig, s)
                again = picture(fig)
                # Drawing the same figure twice can already move one edge by a pixel, so allow 0.5% of the picture.
                gap = 100 * (np.abs(again - first).max(axis=2) > 2 / 255).mean() if again.shape == first.shape else 100
                ok += [gap < 0.5, edit.describe(fig) == s]
                if not all(ok):
                    bad += 1; print("FAIL", who, ok, f"{gap:.2f}% of pixels differ")
            except Exception as x:
                bad += 1; print("FAIL", who, type(x).__name__, x)
print(f"{figs} figures edited and restored in {time.time() - begun:.0f} s; {bad} problems")
if bad:
    raise SystemExit(1)
