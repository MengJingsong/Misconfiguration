#!/bin/bash
# Known-answer test of the B32 Kerberos-arm analysis scripts.
# Usage: run-tests.sh <harness dir> <B32-sec ENC-1 run dir (repo copy)> <work dir>
# Builds the fixtures (make-fixtures.py), runs summarize.py, stw.py, authcheck.py and verdict.py on all of them (every script
# must exit 0), and compares each fixture's verdict with expected.json.
H=$1; X=$2; W=$3
rm -rf $W; mkdir -p $W
python3 -I $H/tests/make-fixtures.py $X $W/runs || exit 1
RUNS=$(cd $W/runs && ls -d KA-*)
(cd $W/runs && python3 -I $H/summarize.py $RUNS > $W/summary.jsonl 2> $W/summary.err); echo "summarize exit $? ($(grep -c error $W/summary.jsonl) per-run error lines)"
(cd $W/runs && python3 -I $H/stw.py $(ls -d KA-SASL-ok) > $W/stw.jsonl 2> $W/stw.err); echo "stw exit $? (KA-SASL-ok only: needs att.jsonl+gc.log)"
python3 -I $H/authcheck.py $W/runs $RUNS > $W/auth.jsonl 2> $W/auth.err; echo "authcheck exit $? ($(grep -c crash $W/auth.jsonl) crash lines)"
python3 -I $H/verdict.py $W/auth.jsonl > $W/verdict.jsonl 2> $W/verdict.err; echo "verdict exit $?"
chmod -R u+rw $W/runs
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
print("ALL OK (%d)" % len(exp) if not bad else "%d MISMATCH" % bad)
PY
