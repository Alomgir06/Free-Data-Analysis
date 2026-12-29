"""Compares every analysis with R. Relative tolerance 1e-6 unless listed below."""
import glob, json, math, re, time, traceback
import pandas as pd
from rda import data, runner, xvg

ROOT = "/repo"
# Looser limits, each for a numerical reason rather than a disagreement in method.
LOOSE = {"b22_dunnett": 1e-3,   # both sides integrate a multivariate t numerically
         "a07_boxcox": 1e-4,    # iterative maximum search
         "a08_t2": 1e-5, "a08_t1": 1e-5, "a08_anova": 1e-4, "a08_r": 1e-4, "a08_prop": 1e-4,  # R's root-finder tolerance
         "c33": 2e-4, "c33_multinomial": 2e-4,  # R's polr and multinom stop at a looser optimum and differentiate numerically
         "d50_duncan": 2e-4, "d50_tukey": 2e-4,  # R's qtukey is accurate to about four digits
         "f69": 0.08, "f69_number": 0.15, "f71_forest": 0.05,  # random forests: chance differs between programs
         "i105": 5e-5, "i105_mean": 1e-3, "i105_drift": 5e-5, "i105_auto": 5e-5, "i105_se": 5e-3, "i105_mean_se": 5e-3, "i106_se": 1e-4,  # numerical optimum and derivatives
         "i104_p": 0.01,  # MacKinnon's 1994 and 1996 tables
         "i107_limits": 1e-4, "i107_ardl_limits": 0.01,  # published tables, simulated and rounded
         "b24_fisher": 2e-4, "b12_exact": 1e-6}
ABS = {"b22_tukey": 1e-10}  # p near 1e-9: beyond the accuracy of either ptukey routine
cases = json.load(open(f"{ROOT}/validation/cases.json"))
want = {}
part, parts = map(int, SHARD.split("/"))
for line in (l for f in sorted(glob.glob(f"{ROOT}/validation/reference/*.tsv")) for l in open(f, encoding="utf8")):
    if not line.startswith("#"):
        c, k, v = line.rstrip("\n").split("\t")
        want.setdefault(c, []).append((k, float(v)))
unused = set(want) - set(cases)
cases = dict(list(cases.items())[part - 1::parts])
bad = done = 0
took = []
for c, (aid, ds, params) in cases.items():
    t = time.time()
    try:
        if isinstance(ds, list):  # files as a user uploads them, through our own reader
            read = [(n, data.read_table(open(f"{ROOT}/validation/datasets/{n}", "rb").read(), n)) for n in ds]
            df = read[0][1] if len(read) == 1 else xvg.join(read)
        else:
            df = pd.read_csv(f"{ROOT}/validation/datasets/{ds}.csv") if ds else pd.DataFrame()
        res = runner.run(f"{ROOT}/packages/registry/analyses/{aid}/run.py", df, params, [])
        json.dumps(res.payload([]), allow_nan=False)
    except Exception:
        bad += 1
        print("FAIL", c, traceback.format_exc(limit=-2)); continue
    took.append((round(time.time() - t, 1), c))
    entry = json.load(open(f"{ROOT}/packages/registry/analyses/{aid}/entry.json", encoding="utf8"))
    for part_ in ("interpretation", "results", "methods"):
        for t_ in entry[part_]:
            if ("if" in t_ and not res.flags[t_["if"]]) or ("unless" in t_ and res.flags[t_["unless"]]):
                continue
            for name in re.findall(r"{{(\w+)", t_["text"]):
                if res.numbers.get(name) is None:
                    bad += 1; print(f"FAIL {c}: the {part_} text uses '{name}', which has no value")
    if c not in want:
        bad += 1; print("FAIL", c, "no reference values"); continue
    for k, v in want[c]:
        if k.startswith("@"):
            ti, r, col = k[1:].split("/", 2)
            tb = res.tables[int(ti)]
            got = tb["rows"][int(r)][tb["columns"].index(col)]
        else:
            got = res.numbers.get(k)
        done += 1
        if got is None or not math.isclose(got, v, rel_tol=LOOSE.get(c, 1e-6), abs_tol=ABS.get(c, 1e-12)):
            bad += 1; print(f"FAIL {c} {k}: ours {got}  R {v}")
print(f"slowest cases: {sorted(took, reverse=True)[:3]}")
print(f"{done} values from {len(cases)} cases compared with R; {bad} problems; unused references: {sorted(unused)}")
if bad or unused:
    raise SystemExit(1)
