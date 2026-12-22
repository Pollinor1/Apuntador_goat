import json, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "device"))
import prime
js = json.load(open(sys.argv[1]))
bad = 0
for ej, i, kg, exp, disc in js:
    s = prime.prime_split(i, kg, ej)
    got = None if s is None else ({"err": s["err"]} if "err" in s else {"mid": s["mid"], "top": s["top"], "tot": s["tot"], "w": s["w"]})
    if exp is not None and "mid" in exp:
        exp = {k: (float(v) if k != "w" else v) for k, v in exp.items()}
        got = {k: (float(v) if k != "w" else v) for k, v in got.items()}
    d = None
    if s and "mid" in s and s["tot"]:
        d = prime.discos(s["mid"]) + "|" + prime.discos(s["top"])
    if got != exp or d != disc:
        bad += 1
        if bad < 6: print("DIFF", ej, i, kg, exp, got, disc, d)
print(len(js), "casos comparados con el JS original;", bad, "diferencias")
sys.exit(1 if bad else 0)
