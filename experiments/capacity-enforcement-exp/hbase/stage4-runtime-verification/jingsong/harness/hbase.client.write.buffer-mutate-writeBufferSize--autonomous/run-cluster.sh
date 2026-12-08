#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A7) on pc99. Usage on the node: setsid -f bash run-cluster.sh > $R/logs/run-cluster.out 2>&1
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.client.write.buffer-mutate-writeBufferSize-run1
H=$R/hbase
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs/hbase HBASE_PID_DIR=$R/pids HBASE_HEAPSIZE=2G
N=400000
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
die() { log "FATAL: $*"; exit 1; }
RS=""
cleanup() {
  [ -n "$RS" ] && kill -CONT "$RS" 2>/dev/null
  log "teardown"
  if [ -f $R/pids/hbase-$USER-master.pid ]; then timeout 120 $H/bin/hbase master stop --shutDownCluster > $R/logs/stop-master.out 2>&1; fi
  for i in $(seq 1 90); do
    m=$(cat $R/pids/hbase-$USER-master.pid 2>/dev/null); r=$(cat $R/pids/hbase-$USER-regionserver.pid 2>/dev/null)
    { [ -n "$m" ] && kill -0 $m 2>/dev/null; } || { [ -n "$r" ] && kill -0 $r 2>/dev/null; } || break; sleep 1; done
  $H/bin/hbase-daemon.sh stop zookeeper
  sleep 3
  for d in master regionserver zookeeper; do p=$(cat $R/pids/hbase-$USER-$d.pid 2>/dev/null); [ -n "$p" ] && kill -0 $p 2>/dev/null && { log "killing leftover $d $p"; kill $p; sleep 5; kill -9 $p 2>/dev/null; }; done
  pgrep -u $USER -f 'WbProbe' >/dev/null && pkill -u $USER -f 'java.*WbProbe'
  log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
  log "ports left: [$(ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b' | tr '\n' ' ')]"
}
trap cleanup EXIT
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none)"
ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b' && die "ports busy"
[ -d $H ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $H
rm -rf $R/conf; cp -r $H/conf $R/conf
sed -i "s#<value>./tmp</value>#<value>$R/tmp</value>#; /hbase.cluster.distributed/{n;s#<value>false</value>#<value>true</value>#}" $R/conf/hbase-site.xml
cat $R/conf/hbase-site.xml | grep -A1 '<name>' | grep -v '^--'
mkdir -p $R/logs/hbase $R/pids $R/probe $R/cluster
$H/bin/hbase version 2>&1 | head -1
cp $R/harness/WbProbe.java $R/probe/; md5sum $R/harness/WbProbe.java
CP="$($H/bin/hbase classpath)"
(cd $R/probe && $JAVA_HOME/bin/javac -cp "$CP" WbProbe.java) || die "javac failed"
t0=$(date +%s)
for d in zookeeper master regionserver; do $H/bin/hbase-daemon.sh start $d; done
for i in $(seq 1 180); do grep -q 'Master has completed initialization' $R/logs/hbase/*master*.log 2>/dev/null && break; sleep 1; done
log "master initialised after $(( $(date +%s) - t0 )) s"
RSPID=$(cat $R/pids/hbase-$USER-regionserver.pid)
for d in zookeeper master regionserver; do p=$(cat $R/pids/hbase-$USER-$d.pid); log "$d pid $p: $(ps -o args= -p $p | tr ' ' '\n' | grep -E '^-Xm|GC$' | tr '\n' ' ')"; done
for i in $(seq 1 60); do echo status | $H/bin/hbase shell -n > $R/cluster/status.out 2>&1; grep -q '1 servers' $R/cluster/status.out && break; sleep 2; done
grep -E 'servers|master' $R/cluster/status.out | head -3
echo "create 'wb','f'" | $H/bin/hbase shell -n > $R/cluster/create.out 2>&1; tail -3 $R/cluster/create.out
for c in "async 2097152" "async 67108864" "async 65536" "sync 2097152" "sync 67108864" "sync 65536" "async-live 2097152"; do
  set -- $c; M=$1; X=$2; O=$R/cluster/$M-$X
  log "=== case $M X=$X"
  st=$(grep State /proc/$RSPID/status); log "RS state before: $st"
  RS=$RSPID
  $JAVA_HOME/bin/java -Xms3g -Xmx3g -XX:+AlwaysPreTouch -XX:+UseParallelGC -XX:MaxDirectMemorySize=3g \
    -XX:NativeMemoryTracking=summary -cp "$CP:$R/probe" WbProbe $M $X $N $RSPID > $O.probe.out 2> $O.probe.err &
  PP=$!
  for i in $(seq 1 1200); do grep -q '^\[.*\] MEASURE' $O.probe.out && break; kill -0 $PP 2>/dev/null || break; sleep 0.1; done
  if grep -q 'MEASURE' $O.probe.out; then
    log "MEASURE seen; RS $(grep State /proc/$RSPID/status)" | tee $O.measure.txt
    $JAVA_HOME/bin/jcmd $PP GC.class_histogram > $O.histo.txt 2>&1
    grep -E ' org\.apache\.hadoop\.hbase\.client\.Put$| org\.apache\.hadoop\.hbase\.KeyValue$' $O.histo.txt | tee -a $O.measure.txt
    head -15 $O.histo.txt >> $O.measure.txt
    echo "probe $(grep VmRSS /proc/$PP/status)" | tee -a $O.measure.txt
    $JAVA_HOME/bin/jcmd $PP VM.native_memory summary > $O.nmt.txt 2>&1
    grep -E 'Total:|Java Heap|Internal|Other' $O.nmt.txt | head -6 >> $O.measure.txt
    log "RS after readings: $(grep State /proc/$RSPID/status)" | tee -a $O.measure.txt
  else
    log "no MEASURE; probe gone"; kill -CONT $RSPID
  fi
  wait $PP; log "probe exit $?"
  kill -CONT $RSPID 2>/dev/null; RS=""
  grep -E 'RESULT|SIGNAL|DONE' $O.probe.out
  sleep 2; log "RS state after: $(grep State /proc/$RSPID/status)"
  kill -0 $RSPID || die "RS died"
  echo "truncate 'wb'" | $H/bin/hbase shell -n > $O.truncate.out 2>&1; tail -2 $O.truncate.out
done
grep -cE 'ABORTING|Session expired|YouAreDeadException' $R/logs/hbase/*regionserver*.log | sed 's/^/RS log abort\/expiry lines: /'
log "cases done"
