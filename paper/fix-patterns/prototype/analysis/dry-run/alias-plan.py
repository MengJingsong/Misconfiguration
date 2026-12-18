#!/usr/bin/env python3
"""alias-plan.py PLAN OUT: FORMAT EXERCISE ONLY. Writes a copy of plan-hadoop.json in which a few cells take the filed
(non-counted, STOCK) F2 runs as their runs, so that decide.py's complete-arm code paths (E tally, extras, voiding,
over-refusal, protects) run on real-format per-run outputs. The verdicts it gives mean nothing: the runs are not of the
cell's arm. No rule is changed; only run names are substituted."""
import json, sys

ALIAS = {
    # cell id            : filed runs used in its place (all STOCK)
    "COMB/STOCK":        ["f2a2-comb-c1-stock-s2-%d" % i for i in (1, 2, 3)],
    "COMB/SIMPLE":       ["f2a2-comb-c1-stock-s1-%d" % i for i in (1, 2, 3)],
    "COMB/PARTITION":    ["f2a2-comb-c1-stock-s0-%d" % i for i in (1, 2, 3)],
    "H-B8-CA/D1":        ["f2-b8-ca-stock-%d" % i for i in (1, 2, 3)],
    "H-B13-CA1/D1":      ["f2-b13-ca1-stock-%d" % i for i in (1, 2, 3)],
    "LLR/D1":            ["f2-comb-c1-ca-stock-%d" % i for i in (1, 2, 3)],
    "COMP-B8/D1":        ["f2a2-comp-b8-stock-%d" % i for i in (1, 2, 3)],
    "COMP-B8/PARTITION": ["f2-comp-b8-stock-%d" % i for i in (1, 2, 3)],
    "COMP-C1/D1":        ["f2a2-comp-c1-stock-%d" % i for i in (1, 2, 3)],
    "COMP-C1/PARTITION": ["f2-comp-c1-stock-%d" % i for i in (1, 2, 3)],
    "H-B8/D1":           ["smoke7-v6-d1-evict", "smoke2-d1-1", "smoke3-d1-guard-1"],
}
plan = json.load(open(sys.argv[1]))
plan["_comment"] = "FORMAT EXERCISE ONLY (dry-run/alias-plan.py): run names substituted; verdicts meaningless. " + plan["_comment"]
for c in plan["cells"]:
    if c["id"] in ALIAS:
        c.pop("prefix", None)
        c["names"] = ALIAS[c["id"]]
        c["text"] = "[ALIAS: filed runs %s] %s" % (", ".join(ALIAS[c["id"]]), c["text"])
json.dump(plan, open(sys.argv[2], "w"), indent=1, sort_keys=True)
