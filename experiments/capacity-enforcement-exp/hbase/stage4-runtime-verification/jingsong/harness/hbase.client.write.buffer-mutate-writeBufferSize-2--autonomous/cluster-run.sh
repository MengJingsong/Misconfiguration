#!/bin/bash
# Cluster tier (B3 as amended by A5-A7) for hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous.
# Runs ON the node (pc75), started with setsid; tees a command log; stops every daemon on exit.
# usage: cluster-run.sh <harness-dir> [run ids...]   (default: P1 P8 P64 BIG CTRL U8)
set -uo pipefail
R=/mydata/jingsong-s4-hbase/hbase.client.write.buffer-mutate-writeBufferSize-2-run1
HD=${1:?harness dir}; shift
RUNS=${*:-P1 P8 P64 BIG CTRL U8}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
unset HADOOP_HOME
export RUN=$R/cluster
DIST=$R/hbase
CONF=$RUN/conf
mkdir -p $RUN/{root,wal,tmp,zk,logs,pids,out,client}
LOG=$RUN/out/cluster-run.log
exec > >(tee -a $LOG) 2>&1
ts() { date '+%F %T %Z'; }
log() { echo "[$(ts)] $*"; }
fail() { log "FAIL: $*"; exit 1; }

CLIENT_PID=; SAMPLER_PID=
cleanup() {
  log "cleanup: stopping client/sampler/daemons"
  [ -n "$CLIENT_PID" ] && kill -9 $CLIENT_PID 2>/dev/null
  [ -n "$SAMPLER_PID" ] && kill $SAMPLER_PID 2>/dev/null
  if [ -d "$DIST" ]; then
    timeout 120 $DIST/bin/hbase-daemon.sh --config $CONF stop regionserver
    timeout 120 $DIST/bin/hbase-daemon.sh --config $CONF stop master
    timeout 60 $DIST/bin/hbase-daemon.sh --config $CONF stop zookeeper
  fi
  sleep 3
  for f in $RUN/pids/*.pid; do
    [ -f "$f" ] || continue
    p=$(cat $f); if kill -0 $p 2>/dev/null; then log "leftover pid $p ($f): kill -9"; kill -9 $p; fi
  done
  log "java processes after cleanup:"; ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-200
  log "listening ports after cleanup:"; ss -ltn | grep -E ':(22181|26000|26010|26020|26030)\b' || echo none
  log "=== cluster-run end"
}
trap cleanup EXIT

log "=== cluster-run start host=$(hostname -s) runs=[$RUNS]"
set -x
# ---- A5 setup (only once) ----
if [ ! -x $DIST/bin/hbase ]; then
  cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $DIST || fail "copy dist"
fi
$DIST/bin/hbase version 2>&1 | head -1
if [ ! -f $CONF/hbase-site.xml.filed-done ]; then
  rm -rf $CONF; cp -r $DIST/conf $CONF
  cat >> $CONF/hbase-env.sh <<EOF2
export JAVA_HOME=$JAVA_HOME
export HBASE_HEAPSIZE=2g
export HBASE_LOG_DIR=$RUN/logs
export HBASE_PID_DIR=$RUN/pids
export HBASE_MANAGES_ZK=false
EOF2
  cat > $CONF/hbase-site.xml <<EOF2
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$RUN/root</value></property>
  <property><name>hbase.wal.dir</name><value>file://$RUN/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$RUN/tmp</value></property>
  <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
  <property><name>hbase.zookeeper.property.clientPort</name><value>22181</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$RUN/zk</value></property>
  <property><name>hbase.master.port</name><value>26000</value></property>
  <property><name>hbase.master.info.port</name><value>26010</value></property>
  <property><name>hbase.regionserver.port</name><value>26020</value></property>
  <property><name>hbase.regionserver.info.port</name><value>26030</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
</configuration>
EOF2
  touch $CONF/hbase-site.xml.filed-done
fi
cp $HD/AbmLoad.java $HD/sample.sh $HD/log4j2-client.properties $RUN/client/
md5sum $HD/AbmLoad.java $HD/sample.sh $HD/log4j2-client.properties $HD/cluster-run.sh
grep -c "hbase.client.write.buffer" $CONF/hbase-site.xml   # must be 0 (A1/B3a: not set in the site file)
ss -ltn | grep -E ':(22181|26000|26010|26020|26030)\b' && fail "ports in use"
which hadoop && fail "hadoop on PATH"
set +x

# ---- B3e step 2: daemons ----
log "starting zookeeper, master, regionserver"
for d in zookeeper master regionserver; do $DIST/bin/hbase-daemon.sh --config $CONF start $d; done
ok=0
for i in $(seq 1 60); do
  st=$(echo status | $DIST/bin/hbase --config $CONF shell -n 2>/dev/null | grep -E 'active master')
  echo "$st" | grep -q '1 active master, 0 backup masters, 1 servers' && { ok=1; break; }
  sleep 5
done
log "status: $st"
[ $ok = 1 ] || fail "cluster not up"
log "daemon JVMs:"; ps -eo pid,args | grep -E '[p]roc_(zookeeper|master|regionserver)' | grep -oE '^ *[0-9]+|-Xmx[^ ]+|proc_[a-z]+' | paste - - -
RSPID=$(cat $RUN/pids/hbase-*-regionserver.pid)
$JAVA_HOME/bin/jcmd $RSPID VM.flags 2>&1 | tr ' ' '\n' | grep -E 'MaxHeapSize|UseConcMarkSweepGC|UseG1GC|UseParallelGC'

# ---- B3e step 3: table ----
SH() { echo "$1" | $DIST/bin/hbase --config $CONF shell -n 2>&1 | grep -vE '^(SLF4J|$)'; }
if ! SH "exists 'abm'" | grep -q 'does exist'; then
  SH "create 'abm', {NAME => 'f'}, {SPLIT_ENABLED => false}"
fi
SH "describe 'abm'" | grep -E "SPLIT_ENABLED|abm"
SH "list_regions 'abm'" | tail -5

# ---- compile client ----
CP="$($DIST/bin/hbase --config $CONF classpath)"
# A11 (D2): `hbase classpath` leaves out the log4j jars (bin/hbase:313-319); bin/hbase prepends them for every command it runs
# (bin/hbase:873-877). Do the same for the client, or SLF4J falls back to NOP and the TRACE count (B3d item 3) is lost.
for f in $DIST/lib/client-facing-thirdparty/log4j*.jar; do CP="$f:$CP"; done
echo "$CP" | tr ':' '\n' | grep -E 'log4j|shaded-client'
$JAVA_HOME/bin/javac -cp "$CP" -d $RUN/client $RUN/client/AbmLoad.java || fail "javac"

args_for() {
  case $1 in
    P1)  echo "1048576 1073741824 1000 1 16777216 0" ;;
    P8)  echo "8388608 1073741824 1000 1 16777216 0" ;;
    P64) echo "67108864 1073741824 1000 1 16777216 0" ;;
    BIG) echo "8388608 536870912 1000 25000 16777216 0" ;;
    CTRL) echo "1073741824 1073741824 1000 1 16777216 134217728" ;;
    U8)  echo "8388608 2147483648 1000 1 0 0" ;;
    P1r8|P8r8|P64r8) echo "$(args_for ${1%r8} | awk '{$5=8388608; print}')" ;;   # A9 re-run at 8 MiB/s
    *) fail "unknown run $1" ;;
  esac
}
JMXQ='http://localhost:26030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'
# A11: instrument check before the first run (known answer: the bean parses and has the four attributes)
curl -s "$JMXQ" | python3 -I -c 'import sys,json;b=json.load(sys.stdin)["beans"][0];print("JMXCHECK",b["RequestSize_max"],b["RequestSize_num_ops"],b["receivedBytes"],b["ProcessCallTime_max"],b["QueueCallTime_max"])' || fail "JMX instrument check"
for id in $RUNS; do
  A=$(args_for $id); TO=600; [ $id = U8 ] && TO=900
  log "---- run $id: AbmLoad abm $A (timeout ${TO}s)"
  rm -f $RUN/out/$id.*
  curl -s "$JMXQ" > $RUN/out/$id.jmx-before.json; sleep 10      # B3e step 4: clear the histogram window
  RSLOG=$(ls $RUN/logs/hbase-*-regionserver-*.log); RSL0=$(wc -l < $RSLOG)
  $JAVA_HOME/bin/java -Xmx1g -Dabm.log=$RUN/out/$id.client.log \
    -Dlog4j2.configurationFile=$RUN/client/log4j2-client.properties \
    -cp "$RUN/client:$CP" AbmLoad abm $A > $RUN/out/$id.stdout 2> $RUN/out/$id.stderr &
  CLIENT_PID=$!
  bash $RUN/client/sample.sh $CLIENT_PID $id & SAMPLER_PID=$!
  t0=$(date +%s); rc=
  while kill -0 $CLIENT_PID 2>/dev/null; do
    if [ $(( $(date +%s) - t0 )) -gt $TO ]; then
      log "run $id TIMEOUT: jstack then kill"; $JAVA_HOME/bin/jstack $CLIENT_PID > $RUN/out/$id.jstack 2>&1
      kill -9 $CLIENT_PID; rc=timeout; break
    fi
    sleep 2
  done
  wait $CLIENT_PID; rc=${rc:-$?}; CLIENT_PID=
  wait $SAMPLER_PID; SAMPLER_PID=
  log "run $id client exit=$rc elapsed=$(( $(date +%s) - t0 ))s"
  grep -E '^(CONFIG|DONE)' $RUN/out/$id.stdout
  grep -iE 'OutOfMemory|Exception' $RUN/out/$id.stderr | head -5
  [ -s $RUN/out/$id.client.log ] || log "WARN: client log $id.client.log missing or empty"
  log "trace count: $(grep -c 'Flushing because write buffer size' $RUN/out/$id.client.log 2>/dev/null)"
  tail -n +$((RSL0+1)) $RSLOG > $RUN/out/$id.rs.log
  log "RS log during run: lines=$(wc -l < $RUN/out/$id.rs.log) RegionTooBusy=$(grep -c RegionTooBusy $RUN/out/$id.rs.log) CallQueueTooBig=$(grep -c CallQueueTooBig $RUN/out/$id.rs.log) responseTooSlow=$(grep -c responseTooSlow $RUN/out/$id.rs.log) LargeBatch=$(grep -c 'Large batch operation' $RUN/out/$id.rs.log)"
  log "samples: puts=$(wc -l < $RUN/out/$id.puts) jmx=$(wc -l < $RUN/out/$id.jmx)"
  SH "truncate 'abm'" | tail -2
  df -h $RUN | tail -1; du -sh $RUN/root $RUN/wal
done
log "all runs done"
