#!/bin/bash
# A18 overhead benchmark, Hadoop: the counted queue (OH-PACKAGE 4). DECLARED NOW, RUN ONLY AFTER THE OWNER SIGNS.
# Refuses to run without $OH/OH-SIGNED, if the harness files differ from NODE-MANIFEST.sha256, if the sha256 of
# NODE-MANIFEST.sha256 is not quoted in OH-SIGNED, if the B values differ from oh-budget.json, or if the node lock is held.
# Usage (on pc82):  setsid nohup bash $OH/harness/queue-oh.sh < /dev/null > /dev/null 2>&1 &
# Order: rounds 1..5; in each round every cell (workload x heap) in the fixed order below; within a cell the four arms
# (B1, B2 = BASE twice for the A/A; OFF; ON) in the Williams order of the round (balanced for first-order carry-over).
# After round 5, overhead.py report lists the cells whose 95 % CI half-width of any throughput difference (OFF, ON
# or A/A vs BASE) is > 2.5 %; rounds 6..10 run for those cells only (DESIGN 6 x5 -> x10). No further extension.
# A run that is invalid for a reason other than a ledger refusal (a daemon died, a phase failed without a refusal)
# pauses the queue (DESIGN 8: a node problem pauses the queue; it is not fixed by hand during a run).
set -u
A18_BASE=/mydata/jingsong-oom/a18-proto; OH=$A18_BASE/overhead; OHH=$OH/harness
export OH OHH A18_BASE RUNS_DIR=$OH/counted
[ -e $OH/OH-SIGNED ] || { echo "OH not signed (no $OH/OH-SIGNED): refusing to run counted rounds"; exit 2; }
[ "$(hostname -f | cut -d. -f1)" = pc82 ] || { echo "the overhead queue runs on pc82 only"; exit 2; }
( cd $OHH && sha256sum -c --quiet NODE-MANIFEST.sha256 ) || { echo "harness files differ from NODE-MANIFEST.sha256: refusing"; exit 2; }
grep -q "$(sha256sum $OHH/NODE-MANIFEST.sha256 | cut -c1-64)" $OH/OH-SIGNED || { echo "OH-SIGNED does not quote the sha256 of NODE-MANIFEST.sha256: refusing"; exit 2; }
mkdir /mydata/s4/NODE-LOCK 2>/dev/null || { echo "node lock held: $(cat /mydata/s4/NODE-LOCK/owner 2>/dev/null)"; exit 2; }
echo "jingsong-a18 overhead counted queue (queue-oh.sh), started $(date '+%F %T %Z')" > /mydata/s4/NODE-LOCK/owner
trap 'rm -rf /mydata/s4/NODE-LOCK' EXIT
mkdir -p $RUNS_DIR; QL=$RUNS_DIR/queue-oh.log
# Frozen values (signed oh-budget.json; re-checked here against the harness copy)
B_NN_2G=1163565260; B_NM_2G=1178556620; B_NN_DEF=17747681894; B_NM_DEF=18129163878
python3 -I - $OHH/oh-budget.json $B_NN_2G $B_NM_2G $B_NN_DEF $B_NM_DEF <<'PY' || { echo "B values differ from oh-budget.json" >> $QL; exit 2; }
import json, sys
d = json.load(open(sys.argv[1]))["daemons"]
want = {"nn@2g": sys.argv[2], "nm@2g": sys.argv[3], "nn@default": sys.argv[4], "nm@default": sys.argv[5]}
bad = [k for k, v in want.items() if str(d[k]["B"]) != v]
sys.exit(1 if bad else 0)
PY
SIZES="NB_THREADS=64 NB_FILES=300000 NB_DIRS=600000 TS_ROWS=100000000 TS_MAPS=200 TS_REDUCES=20 CF_CONTAINERS=100 CF_FILES=100"
CELLS="nnbench:2g nnbench:default terasort:2g terasort:default cfail:2g cfail:default"
WILLIAMS=("B1 OFF B2 ON" "OFF ON B1 B2" "ON B2 OFF B1" "B2 B1 ON OFF")   # rows of a 4 x 4 Williams square
log() { echo "$(date +%s) $(date +%T) $*" >> $QL; }
onerun() { # wl heap round arm
  local wl=$1 heap=$2 r=$3 arm=$4 run b=""
  run=$(printf 'oh-%s-%s-r%02d-%s' $wl $heap $r $arm)
  [ -e $RUNS_DIR/$run/run.log ] && { log "skip $run (exists)"; return 0; }
  if [ $arm = ON ]; then
    if [ $heap = 2g ]; then b="B_NN=$B_NN_2G B_NM=$B_NM_2G"; else b="B_NN=$B_NN_DEF B_NM=$B_NM_DEF"; fi
  fi
  log "START $run"
  env RUN=$run WL=$wl HEAP=$heap ARM=$arm ROUND=$r $b $SIZES bash $OHH/oh-run.sh < /dev/null > $RUNS_DIR/$run.console 2>&1
  log "END rc=$? $run"
  python3 -I $OHH/overhead.py run $RUNS_DIR/$run --out $RUNS_DIR/$run/metrics.json 2>> $QL
  python3 -I - $RUNS_DIR/$run/metrics.json <<'PY' >> $QL || { log "PAUSE: $run invalid without a ledger refusal (node problem?)"; exit 3; }
import json, sys
m = json.load(open(sys.argv[1]))
if m["valid"] or m.get("refusals"):
    print("%s valid=%s refusals=%s" % (m["run"], m["valid"], m.get("refusals")))
    sys.exit(0)
print("%s INVALID %s" % (m["run"], m["invalid"]))
sys.exit(1)
PY
}
round() { # r cells...
  local r=$1; shift
  local row=${WILLIAMS[$(( (r - 1) % 4 ))]}
  for c in "$@"; do for arm in $row; do onerun ${c%%:*} ${c##*:} $r $arm; done; done
}
log "queue start; cells: $CELLS"
for r in 1 2 3 4 5; do round $r $CELLS; done
python3 -I $OHH/overhead.py report $RUNS_DIR/oh-*/metrics.json --out-json $RUNS_DIR/report-r05.json --out-md $RUNS_DIR/report-r05.md \
  --extend-list $RUNS_DIR/extend.txt 2>> $QL
EXT=$(tr '\n' ' ' < $RUNS_DIR/extend.txt)
log "after round 5: extend to x10: ${EXT:-none}"
if [ -n "$EXT" ]; then for r in 6 7 8 9 10; do round $r $EXT; done; fi
python3 -I $OHH/overhead.py report $RUNS_DIR/oh-*/metrics.json --out-json $RUNS_DIR/report-final.json --out-md $RUNS_DIR/report-final.md 2>> $QL
log "queue done"
