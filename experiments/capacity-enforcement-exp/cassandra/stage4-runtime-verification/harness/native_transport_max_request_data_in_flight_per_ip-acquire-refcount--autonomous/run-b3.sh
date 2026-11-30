#!/usr/bin/env bash
# One B3e run on ms0640 (with S4-A1, S4-A3, S4-A4, S4-A8). Usage: run-b3.sh <name> <L: 64MiB|32MiB|default> <G: 1GiB|96MiB> <k> <anchor 0|1>
set -uo pipefail
S4=/mydata/jingsong-cass-s4/o70; H=$S4/harness; SRC=$S4/src
NAME=$1; LV=$2; GV=$3; K=$4; ANCHOR=$5
R=$S4/run1/b3/$NAME; mkdir -p $R
exec >> $R/command.log 2>&1
NT="$SRC/bin/nodetool -p 17199"
BYTEMAN=$SRC/build/lib/jars/byteman-4.0.20.jar
ts(){ date +%s%3N; }
log(){ echo "+ [$(date -u +%FT%T.%3NZ) $(ts)] $*"; }
run(){ log "$*"; "$@"; echo "  rc=$?"; }
sleep_until(){ local d=$(( $1 - $(ts) )); [ $d -gt 0 ] && sleep $(awk "BEGIN{print $d/1000}"); return 0; }
col(){ tail -1 $R/poll.tsv 2>/dev/null | cut -f$1; }
PID=; PP=; NL=; HL=; PA=; GPIDS=""
stop_node(){
  [ -n "$PID" ] || return 0
  if kill -0 $PID 2>/dev/null; then log "kill $PID (node)"; kill $PID
    for i in $(seq 1 90); do kill -0 $PID 2>/dev/null || break; sleep 1; done
    kill -0 $PID 2>/dev/null && { log "kill -9 $PID"; kill -9 $PID; sleep 2; }
  fi; log "node stopped"; }
cleanup(){
  for p in $GPIDS $PA; do kill -9 $p 2>/dev/null; done
  touch $R/stop; [ -n "$PP" ] && kill $PP 2>/dev/null
  for p in $GPIDS $PA $PP $NL $HL; do wait $p 2>/dev/null; done
  stop_node
  log "leftovers:"; ps -u $(id -un) -o pid=,args= | awk '/CassandraDaemon|gen\.py|JmxPoll|jcmd/ && !/awk/'
  log "ports:"; ss -ltn | awk '$4 ~ /:(17000|19042|17199|9091)$/'
}
fail(){ echo "RUN-FAILED: $*"; cleanup; exit 1; }

log "RUN $NAME L=$LV G=$GV k=$K anchor=$ANCHOR"
A=$(df --output=avail -k /mydata | tail -1); log "avail_kB=$A"; [ "$A" -gt $((3*1024*1024)) ] || fail "disk < 3 GiB"
for i in $(seq 1 60); do B=$(ss -ltn | awk '$4 ~ /:(17000|19042|17199|9091)$/' | wc -l); [ "$B" -eq 0 ] && break; sleep 2; done
log "ports busy count=$B"; [ "$B" -eq 0 ] || fail "ports busy"
rm -rf $S4/run/data $S4/run/commitlog $S4/run/saved_caches $S4/run/hints $S4/run/cdc
mkdir -p $S4/run/{data,commitlog,saved_caches,hints,cdc} $R/logs
run python3 -I $H/yamledit.py $S4/cassandra.yaml.pristine $SRC/conf/cassandra.yaml $S4 $LV $GV
cp $SRC/conf/cassandra.yaml $R/cassandra.yaml; tail -17 $R/cassandra.yaml
log "start node"
( cd $SRC && MAX_HEAP_SIZE=2G HEAP_NEWSIZE=400M CASSANDRA_LOG_DIR=$R/logs \
  JVM_EXTRA_OPTS="-XX:NativeMemoryTracking=summary -javaagent:$BYTEMAN=script:$H/slow.btm" \
  bin/cassandra -p $R/pid > $R/start.out 2>&1 )
for i in $(seq 1 30); do [ -s $R/pid ] && break; sleep 1; done
PID=$(cat $R/pid 2>/dev/null); log "pid=$PID"; [ -n "$PID" ] || fail "no pid"
ps -o pid=,args= -p $PID | cut -c1-200
UP=0
for i in $(seq 1 100); do
  kill -0 $PID 2>/dev/null || fail "JVM died during start"
  if $NT status 2>/dev/null | grep -q '^UN' && $NT statusbinary 2>/dev/null | grep -q running; then UP=1; break; fi
  sleep 3
done
[ $UP -eq 1 ] || fail "node not up in 300 s"
log "node UN + binary running"
run $SRC/bin/cqlsh 127.0.0.1 19042 -e "CREATE KEYSPACE IF NOT EXISTS s4 WITH replication={'class':'SimpleStrategy','replication_factor':1}; CREATE TABLE IF NOT EXISTS s4.blobs (k int PRIMARY KEY, v blob);"
sleep 2
run $NT clientstats
log "knobs (JMX)"; for f in NativeTransportMaxConcurrentRequestsInBytesPerIp NativeTransportMaxConcurrentRequestsInBytes; do
  echo "$f=$($NT sjk mx -b org.apache.cassandra.db:type=StorageService -mg -f $f 2>&1 | tail -1)"; done
echo "sjk RequestsSize=$($NT sjk mx -b org.apache.cassandra.metrics:type=Client,name=RequestsSize -mg -f Value 2>&1 | tail -1)"
log "byteman in system.log:"; grep -i byteman $R/logs/system.log | head -3; grep -c . $R/logs/system.log
log "start samplers"
java -cp $S4/poll JmxPoll 17199 $R/poll.tsv 250 > $R/poll.err 2>&1 & PP=$!
( while [ ! -e $R/stop ] && kill -0 $PID 2>/dev/null; do echo "T $(ts)"; jcmd $PID VM.native_memory summary 2>&1 | grep -E 'Total: |- +Other \('; done ) > $R/nmt.txt 2>&1 & NL=$!
( while [ ! -e $R/stop ] && kill -0 $PID 2>/dev/null; do echo "T $(ts) $(jcmd $PID GC.heap_info 2>&1 | grep -m1 'heap')"; sleep 0.5; done ) > $R/heap.txt 2>&1 & HL=$!
log "samplers poll=$PP nmt=$NL heap=$HL"
sleep 3
log "baseline GC.run + heap_info + NMT"
jcmd $PID GC.run > /dev/null 2>&1; { echo "T $(ts)"; jcmd $PID GC.heap_info; } > $R/baseline-heap.txt 2>&1
{ echo "T $(ts)"; jcmd $PID VM.native_memory summary; } > $R/baseline-nmt.txt 2>&1
grep -m1 heap $R/baseline-heap.txt; grep -E 'Other \(' $R/baseline-nmt.txt
log "poller last: $(tail -1 $R/poll.tsv)"
sleep 5
BASEC=0
if [ "$ANCHOR" = 1 ]; then
  python3 -I $H/gen.py 127.0.0.1 19042 0 0 > $R/anchor.log 2>&1 & PA=$!
  log "anchor pid=$PA"
  for i in $(seq 1 40); do [ "$(col 4)" = 1 ] && break; sleep 0.25; done
  BASEC=1; log "anchor connected: conn=$(col 4)"
fi
T0=$(ts); echo "T0 $T0" > $R/schedule.txt; log "T0=$T0"
for g in $(seq 1 $K); do
  sleep_until $(( T0 + 4000*(g-1) ))
  python3 -I $H/gen.py 127.0.0.1 19042 $g > $R/gen$g.log 2>&1 & GP=$!; GPIDS="$GPIDS $GP"
  echo "gen$g start $(ts) pid=$GP" >> $R/schedule.txt; log "gen $g start pid=$GP"
  if [ $g -lt $K ]; then
    sleep_until $(( T0 + 4000*(g-1) + 3000 ))
    kill -9 $GP; wait $GP 2>/dev/null; echo "gen$g kill $(ts)" >> $R/schedule.txt; log "gen $g killed; poll: $(tail -1 $R/poll.tsv)"
    for i in $(seq 1 8); do [ "$(col 4)" = "$BASEC" ] && break; sleep 0.25; done
    echo "gen$g closed-seen $(ts) conn=$(col 4)" >> $R/schedule.txt; log "after kill conn=$(col 4)"
  fi
done
TL=$(( T0 + 4000*(K-1) ))
sleep_until $(( TL + 1500 ))
log "peak GC.run + heap_info (last gen start + 1.5 s)"
{ echo "T $(ts) poll: $(tail -1 $R/poll.tsv)"; jcmd $PID GC.run >/dev/null 2>&1; echo "T $(ts) after GC.run poll: $(tail -1 $R/poll.tsv)"; jcmd $PID GC.heap_info; } > $R/peak-heap.txt 2>&1
cat $R/peak-heap.txt | head -3
log "drain wait (RequestsSize == 0, <= 240 s)"
DS=$(ts)
while :; do
  v=$(col 2); [ "$v" = 0 ] && [ $(( $(ts) - TL )) -gt 3000 ] && break
  [ $(( $(ts) - DS )) -gt 240000 ] && { log "drain timeout v=$v"; break; }
  sleep 1
done
log "drained: $(tail -1 $R/poll.tsv)"; echo "drained $(ts)" >> $R/schedule.txt
sleep 3
for p in $GPIDS $PA; do kill -9 $p 2>/dev/null; done; for p in $GPIDS $PA; do wait $p 2>/dev/null; done
log "gens killed"
{ echo "T $(ts)"; jcmd $PID GC.heap_info; jcmd $PID VM.native_memory summary | grep -E 'Total: |Other \('; } > $R/end-mem.txt 2>&1
touch $R/stop; kill $PP 2>/dev/null; wait $PP 2>/dev/null; wait $NL $HL 2>/dev/null
log "samplers stopped"
grep -c '' $R/poll.tsv; grep -c '^T' $R/nmt.txt; grep -c '^T' $R/heap.txt
grep '^ERROR' $R/logs/system.log | head -5; echo "WARN count: $(grep -c '^WARN' $R/logs/system.log)"
stop_node
PID_DONE=$PID; PID=
for i in $(seq 1 60); do B=$(ss -ltn | awk '$4 ~ /:(17000|19042|17199|9091)$/' | wc -l); [ "$B" -eq 0 ] && break; sleep 2; done
log "ports busy after stop=$B"
log "leftovers:"; ps -u $(id -un) -o pid=,args= | awk '/CassandraDaemon|gen\.py|JmxPoll|jcmd/ && !/awk/'
du -sh $S4/run/data $S4/run/commitlog 2>/dev/null
rm -rf $S4/run/data $S4/run/commitlog $S4/run/saved_caches $S4/run/hints $S4/run/cdc
log "RUN-DONE $NAME"
