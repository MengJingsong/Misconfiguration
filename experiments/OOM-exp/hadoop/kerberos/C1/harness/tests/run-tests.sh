#!/bin/bash
# Known-answer test of the C1 Kerberos-arm analysis scripts. Usage: run-tests.sh <harness dir> <stage-2 T2G-1 excerpt dir> <work dir>
# Builds the fixtures (make-fixtures.py), runs summarize/kcheck/authcheck/verdict, compares each run's verdict to expected.json.
H=$1; X=$2; W=$3
rm -rf $W; mkdir -p $W
python3 -I $H/tests/make-fixtures.py $X $W/runs > /dev/null || exit 1
RUNS=$(cd $W/runs && ls -d KA-*)
python3 -I $H/summarize.py $W/runs $RUNS > $W/summary.jsonl 2> $W/summary.err; echo "summarize exit $?"
python3 -I $H/kcheck.py $W/runs $RUNS > $W/kcheck.jsonl 2> $W/kcheck.err; echo "kcheck exit $?"
python3 -I $H/authcheck.py $W/runs $RUNS > $W/auth.jsonl 2> $W/auth.err; echo "authcheck exit $?"
python3 -I $H/verdict.py $W/runs $W/summary.jsonl $W/kcheck.jsonl $W/auth.jsonl > $W/verdict.jsonl 2> $W/verdict.err; echo "verdict exit $?"
python3 -I - $W <<'PY'
import json, sys
W = sys.argv[1]; exp = json.load(open(W + "/runs/expected.json")); got = {}
for l in open(W + "/verdict.jsonl"):
    j = json.loads(l)
    if "run" in j: got[j["run"]] = j["result"]
bad = 0
for r, e in sorted(exp.items()):
    ok = got.get(r) == e; bad += not ok
    print("%-18s expected %-22s got %-22s %s" % (r, e, got.get(r), "ok" if ok else "MISMATCH"))
print("ALL OK" if not bad else "%d MISMATCH" % bad)
PY
