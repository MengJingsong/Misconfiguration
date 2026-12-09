#!/bin/bash
# Known-answer test of the v2 (corrected, owner call 1) authcheck-v2.py + verdict-v2.py, beside the frozen ones.
# Usage: run-tests-v2.sh <harness dir> <B32-sec ENC-1 run dir (repo copy)> <work dir>
# Fixtures: the frozen make-fixtures.py set (v2 must give the same verdicts) plus two built here from KA-SASL-ok:
#   KA-SASL-nostackall   every attacker OOM in the DN log stripped of its stack -> frozen FAIL, v2 INVALID (S1 NA)
#   KA-SASL-nostackfirst the first attacker OOM (k = 15) stripped and its frames moved to the second attacker OOM (in
#                        ENC-1 the other 10 attacker OOMs carry no stack) -> frozen FAIL, v2 PASS (S1 from the later one)
H=$1; X=$2; W=$3
rm -rf $W; mkdir -p $W
python3 -I $H/tests/make-fixtures.py $X $W/runs > /dev/null || exit 1
python3 -I - $W/runs <<'PY'
import glob, json, os, re, shutil, sys
R = sys.argv[1]; exp = json.load(open(R + "/expected.json"))
src = R + "/KA-SASL-ok"; ports = set()
for l in open(src + "/att.jsonl"):
    e = json.loads(l)
    if e.get("ev") in ("open", "server_close") and e.get("port", -1) > 0: ports.add(e["port"])
for name, only_first in (("KA-SASL-nostackall", False), ("KA-SASL-nostackfirst", True)):
    d = R + "/" + name; shutil.copytree(src, d)
    L = glob.glob(d + "/logs/*datanode*.log")[0]; lines = open(L).read().splitlines(True); out = []; skip = False; k = 0; moved = []
    for n, l in enumerate(lines):
        if skip and l.lstrip().startswith("at "): moved.append(l); continue
        skip = False; out.append(l)
        m = re.search(r"DataXceiver error processing \S+ operation\s+src: /[0-9.]+:(\d+)", lines[n - 1] if n else "")
        if l.startswith("java.lang.OutOfMemoryError") and m and int(m[1]) in ports:
            k += 1
            if only_first and k == 2: out.extend(moved)
            elif not only_first or k == 1: skip = True
    open(L, "w").write("".join(out))
    rl = open(d + "/run.log").read(); open(d + "/run.log", "w").write(rl.replace("RUN=KA-SASL-ok", "RUN=" + name))
    exp[name] = "FAIL"
json.dump(exp, open(R + "/expected.json", "w"), indent=1)
exp2 = dict(exp); exp2["KA-SASL-nostackall"] = "INVALID"; exp2["KA-SASL-nostackfirst"] = "PASS"
json.dump(exp2, open(R + "/expected-v2.json", "w"), indent=1)
PY
RUNS=$(cd $W/runs && ls -d KA-*)
python3 -I $H/authcheck.py $W/runs $RUNS > $W/auth.jsonl; python3 -I $H/verdict.py $W/auth.jsonl > $W/verdict.jsonl; echo "frozen exit $?"
python3 -I $H/authcheck-v2.py $W/runs $RUNS > $W/auth-v2.jsonl; python3 -I $H/verdict-v2.py $W/auth-v2.jsonl > $W/verdict-v2.jsonl; echo "v2 exit $?"
chmod -R u+rw $W/runs
python3 -I - $W <<'PY'
import json, sys
W = sys.argv[1]; bad = 0
for tag, e, v in (("frozen", "expected.json", "verdict.jsonl"), ("v2", "expected-v2.json", "verdict-v2.jsonl")):
    exp = json.load(open(W + "/runs/" + e)); got = {json.loads(l)["run"]: json.loads(l)["result"] for l in open(W + "/" + v) if '"run"' in l}
    for r, x in sorted(exp.items()):
        if got.get(r) != x: bad += 1; print(tag, r, "expected", x, "got", got.get(r), "MISMATCH")
    print(tag, "nostackall:", got.get("KA-SASL-nostackall"), "nostackfirst:", got.get("KA-SASL-nostackfirst"), "checked", len(exp))
print("ALL OK" if not bad else "%d MISMATCH" % bad)
PY
