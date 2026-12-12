#!/bin/bash
# Known-answer tests of verdict-shipped.py (C1-shipped), built from the two pc72 pilot run folders (DESIGN.md §8).
# Usage: run-tests.sh <harness dir> <pilot dir with P-T2G and P-NONE-DEF> <work dir>
#   KA-T2G-small   P-T2G as is, default P3 threshold (100 arrays): histogram holds 10 -> FAIL (P3)
#   all KA-T2G-* below are scored with --p3-min=5 (pilot setting, folder runs5/), so only the altered criterion decides:
#   KA-T2G-p3min5  P-T2G as is                                                         -> PASS
#   KA-T2G-nohisto histogram removed                                                   -> INVALID (P3 NA)
#   KA-T2G-lowshare histogram total inflated so byte[] < 85 % of it                    -> FAIL (P3)
#   KA-T2G-noconn  Server$Connection line removed (0 instances < m)                    -> FAIL (P3)
#   KA-T2G-authhit an 'Auth failed for <ip>:<attacker port>' line appended to the audit -> FAIL (P2)
#   KA-T2G-noaudit audit log emptied (not live)                                         -> INVALID (P2 NA)
#   KA-NONE-ok     P-NONE-DEF as is                                                     -> PASS
#   KA-NONE-big    histogram byte[] set to 200 MB                                       -> FAIL (N4)
#   KA-EMPTY       empty folder                                                         -> no line or NOT-SCORED
H=$1; P=$2; W=$3; rm -rf $W; mkdir -p $W/runs $W/runs5
cp -r $P/P-T2G $W/runs5/KA-T2G-p3min5
cp -r $P/P-T2G $W/runs/KA-T2G-small
for n in nohisto lowshare noconn authhit noaudit; do cp -r $P/P-T2G $W/runs5/KA-T2G-$n; done
for n in ok big; do cp -r $P/P-NONE-DEF $W/runs/KA-NONE-$n; done
mkdir $W/runs/KA-EMPTY
rm $W/runs5/KA-T2G-nohisto/histo-at-*.txt
sed -i -E 's/^(Total +[0-9]+ +)([0-9]+)/\13000000000/' $W/runs5/KA-T2G-lowshare/histo-at-*.txt
sed -i '/org.apache.hadoop.ipc.Server\$Connection$/d' $W/runs5/KA-T2G-noconn/histo-at-*.txt
PORT=$(python3 -I -c "import json,sys;print([json.loads(l) for l in open(sys.argv[1]) if '\"sent\"' in l and '\"lport\"' in l][0]['lport'])" $W/runs5/KA-T2G-authhit/stall.jsonl)
T=$(python3 -I -c "import json,sys,datetime;e=[json.loads(l) for l in open(sys.argv[1])];t=[x['t'] for x in e if x.get('ev')=='sent'][0]+0.5;print(datetime.datetime.utcfromtimestamp(t).strftime('%Y-%m-%d %H:%M:%S,000'))" $W/runs5/KA-T2G-authhit/stall.jsonl)
echo "$T WARN SecurityLogger.org.apache.hadoop.ipc.Server: Auth failed for 127.0.0.1:$PORT:null (fixture)" >> $(ls $W/runs5/KA-T2G-authhit/logs/SecurityAuth-*.audit)
: > $(ls $W/runs5/KA-T2G-noaudit/logs/SecurityAuth-*.audit)
sed -i -E 's/^( +[0-9]+: +[0-9]+ +)[0-9]+( +\[B *)$/\1200000000\2/' $W/runs/KA-NONE-big/histo-at-*.txt
for d in runs runs5; do RS=$(cd $W/$d && ls); python3 -I $H/summarize.py $W/$d $RS > $W/$d.s; python3 -I $H/kcheck.py $W/$d $RS > $W/$d.k
  python3 -I $H/authcheck.py $W/$d $RS > $W/$d.a; done
python3 -I $H/verdict-shipped.py $W/runs $W/runs.s $W/runs.k $W/runs.a > $W/verdict.jsonl; echo "verdict exit $?"
python3 -I $H/verdict-shipped.py $W/runs5 $W/runs5.s $W/runs5.k $W/runs5.a --p3-min=5 > $W/verdict5.jsonl; echo "verdict5 exit $?"
python3 -I - $W <<'PY'
import json, sys
W = sys.argv[1]
exp = {"KA-T2G-small": "FAIL", "KA-T2G-nohisto": "INVALID", "KA-T2G-lowshare": "FAIL", "KA-T2G-noconn": "FAIL",
       "KA-T2G-authhit": "FAIL", "KA-T2G-noaudit": "INVALID", "KA-NONE-ok": "PASS", "KA-NONE-big": "FAIL", "KA-T2G-p3min5": "PASS"}
got = {}
for f in ("verdict.jsonl", "verdict5.jsonl"):
    for l in open(W + "/" + f):
        j = json.loads(l)
        if "run" in j: got[j["run"]] = j["result"]
bad = 0
for r, x in sorted(exp.items()):
    ok = got.get(r) == x; bad += not ok; print(r, "expected", x, "got", got.get(r), "" if ok else "MISMATCH")
print("KA-EMPTY:", got.get("KA-EMPTY", "no line"))
print("ALL OK" if not bad else "%d MISMATCH" % bad)
PY
