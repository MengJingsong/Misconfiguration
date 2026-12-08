#!/usr/bin/env bash
# Cluster tier (B3 as amended A7-A13) on pc75. Usage on the node: setsid -f bash cluster-run.sh > $R/logs/cluster-run.out 2>&1
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize-run1
H=$R/hbase
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs/hbase HBASE_PID_DIR=$R/pids HBASE_MANAGES_ZK=true
export HBASE_MASTER_OPTS="-Xmx1g" HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g" HBASE_ZOOKEEPER_OPTS="-Xmx256m"
K=20000; S=16384; P=50
C=$R/cluster
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
die() { log "FATAL: $*"; exit 1; }
RSPID=""
JMXPID=""
cleanup() {
  [ -n "$RSPID" ] && kill -CONT "$RSPID" 2>/dev/null
  [ -n "$JMXPID" ] && kill "$JMXPID" 2>/dev/null
  log "teardown"
  pk=$(ps -eo pid,args | awk '/[W]qProbe/{print $1}'); [ -n "$pk" ] && { log "killing probe $pk"; kill $pk; sleep 2; kill -9 $pk 2>/dev/null; }
  if [ -f $R/pids/hbase-$USER-master.pid ]; then timeout 120 $H/bin/hbase master stop --shutDownCluster > $C/stop-master.out 2>&1; fi
  for i in $(seq 1 90); do
    m=$(cat $R/pids/hbase-$USER-master.pid 2>/dev/null); r=$(cat $R/pids/hbase-$USER-regionserver.pid 2>/dev/null)
    { [ -n "$m" ] && kill -0 $m 2>/dev/null; } || { [ -n "$r" ] && kill -0 $r 2>/dev/null; } || break; sleep 1; done
  $H/bin/hbase-daemon.sh stop zookeeper
  sleep 3
  for d in master regionserver zookeeper; do p=$(cat $R/pids/hbase-$USER-$d.pid 2>/dev/null); [ -n "$p" ] && kill -0 $p 2>/dev/null && { log "killing leftover $d $p"; kill $p; sleep 5; kill -9 $p 2>/dev/null; }; done
  for p in $SAVEDPIDS; do kill -0 $p 2>/dev/null && { log "pid $p still alive, killing"; kill $p; sleep 3; kill -9 $p 2>/dev/null; }; done
  log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
  log "ports left: [$(ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b' | tr '\n' ' ')]"
}
SAVEDPIDS=""
trap cleanup EXIT
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none)"
ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b' && die "ports busy"
[ -d $H ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $H
rm -rf $R/conf; cp -r $H/conf $R/conf
python3 - "$R" <<'PY'
import sys
R=sys.argv[1]; p=R+'/conf/hbase-site.xml'; s=open(p).read()
props={'hbase.cluster.distributed':'true','hbase.tmp.dir':R+'/tmp','hbase.rootdir':'file://'+R+'/hbase-root',
 'hbase.zookeeper.property.dataDir':R+'/zk','hbase.unsafe.stream.capability.enforce':'false',
 'hbase.regionserver.handler.count':'4','hbase.ipc.server.max.callqueue.length':'100000'}
import re
body=''.join('  <property>\n    <name>%s</name>\n    <value>%s</value>\n  </property>\n'%(k,v) for k,v in props.items())
s=re.sub(r'<configuration>.*</configuration>', '<configuration>\n'+body+'</configuration>', s, flags=re.S)
open(p,'w').write(s)
PY
grep -A1 '<name>' $R/conf/hbase-site.xml | grep -v '^--'
mkdir -p $R/logs/hbase $R/pids $R/probe $C
$H/bin/hbase version 2>&1 | head -1
cp $R/harness/WqProbe.java $R/harness/log4j2-client.properties $R/probe/; md5sum $R/harness/*
CP="$($H/bin/hbase classpath)"
for f in $H/lib/client-facing-thirdparty/log4j*.jar; do CP="$f:$CP"; done
echo "$CP" | tr ':' '\n' | grep -E 'log4j' 
(cd $R/probe && $JAVA_HOME/bin/javac -cp "$CP" WqProbe.java) || die "javac failed"
t0=$(date +%s)
for d in zookeeper master regionserver; do $H/bin/hbase-daemon.sh start $d; done
for i in $(seq 1 180); do grep -q 'Master has completed initialization' $R/logs/hbase/*master*.log 2>/dev/null && break; sleep 1; done
log "master initialised after $(( $(date +%s) - t0 )) s"
RS0=$(cat $R/pids/hbase-$USER-regionserver.pid)
for d in zookeeper master regionserver; do p=$(cat $R/pids/hbase-$USER-$d.pid); SAVEDPIDS="$SAVEDPIDS $p"; log "$d pid $p: $(ps -o args= -p $p | tr ' ' '\n' | grep -E '^-Xm|GC$' | tr '\n' ' ')"; done
for i in $(seq 1 60); do echo status | $H/bin/hbase shell -n > $C/status.out 2>&1; grep -q '1 active master.*1 servers\|1 servers' $C/status.out && break; sleep 2; done
grep -E 'servers|master' $C/status.out | head -3
printf "create 'wq', {NAME=>'f', COMPRESSION=>'NONE'}, {SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}\ndescribe 'wq'\n" | $H/bin/hbase shell -n > $C/create.out 2>&1
grep -iE 'SPLIT_POLICY|COMPRESSION|Created table' $C/create.out | head -4
grep -q DisabledRegionSplitPolicy $C/create.out || die "table not created with split policy"
# run list (A14: two repetitions of burst and stall, control, pre), shuffled with a fixed seed
RUNS=""
for rep in 1 2; do for q in 16 1000 100000; do RUNS="$RUNS burst:$q:$rep stall:$q:$rep"; done; done
RUNS="$RUNS control:1000:1 pre:1000:1 pre:10000000:1"
RUNS=$(echo $RUNS | tr ' ' '\n' | shuf --random-source=<(yes 20261208))
log "order: $(echo $RUNS | tr '\n' ' ')"
for run in $RUNS; do
  IFS=: read -r M QV REP <<< "$run"
  NAME=$M-Q$QV-r$REP
  O=$C/$NAME
  pm=$M; extra=""
  if [ $M = control ]; then pm=burst; extra="-Dhbase.client.perserver.requests.threshold=64"; fi
  log "=== run $NAME (mode $pm, Q=$QV $extra)"
  RS=$(cat $R/pids/hbase-$USER-regionserver.pid); [ "$RS" = "$RS0" ] || die "RS pid changed"
  log "RS state before: $(grep State /proc/$RS/status)"
  # RS /jmx IPC poll every 1 s during the run (context only)
  ( while true; do echo "$(date -u '+%T') $(curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC' | python3 -c 'import sys,json
try:
  b=json.load(sys.stdin)["beans"][0]; print("queueSize=%s numCallsInGeneralQueue=%s numActiveHandler=%s"%(b.get("queueSize"),b.get("numCallsInGeneralQueue"),b.get("numActiveHandler")))
except Exception as e: print("jmx-unavailable")')"; sleep 1; done > $O.jmx.txt 2>&1 ) &
  JMXPID=$!
  [ $M = stall ] && RSPID=$RS
  $JAVA_HOME/bin/java -cp "$CP:$R/probe" -XX:+UseG1GC -Xms2g -Xmx2g \
    -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:$O.gc.log \
    -Dlog4j2.configurationFile=$R/probe/log4j2-client.properties \
    -Dhbase.rpc.client.impl=org.apache.hadoop.hbase.ipc.BlockingRpcClient \
    -Dhbase.ipc.client.specificThreadForWriting=true \
    -Dhbase.rpc.timeout=600000 -Dhbase.client.operation.timeout=1200000 \
    -Dhbase.client.start.log.errors.counter=0 \
    -Dhbase.ipc.client.write.queueSize=$QV $extra \
    WqProbe $K $S $pm $P $RS > $O.out 2>&1
  log "probe exit $?"
  kill $JMXPID 2>/dev/null; wait $JMXPID 2>/dev/null; JMXPID=""
  kill -CONT $RS 2>/dev/null; RSPID=""
  sleep 1
  log "RS state after: $(grep State /proc/$RS/status)"
  kill -0 $RS || die "RS died"
  grep -E 'ENV conf|WARMUP|BASELINE|WRITERS n=|STALLSUM|LIVE|ISSUED|DONE|SIGNAL' $O.out | cut -c1-600
  echo "  rejectEvents(distinct call ids 'to the write queue')=$(grep -o "Can't add Call\[id=[0-9]*" $O.out | sort -u | wc -l) lines=$(grep -c 'to the write queue' $O.out) FAIL=$(grep -c ' FAIL ' $O.out) FAIL_STBE=$(grep ' FAIL ' $O.out | grep -c ServerTooBusyException) FAIL_wq=$(grep ' FAIL ' $O.out | grep -c 'to the write queue')"
  echo "  peakSample=$(grep -o 'SAMPLE outstanding=[0-9]*' $O.out | cut -d= -f2 | sort -n | tail -1) jmxMaxQueueSize=$(grep -o 'queueSize=[0-9]*' $O.jmx.txt | cut -d= -f2 | sort -n | tail -1)"
  echo "truncate 'wq'" | $H/bin/hbase shell -n > $O.truncate.out 2>&1; tail -2 $O.truncate.out
done
grep -cE 'ABORTING|Session expired|YouAreDeadException' $R/logs/hbase/*regionserver*.log | sed 's/^/RS log abort\/expiry lines: /'
log "runs done"
