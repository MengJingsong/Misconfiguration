#!/usr/bin/env python3
"""coverage.py RESULTS: one table, run x script, of the status each per-run script reported (dry-run format coverage)."""
import json, os, sys

S = ("endpoint", "probe", "load", "held", "drift", "refusals", "gccost", "goodput", "fingerprint")
rd = sys.argv[1]
print("# Dry-run format coverage\n")
print("Status per run and script (m = measured, n/a = not applicable to the mode, NM = not measured, - = not run).")
print("Reasons for NM are in RESULTS/<run>/<script>.json ('reason').\n")
print("| run | scope | " + " | ".join(S) + " |")
print("|---|---|" + "---|" * len(S))
tally = {}
for r in sorted(os.listdir(rd)):
    row = []
    sc = "?"
    p = os.path.join(rd, r, "run.json")
    if os.path.exists(p):
        sc = json.load(open(p)).get("scope", "?")
    for s in S:
        p = os.path.join(rd, r, s + ".json")
        if not os.path.exists(p):
            v = "-"
        else:
            st = json.load(open(p)).get("status", "?")
            v = {"measured": "m", "n/a": "n/a", "not measured": "NM", "partial": "partial"}.get(st, st)
        tally.setdefault(s, {}).setdefault(v, 0)
        tally[s][v] += 1
        row.append(v)
    print("| %s | %s | %s |" % (r, sc, " | ".join(row)))
print("\n## Totals\n")
for s in S:
    print("- %s: %s" % (s, ", ".join("%s %d" % kv for kv in sorted(tally.get(s, {}).items()))))
print("\n## Reasons for NM (distinct, with counts)\n")
reasons = {}
for r in sorted(os.listdir(rd)):
    for s in S:
        p = os.path.join(rd, r, s + ".json")
        if os.path.exists(p):
            j = json.load(open(p))
            if j.get("status") in ("not measured", "partial"):
                why = j.get("reason") or "; ".join("%s: %s" % (k2, v2.get("reason")) for k2, v2 in sorted(j.items())
                                                   if isinstance(v2, dict) and v2.get("reason"))
                k = (s, str(why)[:160])
                reasons[k] = reasons.get(k, 0) + 1
for (s, why), n in sorted(reasons.items()):
    print("- %s (%d runs): %s" % (s, n, why))
