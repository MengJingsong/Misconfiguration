#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A11), standalone HBase on pc75. Usage on the node:
#   setsid -f bash $R/harness/cluster-run.sh > $R/logs/cluster-run.log 2>&1 < /dev/null
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
J=$JAVA_HOME/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.client.write.buffer-doFlush-writeBufferSize-run1
H=$R/hbase
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs/hbase HBASE_PID_DIR=$R/pids HBASE_HEAPSIZE=2G HBASE_MANAGES_ZK=true
O=$R/cluster
PORTS=':(2181|16000|16010|16020|16030)\b'
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
die() { log "FATAL: $*"; exit 1; }
PP=""
cleanup() {
  log "teardown"
  [ -n "$PP" ] && kill -0 $PP 2>/dev/null && { log "killing probe $PP"; kill $PP; sleep 2; kill -9 $PP 2>/dev/null; }
  if [ -f $R/pids/hbase-$USER-master.pid ]; then timeout 180 $H/bin/stop-hbase.sh > $R/logs/stop-hbase.out 2>&1; log "stop-hbase exit $?"; fi
  for i in $(seq 1 60); do p=$(cat $R/pids/hbase-$USER-master.pid 2>/dev/null); { [ -n "$p" ] && kill -0 $p 2>/dev/null; } || break; sleep 1; done
  p=$(cat $R/pids/hbase-$USER-master.pid 2>/dev/null); [ -n "$p" ] && kill -0 $p 2>/dev/null && { log "killing leftover master $p"; kill $p; sleep 5; kill -9 $p 2>/dev/null; }
  log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
  log "ports left: [$(ss -ltn | grep -E "$PORTS" | tr '\n' ' ')]"
}
trap cleanup EXIT
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none)"
ss -ltn | grep -E "$PORTS" && die "ports busy"
[ -x $H/bin/hbase ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $H
rm -rf $R/conf $R/hbasedata $R/wal $R/tmp $R/zk $R/pids $R/logs/hbase
cp -r $H/conf $R/conf
cat > $R/conf/hbase-site.xml <<XML
<configuration>
  <property><name>hbase.cluster.distributed</name><value>false</value></property>
  <property><name>hbase.rootdir</name><value>file://$R/hbase-root</value></property>
  <property><name>hbase.wal.dir</name><value>file://$R/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$R/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$R/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
</configuration>
XML
cat $R/conf/hbase-site.xml
mkdir -p $R/logs/hbase $R/pids $R/probe $O
$H/bin/hbase version 2>&1 | head -1
$J/java -version 2>&1 | head -1
cp $R/harness/WriteBufferProbe.java $R/probe/; md5sum $R/harness/WriteBufferProbe.java
CP="$($H/bin/hbase classpath)"
(cd $R/probe && $J/javac -cp "$CP" -d $R/probe WriteBufferProbe.java) || die "javac failed"
t0=$(date +%s)
$H/bin/start-hbase.sh
for i in $(seq 1 180); do grep -q 'Master has completed initialization' $R/logs/hbase/*master*.log 2>/dev/null && break; sleep 1; done
log "master initialised after $(( $(date +%s) - t0 )) s"
MP=$(cat $R/pids/hbase-$USER-master.pid); log "HMaster pid $MP: $(ps -o args= -p $MP | tr ' ' '\n' | grep -E '^-Xm|GC$' | tr '\n' ' ')"
for i in $(seq 1 60); do echo status | $H/bin/hbase shell -n > $O/status.out 2>&1; grep -q '1 servers' $O/status.out && break; sleep 2; done
grep -E 'servers' $O/status.out | head -2
$J/jps -l | grep -v Jps
for c in "C0 -" "C1 16777216" "C2 67108864" "C3 268435456" "C4 1073741824"; do
  set -- $c; RUN=$1; L=$2
  log "=== run $RUN L=$L"
  printf "disable 'wbcap'\ndrop 'wbcap'\n" | $H/bin/hbase shell -n > $O/$RUN.drop.out 2>&1
  echo "create 'wbcap', {NAME => 'f'}, {SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}" | $H/bin/hbase shell -n > $O/$RUN.create.out 2>&1
  echo "describe 'wbcap'" | $H/bin/hbase shell -n > $O/$RUN.describe.out 2>&1
  grep -o "SPLIT_POLICY => '[^']*'" $O/$RUN.describe.out || log "WARNING: split policy not shown"
  DOPT=(); [ "$L" != "-" ] && DOPT=(-D hbase.client.write.buffer=$L)
  : > $O/histo-$RUN.log
  $J/java -Xms3g -Xmx3g -XX:+UseParallelGC -cp "$R/probe:$CP" org.apache.hadoop.hbase.client.WriteBufferProbe \
    "${DOPT[@]}" 536870912 33554432 8 > $O/probe-$RUN.log 2> $O/probe-$RUN.err &
  PP=$!
  done_k=0
  while kill -0 $PP 2>/dev/null; do
    k=$(grep -c '^PAUSE' $O/probe-$RUN.log)
    while [ $done_k -lt $k ]; do
      done_k=$((done_k+1))
      line=$(grep '^PAUSE' $O/probe-$RUN.log | sed -n "${done_k}p"); pid=${line##*pid=}
      $J/jcmd $pid GC.class_histogram > $O/histo-$RUN-k$done_k.txt 2>&1
      grep -E ' org\.apache\.hadoop\.hbase\.client\.Put$| org\.apache\.hadoop\.hbase\.KeyValue$' $O/histo-$RUN-k$done_k.txt \
        | sed "s/^/HISTO k=$done_k /" >> $O/histo-$RUN.log
      head -8 $O/histo-$RUN-k$done_k.txt | tail -5 | sed "s/^/TOP k=$done_k /" >> $O/histo-$RUN.log
    done
    sleep 0.2
  done
  wait $PP; rc=$?; PP=""
  log "probe exit $rc"
  grep -E '^(START|JVM|BASE|END|DONE)' $O/probe-$RUN.log; grep -c '^CP' $O/probe-$RUN.log | sed 's/^/CP lines: /'
  grep -v SLF4J $O/probe-$RUN.err | head -20
  echo "count 'wbcap', INTERVAL => 100000, CACHE => 1000" | $H/bin/hbase shell -n > $O/$RUN.count.out 2>&1
  grep -E 'row\(s\)|^[0-9]+$' $O/$RUN.count.out | tail -2
  echo "list_regions 'wbcap'" | $H/bin/hbase shell -n > $O/$RUN.regions.out 2>&1
  grep -E 'rows|row\(s\)' $O/$RUN.regions.out | tail -1
done
grep -ciE 'split.*wbcap|wbcap.*split' $R/logs/hbase/*master*.log | sed 's/^/master log split lines mentioning wbcap: /'
grep -cE 'ERROR' $R/logs/hbase/*master*.log | sed 's/^/master log ERROR lines: /'
log "runs done"
