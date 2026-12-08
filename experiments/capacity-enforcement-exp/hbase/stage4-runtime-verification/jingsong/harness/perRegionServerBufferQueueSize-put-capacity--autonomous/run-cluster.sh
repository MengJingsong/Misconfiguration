#!/usr/bin/env bash
# Cluster tier (B3 as amended A6-A11) on pc99.
# Usage on the node: setsid -f bash $R/harness/run-cluster.sh > $R/logs/run-cluster.out 2>&1 < /dev/null
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/perRegionServerBufferQueueSize-put-capacity-run1
S4=$R
H=$R/hbase
JCMD=$JAVA_HOME/bin/jcmd
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs/hbase HBASE_PID_DIR=$R/pids HBASE_HEAPSIZE=1g
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
die() { log "FATAL: $*"; exit 1; }
RSPID=""; PAUSED=""; WD=""; CPID=""
cleanup() {
  [ -n "$PAUSED" ] && kill -CONT "$RSPID" 2>/dev/null && log "trap: SIGCONT RS"
  [ -n "$WD" ] && kill "$WD" 2>/dev/null
  [ -n "$CPID" ] && kill -0 "$CPID" 2>/dev/null && { log "killing client $CPID"; kill "$CPID"; sleep 3; kill -9 "$CPID" 2>/dev/null; }
  log "teardown"
  if [ -f $R/pids/hbase-$USER-master.pid ]; then timeout 120 $H/bin/hbase master stop --shutDownCluster > $R/logs/stop-master.out 2>&1; fi
  for i in $(seq 1 90); do
    m=$(cat $R/pids/hbase-$USER-master.pid 2>/dev/null); r=$(cat $R/pids/hbase-$USER-regionserver.pid 2>/dev/null)
    { [ -n "$m" ] && kill -0 $m 2>/dev/null; } || { [ -n "$r" ] && kill -0 $r 2>/dev/null; } || break; sleep 1; done
  $H/bin/hbase-daemon.sh stop zookeeper
  sleep 3
  for d in master regionserver zookeeper; do p=$(cat $R/pids/hbase-$USER-$d.pid 2>/dev/null); [ -n "$p" ] && kill -0 $p 2>/dev/null && { log "killing leftover $d $p"; kill $p; sleep 5; kill -9 $p 2>/dev/null; }; done
  log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
  log "ports left: [$(ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b' | tr '\n' ' ')]"
}
trap cleanup EXIT
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none)"
java -version 2>&1 | head -2
ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b' && die "ports busy"
[ -d $H ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $H
mkdir -p $R/{root,wal,tmp,zk,logs/hbase,pids,client,cluster}
rm -rf $R/conf; cp -r $H/conf $R/conf
cat > $R/conf/hbase-site.xml <<XML
<?xml version="1.0"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$R/root</value></property>
  <property><name>hbase.wal.dir</name><value>file://$R/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$R/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$R/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
</configuration>
XML
echo localhost > $R/conf/regionservers
cat $R/conf/hbase-site.xml
$H/bin/hbase version 2>&1 | head -1
cp $R/harness/MuxLoad.java $R/harness/log4j2-client.properties $R/client/; md5sum $R/harness/MuxLoad.java
CP="$($H/bin/hbase classpath)"
L4J=$(ls $H/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')
CCP="$L4J$CP:$R/client"
(cd $R/client && javac -nowarn -cp "$CP" MuxLoad.java 2>&1 | grep -v '^Note:') ; [ -f $R/client/MuxLoad.class ] || die "javac failed"
t0=$(date +%s)
for d in zookeeper master regionserver; do $H/bin/hbase-daemon.sh start $d; done
for i in $(seq 1 180); do grep -q 'Master has completed initialization' $R/logs/hbase/*master*.log 2>/dev/null && break; sleep 1; done
log "master initialised after $(( $(date +%s) - t0 )) s"
RSPID=$(cat $R/pids/hbase-$USER-regionserver.pid)
for d in zookeeper master regionserver; do p=$(cat $R/pids/hbase-$USER-$d.pid); log "$d pid $p: $(ps -o args= -p $p | tr ' ' '\n' | grep -E '^-Xm|GC$' | tr '\n' ' ')"; done
for i in $(seq 1 60); do echo status | $H/bin/hbase shell -n > $R/cluster/status-start.out 2>&1; grep -q '1 servers\|1 active master.*1 servers' $R/cluster/status-start.out && break; sleep 2; done
grep -E 'servers|master' $R/cluster/status-start.out | head -3
echo "create 'mtx','f'" | $H/bin/hbase shell -n > $R/cluster/create.out 2>&1; tail -3 $R/cluster/create.out
hk() { awk '/garbage-first heap/{for(i=1;i<=NF;i++) if($i=="used"){v=$(i+1); sub(/K,?/,"",v); print v}}' "$1"; }
measure() { # $1 = output file
  $JCMD $CPID GC.run_finalization > /dev/null 2>&1; $JCMD $CPID GC.run > /dev/null 2>&1; $JCMD $CPID GC.run > /dev/null 2>&1
  $JCMD $CPID GC.class_histogram > $1.histo 2>&1
  $JCMD $CPID GC.heap_info > $1.heap 2>&1
  grep VmRSS /proc/$CPID/status > $1.rss
  $JCMD $CPID VM.native_memory summary > $1.nmt 2>&1
}
RUNS="D:1000:200000 D:10000:200000 D:50000:200000 D:2147483647:200000 S:1000:200000 S:10000:200000 S:50000:200000 S:2147483647:200000 S:10000:400000"
for run in $RUNS; do
  IFS=: read MODE N M <<<"$run"
  [ $MODE = D ] && FLUSH=600000 || FLUSH=0
  O=$R/cluster/$MODE-$N-$M
  log "=== run $MODE N=$N M=$M flushMs=$FLUSH"
  echo "truncate_preserve 'mtx'" | $H/bin/hbase shell -n > $O.truncate.out 2>&1; tail -2 $O.truncate.out
  rm -f $S4/go $S4/go.done
  java -Xms1g -Xmx1g -XX:+UseG1GC -XX:NativeMemoryTracking=summary \
    -Dlog4j2.configurationFile=$R/client/log4j2-client.properties -cp "$CCP" \
    MuxLoad $N $M 1024 $S4/go $FLUSH > $O.client.log 2>&1 &
  CPID=$!
  for i in $(seq 1 600); do grep -q 'READY' $O.client.log && break; kill -0 $CPID 2>/dev/null || break; sleep 0.1; done
  grep -q READY $O.client.log || { log "client not READY"; cat $O.client.log | tail -20; die "client failed"; }
  sleep 3
  measure $O.pre
  log "baseline heap used $(hk $O.pre.heap) K; PutStatus/Put in baseline: $(grep -cE 'HTableMultiplexer\$PutStatus$| org\.apache\.hadoop\.hbase\.client\.Put$' $O.pre.histo)"
  if [ $MODE = S ]; then
    kill -STOP $RSPID; PAUSED=1; tstop=$(date +%s.%N); log "RS $RSPID SIGSTOP ($(grep State /proc/$RSPID/status))"
    ( sleep 40; kill -CONT $RSPID 2>/dev/null && echo "[watchdog] SIGCONT after 40 s" ) & WD=$!
  fi
  touch $S4/go
  for i in $(seq 1 300); do grep -q 'MEASURE NOW' $O.client.log && break; kill -0 $CPID 2>/dev/null || break; sleep 0.1; done
  grep -q 'MEASURE NOW' $O.client.log || log "no MEASURE NOW within 30 s"
  measure $O.post
  log "post heap used $(hk $O.post.heap) K"
  if [ $MODE = S ]; then
    log "RS state before CONT: $(grep State /proc/$RSPID/status)"
    kill -CONT $RSPID; PAUSED=""; kill $WD 2>/dev/null; WD=""
    log "RS SIGCONT; paused $(echo "$(date +%s.%N) - $tstop" | bc) s"
  fi
  touch $S4/go.done
  for i in $(seq 1 1200); do kill -0 $CPID 2>/dev/null || break; sleep 0.1; done
  kill -0 $CPID 2>/dev/null && { log "client still running; killing"; kill $CPID; sleep 2; kill -9 $CPID 2>/dev/null; }
  wait $CPID; log "client exit $?"; CPID=""
  grep -E 'LOCATION|WARM|READY|LOADED|STATUS|MEASURE|FINAL' $O.client.log
  for c in 'org.apache.hadoop.hbase.client.HTableMultiplexer$PutStatus' 'org.apache.hadoop.hbase.client.Put' 'org.apache.hadoop.hbase.KeyValue' '[B'; do
    a=$(awk -v c="$c" '$4==c{print $2" "$3}' $O.pre.histo); b=$(awk -v c="$c" '$4==c{print $2" "$3}' $O.post.histo)
    log "histo $c pre=[${a:-0 0}] post=[${b:-0 0}]"
  done
  kill -0 $RSPID || die "RS died"
  echo status | $H/bin/hbase shell -n > $O.status.out 2>&1; log "status: $(grep -E 'servers' $O.status.out | head -1)"
done
grep -cE 'ABORTING|Session expired|YouAreDeadException' $R/logs/hbase/*regionserver*.log | sed 's/^/RS log abort\/expiry lines: /'
log "runs done"
