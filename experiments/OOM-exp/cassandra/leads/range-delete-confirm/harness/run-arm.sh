#!/usr/bin/env bash
# Range-delete 64K confirm run: steps 1-5 for one arm (pc82, 2026-12-12; DESIGN.md).
#   run-arm.sh <arm> <CASSANDRA_4|UPGRADING|NONE> <restarts>
# Output: steps.txt (stdout, tee'd by the caller) + evidence files in arms/<arm>/ev/.
set -uo pipefail
B=/mydata/jingsong-oom/range-delete; H=$B/harness; ARM=$1; MODE=$2; NR=$3; a=$B/arms/$ARM; ev=$a/ev
CTL="bash $H/ctl.sh"; CL="python3 -I $H/cl.py $a"; NT="$a/bin/nodetool -h 127.0.0.1"
log(){ echo "[$(date -u '+%F %T UTC')] $*"; }
ntr(){ local tag=$1; shift; timeout 180 $NT "$@" > "$ev/nt-$tag.out" 2>&1; local rc=$?; echo "nodetool $* -> exit $rc"; head -c 600 "$ev/nt-$tag.out" | head -6; }
sst(){ for t in m other; do echo "sstables ks.$t: $(ls $a/data/data/ks/$t-*/ 2>/dev/null | grep -- '-Data.db' | tr '\n' ' ')"; done; }
clseg(){ echo "commitlog segments: $(ls $a/data/commitlog | grep -c '\.log$') ($(ls $a/data/commitlog | tr '\n' ' '))"; }
asserts(){ echo "AssertionError lines in $1: $(grep -c 'java.lang.AssertionError' $a/logs-$1/system.log)"; }
alive(){ echo "node process: $([ -n "$($CTL pid)" ] && echo up || echo down); $(timeout 60 $NT info 2>&1 | grep -E '^(Gossip active|Native Transport active|Uptime)' | tr -s ' ' | tr '\n' ';')"; }

log "== arm $ARM mode $MODE restarts $NR"
log "S0 gen + start"; $CTL gen $ARM $MODE; $CTL start $ARM s0; r=$($CTL ready $ARM s0 300); log "s0 $r"
[ "$r" = READY ] || { log "INVALID: node did not start"; exit 1; }
p=$($CTL pid); echo "heap: $(ps -o args= -p $p | tr ' ' '\n' | grep -E '^-Xm[sx]|^-XX:\+Use(G1|ParallelGC|ZGC)|^-ea$' | tr '\n' ' ') resolved $(timeout 20 jinfo -flag MaxHeapSize $p 2>&1)"
grep -m1 -E "JVM vendor/version" $a/logs-s0/system.log | cut -c1-200
log "S1 setup"; $CL admin-setup 2>&1 | grep -v '^login'; $CL noselect 2>&1 | grep -v '^login'
$CL other 0 1000 2>&1 | grep -v '^login'; ntr s1-flush-other flush ks other
log "S1a boundary control: 65,535-B bound, then flush"; $CL delete 65535 2>&1 | grep -v '^login'
ntr s1a-flush-m flush ks m; sst; asserts s0
log "S1b attacker rows + 65,536-B bound"; $CL rows 0 1000 2>&1 | grep -v '^login'; $CL delete 65536 2>&1 | grep -v '^login'
clseg
log "S2 flush ks m"; ntr s2-flush-m flush ks m; asserts s0
grep -n -m1 -B2 -A22 'java.lang.AssertionError' $a/logs-s0/system.log > $ev/s2-assert-excerpt.txt; head -30 $ev/s2-assert-excerpt.txt | cut -c1-220
alive; $CL count 2>&1 | grep -v '^login'
timeout 60 $NT tablestats ks.m 2>&1 | grep -E 'SSTable count|Memtable cell count|Memtable data size|Memtable off heap|Pending flushes|Local write count' | tee $ev/s2-tablestats.txt
clseg; sst
log "S2b other table: 100 rows + flush ks other"; $CL other 1000 100 2>&1 | grep -v '^login'; ntr s2b-flush-other flush ks other; sst
log "S2c same table: 10 new rows + flush ks m"; $CL rows 1000 10 2>&1 | grep -v '^login'; ntr s2c-flush-m flush ks m; sst; asserts s0
clseg; $CL count 2>&1 | grep -v '^login'
log "S3 control: INSERT with a 65,536-B ck"; $CL insert 65536 2>&1 | grep -v '^login'; asserts s0
log "S4 drain + stop"; ntr s4-drain drain
grep -E 'Caught exception while waiting for memtable flushes|force-recycle|DRAINED' $a/logs-s0/system.log $a/logs-s0/debug.log | cut -c1-250 | tail -5
$CTL stop $ARM s0; clseg; asserts s0
grep -h -E 'Exception|ERROR' $a/logs-s0/system.log | cut -c1-200 | sort | uniq -c | sort -rn | head -8 > $ev/s0-error-summary.txt
for i in $(seq 1 $NR); do
  log "S4 restart $i"; $CTL start $ARM r$i; r=$($CTL ready $ARM r$i 300); log "r$i $r"
  grep -n -m1 -B3 -A40 'Exception encountered during startup' $a/logs-r$i/system.log > $ev/r$i-startup-excerpt.txt
  grep -c 'Exception encountered during startup' $a/logs-r$i/system.log | sed 's/^/"Exception encountered during startup" lines: /'
  head -45 $ev/r$i-startup-excerpt.txt | cut -c1-220
  grep -E 'Replaying|Log replay complete|replayed' $a/logs-r$i/system.log | cut -c1-200 | head -6
  if [ "$r" = READY ]; then $CL count 2>&1 | grep -v '^login'; sst; ntr r$i-flush-m flush ks m; $CTL stop $ARM r$i; fi
  clseg; sst; asserts r$i
  tail -5 $ev/stdout-r$i.log | cut -c1-200 > $ev/r$i-stdout-tail.txt
done
log "== arm $ARM done; $( [ -n "$($CTL pid)" ] && echo 'java STILL RUNNING' || echo 'no java')"
