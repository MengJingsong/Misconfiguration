#!/bin/bash
# o172 cluster tier (B3e, with S4-A1(b)(c)(d)(h)). Run on the node, detached; PID in /mydata/s4/DRIVER-jingsong-c172.pid.
export S4=/mydata/jingsong-cass-s4/o172; export CASSANDRA_LOG_DIR=$S4/node/logs
mkdir -p $S4/logs
exec > >(tee -a $S4/logs/cluster-driver.log) 2>&1
HEAP=${HEAP:-16G}
ulimit -n 100000
echo "CLUSTER START $(date) $(date +%s%3N) heap=$HEAP"; free -g; df -h $S4
PID=
cleanup() { [ -n "$JS" ] && kill $JS 2>/dev/null
  if [ -f $S4/node/cassandra.pid ] && kill -0 $(cat $S4/node/cassandra.pid) 2>/dev/null; then
    echo "TRAP: stopping node"; kill $(cat $S4/node/cassandra.pid); sleep 30; kill -9 $(cat $S4/node/cassandra.pid) 2>/dev/null; fi
  echo "CLUSTER EXIT $(date) $(date +%s%3N)"; }
trap cleanup EXIT
die() { echo "ABORT: $*"; exit 1; }
chkdisk() { AV=$(df -BG --output=avail $S4 | tail -1 | tr -dc 0-9); echo "DISK avail=${AV}G ($1)"; [ "$AV" -ge 4 ] || die "disk below 4 GB free"; }
start() { B=$1; RUN=$2; EXTRA=$3; C=$S4/cass-$B
  echo "== start $B $RUN extra='$EXTRA' $(date +%s%3N)"
  MAX_HEAP_SIZE=$HEAP HEAP_NEWSIZE=4G \
  JVM_EXTRA_OPTS="-Xlog:gc*:file=$S4/node/logs/gc-$RUN.log:time,uptime $EXTRA" \
    $C/bin/cassandra -p $S4/node/cassandra.pid > $S4/node/logs/start-$RUN.out 2>&1
  sleep 10; T=0
  until grep -q "Starting listening for CQL clients" $S4/node/logs/system.log 2>/dev/null; do
    sleep 5; T=$((T+5)); [ -f $S4/node/cassandra.pid ] && kill -0 $(cat $S4/node/cassandra.pid) 2>/dev/null || die "daemon died during start"
    [ $T -lt 600 ] || die "start timeout"; done
  PID=$(cat $S4/node/cassandra.pid); echo "node pid $PID"; ps -o args= -p $PID | tr ' ' '\n' | grep -E 'Xmx|o172|G1HeapRegionSize'
  $C/bin/nodetool -p 17199 status | grep 127.0.0.1; }
stop() { P=$(cat $S4/node/cassandra.pid); kill $P; T=0; while kill -0 $P 2>/dev/null; do sleep 2; T=$((T+2)); [ $T -lt 120 ] || { kill -9 $P; sleep 2; }; done
  mv $S4/node/logs/system.log $S4/node/logs/system-$1.log; echo "== stopped $1 $(date +%s%3N)"; }
readrun() { B=$1; RUN=$2; PK=$3; C=$S4/cass-$B
  echo "== readrun $RUN build=$B pk=$PK $(date +%s%3N)"
  jcmd $PID JFR.start name=$RUN settings=profile filename=$S4/jfr-$RUN.jfr
  # S4-A5 (defect R2): jstat cannot attach (-XX:+PerfDisableSharedMem); sample heap with jcmd GC.heap_info every 1 s
  ( while kill -0 $PID 2>/dev/null; do echo "T $(date +%s%3N)"; jcmd $PID GC.heap_info 2>&1 | grep -E 'garbage-first heap|region size|humongous'; sleep 1; done ) > $S4/heap-$RUN.txt 2>&1 & JS=$!
  python3 $S4/client/o172.py $C read $PK | tee $S4/client-$RUN.txt
  sleep 5; kill $JS; JS=; jcmd $PID JFR.stop name=$RUN
  java $S4/client/JfrDob.java $S4/jfr-$RUN.jfr | tee $S4/dob-$RUN.txt | tail -3
  $C/bin/nodetool -p 17199 status | grep 127.0.0.1 | tee $S4/status-$RUN.txt
  kill -0 $PID 2>/dev/null || die "node died in $RUN"; chkdisk $RUN; }
bofe() { RUN=$1; MARK=$2
  tail -n +$MARK $S4/node/logs/system.log | grep -A12 BufferOverflowException | head -40 | tee $S4/bofe-$RUN.txt
  tail -n +$MARK $S4/node/logs/system.log | awk '/^ERROR/{f=1} f{print; n++} n>=90{exit}' > $S4/bofe-full-$RUN.txt; }   # S4-A6: whole ERROR block

PHASE=${PHASE:-all}
chkdisk begin
if [ $PHASE = all ] || [ $PHASE = stock ]; then
# 1. stock node: load data once
start stock S0
python3 $S4/client/o172.py $S4/cass-stock load || die "load failed"
$S4/cass-stock/bin/nodetool -p 17199 flush o172
du -sh $S4/node/data $S4/node/commitlog; chkdisk load
# 2. stock reads
readrun stock C1 150
readrun stock C2 400
mark=$(wc -l < $S4/node/logs/system.log)
readrun stock C3 2560
bofe C3 $mark
readrun stock C4 150
stop stock
fi
if [ $PHASE = all ] || [ $PHASE = patched ]; then
# 3. patched node, cap 300 MiB, same data
start patched P0 "-Do172.dob.max_array_size=314572800"
readrun patched C5 150
mark=$(wc -l < $S4/node/logs/system.log)
readrun patched C6 400
bofe C6 $mark
mark=$(wc -l < $S4/node/logs/system.log)
readrun patched C7 2560
bofe C7 $mark
stop patched
fi
# 4. nothing left running
ps -u $(id -un) -o pid=,args= | awk -v s="$S4/cass-" 'index($0,s) && !/awk/ {f=1; print} END {if (!f) print "no node left"}'
ps -u $(id -un) -o pid=,args= | awk '/GC.heap_info|jstat/ && !/awk/ {f=1; print} END {if (!f) print "no heap sampler left"}'
echo CLUSTER_DONE
