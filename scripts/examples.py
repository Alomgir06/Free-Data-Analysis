"""Runs every analysis on its sample data and keeps the result, so the site can show it at once."""
import json
import pandas as pd
from rda import runner

ROWS = 12
part, parts, ids = SHARD.split("/")
part, parts, ids = int(part), int(parts), ids.split(",")
out = "/repo/packages/registry/examples"
for n, f in enumerate(f"/repo/packages/registry/analyses/{i}/entry.json" for i in ids):
    if n % parts != part - 1:
        continue
    e = json.load(open(f, encoding="utf8"))
    d = e["demo"]["dataset"]
    df = pd.read_csv(f"/repo/validation/datasets/{d}.csv") if d else pd.DataFrame()
    p = {i["key"]: [] if i["type"] == "columns" else "" if i["type"] == "column" else i.get("default", "") for i in e["inputs"]}
    res = runner.run(f.replace("entry.json", "run.py"), df, {**p, **e["demo"]["params"]}, [])
    o = res.payload(e["packages"])
    for t in o["tables"]:
        t["total"] = len(t["rows"])
        t["rows"] = t["rows"][:ROWS]
    for i, g in enumerate(o["figures"]):
        png = runner.figure_bytes(i, "png", 160)
        g["file"] = f"{e['id']}_{i + 1}.png"
        g["width"], g["height"] = int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")
        open(f"{out}/{g['file']}", "wb").write(png)
    with open(f"{out}/{e['id']}.json", "w", encoding="utf8", newline="\n") as h:
        h.write(json.dumps(o, ensure_ascii=False, allow_nan=False) + "\n")
print(f"part {part}/{parts} done")
