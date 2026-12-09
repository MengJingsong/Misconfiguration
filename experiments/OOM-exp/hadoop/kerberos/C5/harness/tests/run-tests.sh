#!/bin/bash
# Known-answer tests of the C5 Kerberos-arm analysis (authcheck.py, verdict.py) and of stage 2's summarize.py (must not crash).
# Usage: run-tests.sh <harness dir> <PILOT-KANY run dir> <PILOT-NOCRED run dir> <work dir>
H=$1; KA=$2; NC=$3; W=$4
rm -rf $W; mkdir -p $W
python3 -I $H/tests/make-fixtures.py $KA $NC $W/runs || { echo "fixtures failed"; exit 1; }
RUNS=$(cd $W/runs && ls -d KA-*)
python3 -I $H/authcheck.py $W/runs $RUNS > $W/auth.jsonl; echo "authcheck exit $?"
python3 -I $H/verdict.py $W/auth.jsonl > $W/verdict.jsonl; echo "verdict exit $?"
python3 -I $H/summarize.py $W/runs $RUNS > $W/summary.jsonl; echo "summarize exit $? lines $(wc -l < $W/summary.jsonl)"
chmod -R u+rw $W/runs
VERDICT=$H/verdict.py python3 -I - $W <<'PY'
import json, subprocess, sys
W = sys.argv[1]; bad = 0
exp = json.load(open(W + "/runs/expected.json"))
auth = {json.loads(l)["run"]: l for l in open(W + "/auth.jsonl") if l.strip()}
got = {}
for l in open(W + "/verdict.jsonl"):
    v = json.loads(l)
    if "run" in v: got[v["run"]] = v
for r, x in sorted(exp.items()):
    g = got.get(r, {}).get("result")
    dec = [k for k, val in got.get(r, {}).items() if (k[:2] in ("K1", "K2", "K3") or k[:2] in ("N1", "N2", "N3", "N4", "N5")) and val in (False, None) and not k.startswith("N4_live")]
    ok = g == x; bad += not ok
    print(("ok  " if ok else "BAD ") + r.ljust(24) + " expected " + x.ljust(22) + " got " + str(g).ljust(22) + " " + ",".join(dec))
crash = [r for r, l in auth.items() if "crash" in l]
print("authcheck crashes:", crash); bad += len(crash)
def label(names):
    p = W + "/lab.jsonl"
    with open(p, "w") as f:
        for i, n in enumerate(names):
            a = json.loads(auth[n]); a["run"] = "%s#%d" % (n, i); f.write(json.dumps(a) + "\n")
    o = subprocess.run(["python3", "-I", VERDICT, p], capture_output=True, text=True).stdout
    return json.loads(o.strip().splitlines()[-1])["label"]
import os
VERDICT = os.environ["VERDICT"]
for names, want in [(["KA-ANY-ok"] * 3 + ["KA-NC-ok"], "CONFIRMED"),
                    (["KA-ANY-ok", "KA-ANY-ok", "KA-ANY-superop", "KA-NC-ok"], "NOT CONFIRMED (mixed"),
                    (["KA-ANY-nooom"] * 3 + ["KA-NC-ok"], "REFUTED (upper half)"),
                    (["KA-ANY-ok"] * 3 + ["KA-NC-heldbuffer"], "REFUTED (lower half)"),
                    (["KA-ANY-ok"] * 3 + ["KA-NC-saslok"], "REFUTED (lower half)"),
                    (["KA-ANY-ok"] * 3 + ["KA-NC-probe"], "UNDECIDED: K-NOCRED not PASS"),
                    (["KA-ANY-ok", "KA-ANY-ok", "KA-ANY-nodump", "KA-NC-ok"], "UNDECIDED: K-ANY incomplete")]:
    lab = label(names); ok = lab.startswith(want); bad += not ok
    print(("ok  " if ok else "BAD ") + "label " + "+".join(names) + " -> " + lab)
print("ALL OK" if not bad else "%d MISMATCH" % bad)
PY
