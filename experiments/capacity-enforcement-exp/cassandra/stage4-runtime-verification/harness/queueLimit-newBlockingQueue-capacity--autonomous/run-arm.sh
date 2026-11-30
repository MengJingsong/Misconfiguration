#!/bin/bash
# One cluster-tier arm (B3e with S4-A4, S4-A7) of order 137 on pc91.
# Usage: run-arm.sh <armdir> <stock|uncapped> <bm:yes|no> <window ms or 0 for none>
set -u
ARM=$1; BUILD=$2; BMON=$3; WIN=$4
W=/mydata/jingsong-cass-s4/o137
if [ "$BUILD" = uncapped ]; then S=$W/src-uncapped; else S=$W/src; fi
D=$W/run1/cluster/$ARM
mkdir -p $D
exec > >(tee -a $D/run-arm.log) 2>&1
log() { echo "[$(date -u +%FT%T.%3NZ) $(date +%s%3N)] $*"; }
run() { log "+ $*"; "$@"; local rc=$?; log "rc=$rc"; return $rc; }
mine() { ps -u $(id -un) -o pid=,ppid=,args= | awk -v p="$1" '$0 ~ p && !/awk/'; }
killtree() { local p=$1; for c in $(ps -o pid= --ppid $p 2>/dev/null); do killtree $c; done; kill $p 2>/dev/null; }
BM=$W/src/build/lib/jars/byteman-4.0.20.jar
BMSUB=$W/src/build/lib/jars/byteman-submit-4.0.20.jar
NT="$S/bin/nodetool -h 127.0.0.1 -p 7199"
STRESS="$S/tools/bin/cassandra-stress"
log "arm=$ARM build=$BUILD S=$S byteman=$BMON window=$WIN"

# 0. preconditions
if [ -n "$(mine CassandraDaemon)" ]; then log "a CassandraDaemon is running: abort"; mine CassandraDaemon; exit 1; fi
for i in $(seq 1 60); do
  BUSY=$(ss -ltn | awk '{print $4}' | grep -E ':(7000|7199|9042|9091|17000|19042)$')
  [ -z "$BUSY" ] && break; log "ports busy: $BUSY"; sleep 2; done
[ -n "$BUSY" ] && { log "ports still busy: abort"; exit 1; }
free -g | head -2

# 1. fresh data
run rm -rf $W/data; mkdir -p $W/data

# 2. start the node
ulimit -n 100000
EXTRA=""
[ "$BMON" = yes ] && EXTRA="-javaagent:$BM=listener:true,script:$W/harness/slow-sampler.btm"
log "+ JVM_EXTRA_OPTS=$EXTRA MAX_HEAP_SIZE=4G HEAP_NEWSIZE=800M CASSANDRA_LOG_DIR=$D/logs $S/bin/cassandra -p $D/pid"
JVM_EXTRA_OPTS="$EXTRA" MAX_HEAP_SIZE=4G HEAP_NEWSIZE=800M CASSANDRA_LOG_DIR=$D/logs $S/bin/cassandra -p $D/pid > $D/start.out 2>&1
up=0
for i in $(seq 1 120); do
  sleep 2
  [ -f $D/pid ] && PID=$(cat $D/pid) && { kill -0 $PID 2>/dev/null || { log "daemon died during start"; tail -30 $D/logs/system.log; exit 1; }; }
  if $NT status 2>/dev/null | grep -q '^UN' && $NT statusbinary 2>/dev/null | grep -q running; then up=1; break; fi
done
[ $up = 1 ] || { log "node not up after 240 s"; exit 1; }
PID=$(cat $D/pid); echo $PID > $D/pid.saved
log "node up, JVM PID $PID"; ps -o pid=,args= -p $PID | tr ' ' '\n' | grep -E 'javaagent|Xmx|Xms|UseG1'
if [ "$BMON" = yes ]; then java -cp $BMSUB org.jboss.byteman.agent.submit.Submit -l > $D/byteman-rules.txt 2>&1; cat $D/byteman-rules.txt; fi

# 3. populate, 4. flush and check
run $STRESS user profile=$W/harness/o137.yaml "ops(insert=1)" n=2000 -rate threads=8 -node 127.0.0.1 -port native=19042 jmx=7199 > $D/stress-populate.txt 2>&1
grep -E "^(Op rate|Partition rate|Total partitions|Total errors|Total operation time)" $D/stress-populate.txt
run $NT flush ce137 t
run $S/bin/cqlsh 127.0.0.1 19042 -e "SELECT count(*) FROM ce137.t" > $D/count.txt 2>&1; cat $D/count.txt
grep -qE '^ +16$' $D/count.txt || { log "count is not 16: continuing but flagged"; }
$NT tablestats ce137.t > $D/tablestats-before.txt 2>&1

# 5. samplers
java -cp $W/harness Poll137 127.0.0.1:7199 1000 400 > $D/poll.txt 2> $D/poll.err &
POLL=$!
jstat -gcutil $PID 1000 > $D/jstat.txt 2>&1 &
JSTAT=$!
jstat -gc $PID 1000 > $D/jstat-gc.txt 2>&1 &
JSTATGC=$!
touch $D/loop.run
( n=0; T0L=$(date +%s); while [ -f $D/loop.run ]; do
    t=$(date +%s%3N); jcmd $PID GC.class_histogram > $D/histo-$t.txt 2>&1; t2=$(date +%s%3N); echo "$t $t2" >> $D/histo-times.txt
    $NT tpstats > $D/tpstats-$t.txt 2>&1
    n=$((n+1)); nxt=$((T0L + 10*n)); now=$(date +%s); [ $nxt -gt $now ] && sleep $((nxt-now))
  done ) &
LOOP=$!
log "samplers: poll=$POLL jstat=$JSTAT loop=$LOOP"

# 6. reads
T0=$(date +%s%3N); echo "T0 $T0" > $D/times.txt
$STRESS user profile=$W/harness/o137.yaml "ops(read1=1)" duration=180s -rate threads=64 fixed=1000/s -node 127.0.0.1 -port native=19042 jmx=7199 > $D/stress.txt 2>&1 &
SP=$!
log "stress read pid $SP, T0=$T0"
# abort monitor (B3e step 8 with S4-A7: OU (KB, jstat -gc column 8) > 85 % of 4 GiB = 3565158 KB)
( while kill -0 $SP 2>/dev/null; do
    OU=$(tail -1 $D/jstat-gc.txt | awk '{print $8}')
    if [ -n "$OU" ] && awk -v o="$OU" 'BEGIN{exit !(o+0>3565158)}'; then echo "ABORT OU=${OU}KB at $(date +%s%3N)" >> $D/abort.txt; killtree $SP; break; fi
    sleep 2; done ) &
ABM=$!

# 7. sampling window
if [ "$WIN" != 0 ]; then
  while [ $(( $(date +%s%3N) - T0 )) -lt 60000 ]; do sleep 0.2; done
  PS=$(date +%s%3N); echo "PL_START $PS" >> $D/times.txt
  log "+ $NT profileload -a READS -s 256 -k 10 ce137 t $WIN"
  $NT profileload -a READS -s 256 -k 10 ce137 t $WIN > $D/profileload.txt 2>&1; rc=$?
  PE=$(date +%s%3N); echo "PL_END $PE" >> $D/times.txt
  log "profileload rc=$rc, window $(( (PE-PS)/1000 )) s"; head -20 $D/profileload.txt
fi

# 9. drain
wait $SP; log "stress ended rc=$?"; TE=$(date +%s%3N); echo "STRESS_END $TE" >> $D/times.txt
kill $ABM 2>/dev/null; wait $ABM 2>/dev/null
grep -E "^(Op rate|Partition rate|Total partitions|Total errors|Total operation time)" $D/stress.txt
sleep 30
rm -f $D/loop.run; wait $LOOP; log "loop stopped"
kill $POLL $JSTAT $JSTATGC 2>/dev/null; wait $POLL $JSTAT $JSTATGC 2>/dev/null
$NT tpstats > $D/tpstats-final.txt 2>&1
$NT tablestats ce137.t > $D/tablestats-after.txt 2>&1

# 10. stop
run $NT stopdaemon
for i in $(seq 1 60); do kill -0 $PID 2>/dev/null || break; sleep 1; done
kill -0 $PID 2>/dev/null && { log "still alive, kill"; kill $PID; sleep 10; kill -9 $PID 2>/dev/null; }
LEFT=$(mine "CassandraDaemon|cassandra-stress|Poll137|jstat|StressAction|org.apache.cassandra.stress")
log "leftover: ${LEFT:-none}"
grep -c '^ERROR' $D/logs/system.log | sed 's/^/system.log ERROR lines: /'
du -sh $W/data; rm -rf $W/data
log "arm $ARM done"
