#!/bin/bash
# Known-answer tests of authcheck-shipped.py + verdict-shipped.py (B32-shipped), built from the pc72 pilot folders (DESIGN.md §8).
# Usage: run-tests.sh <harness dir> <pilot dir with PB-SASL-2G and PB-PLAIN-DEF> <work dir>
#   KA-SASL-ok          PB-SASL-2G as is (k = 15, histogram 461,078 byte[])                  -> PASS
#   KA-SASL-nohisto     histo-A-end.txt removed                                              -> INVALID (S3 NA)
#   KA-SASL-smallhisto  histogram byte[] instances set to 100,000 (< 0.9 x 14 x 32,768)      -> FAIL (S3)
#   KA-SASL-nostackall  every attacker OOM in the DN log stripped of its frames              -> INVALID (S1 NA, corrected v2 rule)
#   KA-SASL-srvbytes    a bytes_from_server event before the OOM added to att.jsonl          -> FAIL (S2c)
#   KA-PLAIN-short      PB-PLAIN-DEF as is (10 s hold, 5 probe calls)                        -> FAIL (N5 only)
H=$1; P=$2; W=$3; rm -rf $W; mkdir -p $W/runs
for n in ok nohisto smallhisto nostackall srvbytes; do cp -r $P/PB-SASL-2G $W/runs/KA-SASL-$n; done
cp -r $P/PB-PLAIN-DEF $W/runs/KA-PLAIN-short
rm $W/runs/KA-SASL-nohisto/histo-A-end.txt
sed -i -E 's/^( +[0-9]+: +)[0-9]+( +[0-9]+ +\[B *)$/\1100000\2/' $W/runs/KA-SASL-smallhisto/histo-A-end.txt
python3 -I - $W/runs <<'PY'
import glob, json, re, sys
R = sys.argv[1]
d = R + "/KA-SASL-nostackall"; L = glob.glob(d + "/logs/*datanode*.log")[0]
ports = set()
for l in open(d + "/att.jsonl"):
    e = json.loads(l)
    if e.get("ev") in ("open", "server_close") and e.get("port", -1) > 0: ports.add(e["port"])
lines = open(L).read().splitlines(True); out = []; skip = False
for n, l in enumerate(lines):
    if skip and l.lstrip().startswith("at "): continue
    skip = False; out.append(l)
    m = re.search(r"DataXceiver error processing \S+ operation\s+src: /[0-9.]+:(\d+)", lines[n - 1] if n else "")
    if l.startswith("java.lang.OutOfMemoryError") and m and int(m[1]) in ports: skip = True
open(L, "w").write("".join(out))
d = R + "/KA-SASL-srvbytes"; ev = [json.loads(l) for l in open(d + "/att.jsonl")]
t = [e["t"] for e in ev if e.get("ev") == "open"][0] + 0.1
open(d + "/att.jsonl", "a").write(json.dumps({"ev": "bytes_from_server", "t": t, "i": 1, "n": 4, "head": "deadbeef"}) + "\n")
PY
RS=$(cd $W/runs && ls)
python3 -I $H/authcheck-shipped.py $W/runs $RS > $W/auth.jsonl; python3 -I $H/verdict-shipped.py $W/auth.jsonl > $W/verdict.jsonl; echo "exit $?"
python3 -I - $W <<'PY'
import json, sys
W = sys.argv[1]
exp = {"KA-SASL-ok": "PASS", "KA-SASL-nohisto": "INVALID", "KA-SASL-smallhisto": "FAIL", "KA-SASL-nostackall": "INVALID",
       "KA-SASL-srvbytes": "FAIL", "KA-PLAIN-short": "FAIL"}
got = {json.loads(l)["run"]: json.loads(l) for l in open(W + "/verdict.jsonl") if '"run"' in l}
bad = 0
for r, x in sorted(exp.items()):
    g = got.get(r, {}); ok = g.get("result") == x; bad += not ok
    c = {k: v for k, v in g.items() if k[:2] in ("S1", "S2", "S3", "N1", "N2", "N3", "N4", "N5") and isinstance(v, (bool, type(None)))}
    print(r, "expected", x, "got", g.get("result"), "" if ok else "MISMATCH", c)
print("ALL OK" if not bad else "%d MISMATCH" % bad)
PY
