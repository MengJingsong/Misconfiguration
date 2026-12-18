#!/usr/bin/env bash
# A11 B20 one lifetime (pc89; DESIGN §5 "Lifetime"), adapted from stage 2's run-arm.sh.
#   run-arm.sh <label> <T|C> <set prefix> <cap seconds> [nodump]
#   T: pristine-<prefix>T, unmodified      C: pristine-<prefix>C, SecondaryIndexManager TRACE after startup (stage 2's C)
#   budget: always the shipped default (MAX_HEAP_SIZE, HEAP_NEWSIZE, MAX_DIRECT_MEMORY_SIZE unset); a run whose
#           VM.flags differ from 31,744 / 15,872 MiB is stopped before the trigger (result budget=MISMATCH -> INVALID)
#   instrument added to every arm: -Xlog:classhisto*=trace (class histogram at each Full GC, own file)
#   nodump: -XX:-HeapDumpOnOutOfMemoryError (D-T-2/3, as stage 2's T4-2/3)
# Trigger: CREATE INDEX t_ck ON ks.t (ck). Endpoint: first java.lang.OutOfMemoryError in stdout.log/system.log, JVM exit,
# 'Index build of t_ck complete', or the cap (seconds after the trigger). On OOM: wait for a stable hprof (10 s, <= 900 s).
set -uo pipefail
L=$1 ARM=$2 X=$3 CAP=$4 OPT=${5:-}
ROOT=/mydata/jingsong-oom/a11-B20; H=$ROOT/harness; RD=$ROOT/runs/$L; BUILD=$ROOT/tree
export CASSANDRA_HOME=$BUILD
NT="$BUILD/bin/nodetool -h 127.0.0.1"
JCMD=/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd
WANT_HEAP=33285996544 WANT_DIRECT=16642998272
case $ARM in T) SET=${X}T;; C) SET=${X}C;; *) echo "bad arm"; exit 2;; esac
EXTRA="-Xlog:classhisto*=trace:file=$RD/logs/classhisto.log:uptime"
[ "$OPT" = nodump ] && EXTRA="$EXTRA -XX:-HeapDumpOnOutOfMemoryError"

rm -rf "$ROOT/work"; bash "$H/clone.sh" "$ROOT/pristine-$SET" "$ROOT/work" > /tmp/a11b20-clone.out 2>&1 || { cat /tmp/a11b20-clone.out; exit 1; }
bash "$H/victim-ctl.sh" start "$L" default default "$EXTRA" || exit 1
log(){ echo "[$(TZ=America/New_York date '+%F %T %Z')] $*" | tee -a "$RD/run.log"; }
res(){ echo "$*" >> "$RD/result.txt"; }
: > "$RD/run.log"; : > "$RD/result.txt"
cat /tmp/a11b20-clone.out >> "$RD/run.log"
res "label=$L arm=$ARM set=$SET heap=default direct=default cap=$CAP opt=$OPT"
bash "$H/victim-ctl.sh" ready "$L" | tee -a "$RD/run.log" || { res "outcome=START_FAILED"; bash "$H/victim-ctl.sh" stop "$L"; exit 1; }
P=$(cat "$RD/cass.pid")
DD=$(cat "$RD/dumpdir")
alive(){ kill -0 "$P" 2>/dev/null; }
oomseen(){ grep -qF "java.lang.OutOfMemoryError" "$RD/stdout.log" "$RD/logs/system.log" 2>/dev/null; }
donestr(){ grep -q "Index build of t_ck complete" "$RD/logs/system.log" 2>/dev/null; }
hardstop(){ if alive; then kill "$P"; for i in $(seq 1 60); do alive || break; sleep 1; done; alive && kill -9 "$P"; fi; }

MH=$(grep -oP 'MaxHeapSize=\K\d+' "$RD/vmflags.txt"); MD=$(grep -oP 'MaxDirectMemorySize=\K\d+' "$RD/vmflags.txt")
res "budget: MaxHeapSize=$MH MaxDirectMemorySize=$MD"
if [ "$MH" != "$WANT_HEAP" ] || [ "$MD" != "$WANT_DIRECT" ]; then
  res "budget=MISMATCH"; res "outcome=BUDGET_MISMATCH"; log "budget mismatch; stopping before the trigger"; hardstop; exit 1
fi
res "budget=OK"

# no compaction may overlap the build
timeout 60 $NT compactionstats > "$RD/cstats-pre.txt" 2>&1
res "pre_compactionstats: $(head -1 "$RD/cstats-pre.txt") active=$(grep -cE 'ks +t ' "$RD/cstats-pre.txt")"
ls -l "$ROOT"/work/data/ks/t-*/ > "$RD/listing-pre.txt" 2>&1

# samplers: jcmd GC.heap_info + RssAnon every 2 s; nodetool compactionstats every 5 s
touch "$RD/sampler.run"
( setsid nohup bash -c "while [ -f '$RD/sampler.run' ] && kill -0 $P 2>/dev/null; do
    t=\$(date +%s.%N); h=\$(timeout 10 $JCMD $P GC.heap_info 2>/dev/null | grep -m1 -E 'garbage-first heap' | tr -s ' ');
    ra=\$(awk '/RssAnon/{print \$2}' /proc/$P/status 2>/dev/null);
    echo \"\$t|\$h|rssAnonKB=\$ra\" >> '$RD/heap.csv'; sleep 2; done" < /dev/null > /dev/null 2>&1 & echo $! > "$RD/sampler1.pid" )
( setsid nohup bash -c "while [ -f '$RD/sampler.run' ] && kill -0 $P 2>/dev/null; do
    echo \"=== \$(date +%s.%N)\" >> '$RD/cstats.log'; timeout 15 $NT compactionstats >> '$RD/cstats.log' 2>&1; sleep 5; done" < /dev/null > /dev/null 2>&1 & echo $! > "$RD/sampler2.pid" )

sleep 30
timeout 60 $JCMD "$P" GC.heap_info > "$RD/baseline.txt" 2>&1
timeout 300 $JCMD "$P" GC.class_histogram > "$RD/histo-pre.txt" 2>&1
res "baseline_histo_total: $(tail -1 "$RD/histo-pre.txt")"
python3 "$H/jvm.py" proc "$P" > "$RD/jvmpy-proc-pre.json" 2>&1
if [ "$ARM" = C ]; then
  timeout 60 $NT setlogginglevel org.apache.cassandra.index.SecondaryIndexManager TRACE
  log "TRACE set for SecondaryIndexManager"
fi
T0=$(date +%s.%N)
log "trigger: CREATE INDEX t_ck ON ks.t (ck)"
( timeout 120 "$BUILD/bin/cqlsh" --protocol-version=4 --request-timeout=60 127.0.0.1 -e "CREATE INDEX t_ck ON ks.t (ck)" > "$RD/trigger.out" 2>&1; echo "rc=$?" >> "$RD/trigger.out" ) &
OUT=""
while :; do
  sleep 2
  if oomseen; then OUT=OOM; break; fi
  if ! alive; then OUT=DIED; break; fi
  if donestr; then OUT=COMPLETED; break; fi
  python3 -c "import sys,time; sys.exit(0 if time.time()-$T0 >= $CAP else 1)" && { OUT=TIMEOUT; break; }
done
TE=$(date +%s.%N)
res "trigger_epoch=$T0"
res "endpoint_seconds=$(python3 -c "print(round($TE-$T0,1))")"
log "outcome $OUT"; res "outcome=$OUT"
wait 2>/dev/null
res "trigger: $(tr '\n' ' ' < "$RD/trigger.out" | cut -c1-300)"

case $OUT in
  OOM)
    grep -n -m1 -F "java.lang.OutOfMemoryError" "$RD/stdout.log" "$RD/logs/system.log" 2>/dev/null | head -2 | sed 's/^/first_oom: /' >> "$RD/result.txt"
    # dump (if on), then the shipped OnOutOfMemoryError kill -9; then a stable hprof
    last=-1; stable=0
    for i in $(seq 1 450); do
      hp=$(ls "$DD"/*.hprof 2>/dev/null | head -1); sz=$( [ -n "$hp" ] && stat -c %s "$hp" || echo 0)
      if [ "$sz" = "$last" ]; then stable=$((stable+2)); else stable=0; fi; last=$sz
      if ! alive && [ $stable -ge 10 ]; then break; fi
      sleep 2
    done
    res "jvm_gone_seconds=$(python3 -c "import time; print(round(time.time()-$T0,1))")"
    hardstop
    ;;
  COMPLETED)
    sleep 10
    timeout 60 $JCMD "$P" GC.heap_info > "$RD/heap-post.txt" 2>&1
    python3 "$H/writer.py" cql "SELECT count(*) FROM ks.t WHERE ck = 1" 120 > "$RD/useful.txt" 2>&1
    res "useful_ck1: $(tail -1 "$RD/useful.txt" | cut -c1-200)"
    timeout 600 $NT drain > "$RD/drain.out" 2>&1; hardstop
    ;;
  TIMEOUT)
    timeout 120 $JCMD "$P" GC.heap_info > "$RD/heap-at-cap.txt" 2>&1
    hardstop
    ;;
  *)
    hardstop
    ;;
esac
alive && kill -9 "$P"
rm -f "$RD/sampler.run"; sleep 3
for f in sampler1 sampler2; do kill "$(cat "$RD/$f.pid" 2>/dev/null)" 2>/dev/null; done
grep -h "Calculated page size" "$RD"/logs/debug.log* 2>/dev/null | head -3 | sed 's/^/trace: /' >> "$RD/result.txt"
grep -h -E "Submitting index build of t_ck|Index build of t_ck complete|became queryable|failed build" "$RD/logs/system.log" | cut -c1-260 | sed 's/^/syslog: /' >> "$RD/result.txt"
grep -h -B2 -A3 -F "java.lang.OutOfMemoryError" "$RD/stdout.log" | head -40 > "$RD/stdout-oom.txt" 2>/dev/null

# analysis (after the JVM is gone)
hp=$(ls "$DD"/*.hprof 2>/dev/null | head -1)
if [ -n "$hp" ]; then
  res "hprof=$hp size=$(stat -c %s "$hp")"
  if grep -q "Heap dump file created" "$RD/stdout.log"; then
    nice -n 19 python3 "$H/hprofhist-a11.py" "$hp" 30 > "$RD/hprofhist.txt" 2>&1
    nice -n 19 python3 "$H/hprofstacks.py" "$hp" SecondaryIndexManager > "$RD/hprofstacks.txt" 2>&1
  else res "hprof incomplete (no 'Heap dump file created'): not parsed"; fi
  rm -f "$hp"; res "hprof deleted after analysis"
fi
rmdir "$DD" 2>/dev/null
python3 "$H/classhisto.py" "$RD/logs/classhisto.log" > "$RD/classhisto-last.txt" 2>&1
python3 "$H/gcwin.py" "$RD/logs" > "$RD/gcwin.txt" 2>&1
python3 "$H/summarize.py" "$RD" > "$RD/summary.txt" 2>&1
python3 "$H/verdict.py" run "$RD" > "$RD/verdict.json" 2>&1
du -sh "$ROOT/work" >> "$RD/run.log" 2>&1
rm -rf "$ROOT/work"
log "done $L"
