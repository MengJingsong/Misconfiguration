#!/usr/bin/env bash
# Cluster tier (B3 as amended A7-A10) on pc75: pseudo-distributed HBase (HQuorumPeer, HMaster, HRegionServer as
# separate JVMs, rootdir on local FS), client MuxCap. On the node:
#   setsid -f bash $B/harness/cluster-run.sh > $B/logs/cluster-run.nohup 2>&1 < /dev/null
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64; export PATH=$JAVA_HOME/bin:/usr/local/bin:/usr/bin:/bin; unset HADOOP_HOME
B=/mydata/jingsong-s4-hbase/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize-run1
RUN=$B/cluster; HB=$B/hbase; O=$RUN/out
mkdir -p $O $RUN/logs $RUN/pids $RUN/tmp $RUN/client
exec > >(tee -a $O/cluster-run.log) 2>&1
export HBASE_CONF_DIR=$RUN/conf HBASE_LOG_DIR=$RUN/logs HBASE_PID_DIR=$RUN/pids HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=1G HBASE_REGIONSERVER_OPTS="-Xmx2g"
JCMD=$JAVA_HOME/bin/jcmd
PORTS='2181|16000|16010|16020|16030'
N=100000; S=10240
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
die() { log "FATAL: $*"; exit 1; }
CPID=""; RS=""
rj() { ps -eo pid,args | awk -v r="$B/" '$2 ~ /java$/ && index($0, r) {print $1}'; }
cleanup() {
  log "teardown"
  [ -n "$RS" ] && kill -CONT $RS 2>/dev/null
  [ -n "$CPID" ] && kill -0 $CPID 2>/dev/null && { log "killing client $CPID"; kill -9 $CPID; }
  timeout 120 $HB/bin/hbase master stop --shutDownCluster > $O/stop-master.out 2>&1
  for i in $(seq 1 60); do [ -z "$(ps -eo args | grep -E '[H]RegionServer|[H]Master' | grep -F "$B/")" ] && break; sleep 2; done
  timeout 60 $HB/bin/hbase-daemon.sh stop zookeeper > $O/stop-zk.out 2>&1
  for i in $(seq 1 60); do [ -z "$(rj)" ] && break; sleep 1; done
  for p in $(rj); do log "killing leftover $p: $(ps -o args= -p $p | cut -c1-200)"; kill $p; sleep 10; kill -9 $p 2>/dev/null; done
  log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
  log "ports left: [$(ss -ltn | grep -E ":($PORTS)\b" | tr '\n' ' ')]"
}
trap cleanup EXIT
waitline() {  # file pattern timeout_s
  local i; for i in $(seq 1 $(( $3 * 10 ))); do grep -q "$2" $1 && return 0; [ -n "$CPID" ] && ! kill -0 $CPID 2>/dev/null && return 1; sleep 0.1; done; return 1; }
census() {  # pid file label
  { echo "== $3 $(date '+%T.%N')"; $JCMD $1 GC.class_histogram > $2.full 2>&1
    grep -E ' org\.apache\.hadoop\.hbase\.client\.Put$| org\.apache\.hadoop\.hbase\.KeyValue$| org\.apache\.hadoop\.hbase\.client\.HTableMultiplexer\$PutStatus$| java\.util\.concurrent\.LinkedBlockingQueue\$Node$| \[B$|^Total' $2.full
    $JCMD $1 GC.heap_info 2>&1 | tail -n +2; } > $2
  cat $2; }
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none); java: $(java -version 2>&1 | head -1)"
df -h /mydata | tail -1; free -g | head -2
log "java before: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
ss -ltn | grep -E ":($PORTS)\b" && die "default HBase ports busy"
[ -d $HB ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $HB
rm -rf $RUN/conf; cp -r $HB/conf $RUN/conf
sed -i "s#<value>./tmp</value>#<value>$RUN/tmp</value>#" $RUN/conf/hbase-site.xml
python3 - "$RUN/conf/hbase-site.xml" <<'PY'
import sys,re; p=sys.argv[1]; s=open(p).read()
s=re.sub(r'(<name>hbase.cluster.distributed</name>\s*<value>)false(</value>)', r'\1true\2', s); open(p,'w').write(s)
PY
grep -A1 '<name>' $RUN/conf/hbase-site.xml | grep -v '^--'
$HB/bin/hbase version 2>&1 | head -1
md5sum $B/harness/*
cp $B/harness/MuxCap.java $B/harness/log4j2-client.properties $RUN/client/
CP="$($HB/bin/hbase classpath)"
(cd $RUN/client && javac -cp "$CP" -d . MuxCap.java) || die "javac failed"
L4J=$(ls $HB/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')
CCP="$RUN/client:$L4J$CP"
t0=$(date +%s)
for d in zookeeper master regionserver; do $HB/bin/hbase-daemon.sh start $d; sleep 2; done
for i in $(seq 1 90); do echo status | $HB/bin/hbase shell -n > $O/status.out 2>&1; grep -q '1 active master.* 1 servers' $O/status.out && break; sleep 2; done
grep -q ' 1 servers' $O/status.out || die "HBase not up"
log "HBase up after $(( $(date +%s) - t0 )) s: $(grep servers $O/status.out | head -1)"
for d in zookeeper master regionserver; do p=$(cat $RUN/pids/hbase-$USER-$d.pid); log "$d pid $p: $(ps -o args= -p $p | tr ' ' '\n' | grep -E '^-Xm|GC$' | tr '\n' ' ')"; done
RS=$(cat $RUN/pids/hbase-$USER-regionserver.pid)
echo "create 'muxcap', 'f'" | $HB/bin/hbase shell -n > $O/create.out 2>&1; tail -3 $O/create.out
echo "list_regions 'muxcap'" | $HB/bin/hbase shell -n 2>&1 | tail -4

startclient() {  # name args...
  local F=$O/$1.out; shift
  rm -f $RUN/b.go $RUN/m.go $RUN/stopped
  java -Xmx3g -XX:+UseG1GC -XX:NativeMemoryTracking=summary -XX:+ExitOnOutOfMemoryError \
    -Dlog4j2.configurationFile=$RUN/client/log4j2-client.properties -cp "$CCP" \
    org.apache.hadoop.hbase.client.MuxCap "$@" > $F 2>&1 &
  CPID=$!
}
runA() {
  local C=$1 F=$O/A-$1
  log "=== Phase A C=$C"
  startclient A-$C $C $N $S 600000 $N $RUN false
  waitline $F.out '^BASELINE' 120 || { log "no BASELINE"; cat $F.out; return; }
  grep -E '^(JVM|START|BASELINE)' $F.out
  census $CPID $F-hist0.txt BASELINE; touch $RUN/b.go
  waitline $F.out '^MEASURE' 300 || { log "no MEASURE"; tail -20 $F.out; return; }
  grep '^MEASURE' $F.out
  census $CPID $F-hist1.txt MEASURE; touch $RUN/m.go
  waitline $F.out '^DONE' 120 || log "no DONE"
  grep -E '^(END|DONE)' $F.out
  wait $CPID; log "client exit $?"; CPID=""
  grep -E 'Exception|OutOfMemory|ERROR' $F.out | head -5
}
runB() {
  local C=$1 F=$O/B-$1 W=$(( $1 < 10000 ? $1 : 10000 ))
  log "=== Phase B C=$C W=$W"
  startclient B-$C $C $N $S 100 $W $RUN true
  waitline $F.out '^READY-TO-STOP' 120 || { log "no READY"; cat $F.out; return; }
  grep -E '^(JVM|START|WARM|READY)' $F.out
  kill -STOP $RS; local ts=$(date +%s.%N); echo $ts > $RUN/stopped
  log "RS $RS stopped at $ts, state $(ps -o stat= -p $RS)"
  waitline $F.out '^BASELINE' 60 || { log "no BASELINE"; kill -CONT $RS; return; }
  grep '^BASELINE' $F.out
  census $CPID $F-hist0.txt BASELINE; $JCMD $CPID VM.native_memory summary > $F-nmt0.txt 2>&1; touch $RUN/b.go
  waitline $F.out '^MEASURE' 60 || { log "no MEASURE"; kill -CONT $RS; tail -20 $F.out; return; }
  grep -E '^(WAVE1|MEASURE)' $F.out
  census $CPID $F-hist1.txt MEASURE; $JCMD $CPID VM.native_memory summary > $F-nmt1.txt 2>&1
  log "RS state before CONT: $(ps -o stat= -p $RS)"
  kill -CONT $RS; local tc=$(date +%s.%N)
  log "RS continued at $tc; stopped for $(python3 -c "print('%.2f'%($tc-$ts))") s (A9 limit 30 s)"
  touch $RUN/m.go
  waitline $F.out '^DONE' 150 || log "no DONE"
  grep -E '^(AFTER|DONE)' $F.out
  wait $CPID; log "client exit $?"; CPID=""
  grep -E 'Exception|OutOfMemory|ERROR' $F.out | head -5
  if [ $C -lt $N ]; then echo "count 'muxcap', INTERVAL => 1000000" | $HB/bin/hbase shell -n > $F.count.out 2>&1; grep -E 'row\(s\)' $F.count.out; fi
  echo "truncate 'muxcap'" | $HB/bin/hbase shell -n > $F.truncate.out 2>&1; tail -2 $F.truncate.out
}
for C in 1000 10000 50000 1000000; do runA $C; done
for C in 1000 10000 1000000; do runB $C; done
echo "list_regions 'muxcap'" | $HB/bin/hbase shell -n 2>&1 | tail -4
ML=$(ls $RUN/logs/hbase-*-master-*.log | head -1); RL=$(ls $RUN/logs/hbase-*-regionserver-*.log | head -1)
for p in 'Large batch' 'callTooBig\|RequestTooBig\|too big' ERROR 'Session expired\|SessionExpired'; do echo "RS log '$p': $(grep -c "$p" $RL); master log: $(grep -c "$p" $ML)"; done
log "cluster runs done"
