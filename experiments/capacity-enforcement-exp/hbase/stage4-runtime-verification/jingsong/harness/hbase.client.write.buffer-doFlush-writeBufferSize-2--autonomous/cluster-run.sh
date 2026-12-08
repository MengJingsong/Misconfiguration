#!/usr/bin/env bash
# Cluster tier (B3 as amended A4-A8) on pc99, HBase standalone. Usage on the node:
#   setsid -f bash cluster-run.sh > $R/cluster-run.nohup 2>&1 < /dev/null
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME
B=/mydata/jingsong-s4-hbase/hbase.client.write.buffer-doFlush-writeBufferSize-2-run1
RUN=$B/cluster; HB=$RUN/hbase; O=$RUN/out
mkdir -p $O
exec > >(tee -a $O/cluster-run.log) 2>&1
export HBASE_CONF_DIR=$RUN/conf HBASE_LOG_DIR=$RUN/logs HBASE_PID_DIR=$RUN/pids HBASE_HEAPSIZE=2G HBASE_MANAGES_ZK=true
JCMD=$JAVA_HOME/bin/jcmd; JSTAT=$JAVA_HOME/bin/jstat
PORTS='2181|16000|16010|16020|16030'
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
die() { log "FATAL: $*"; exit 1; }
CPID=""
cleanup() {
  log "teardown"
  [ -n "$CPID" ] && kill -0 $CPID 2>/dev/null && { log "killing client $CPID"; kill -9 $CPID; }
  if [ -x $HB/bin/stop-hbase.sh ]; then timeout 120 $HB/bin/stop-hbase.sh > $O/stop-hbase.out 2>&1; fi
  # defect 1 fix (2026-12-08): wait for the JVM itself (the pid file goes before the JVM exits), by its run-folder args
  rj() { ps -eo pid,args | awk -v r="$RUN/" '$2 ~ /java$/ && index($0, r) {print $1}'; }
  for i in $(seq 1 120); do [ -z "$(rj)" ] && break; sleep 1; done
  for p in $(rj); do log "killing leftover $p"; kill $p; sleep 10; kill -9 $p 2>/dev/null; done
  log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
  log "ports left: [$(ss -ltn | grep -E ":($PORTS)\b" | tr '\n' ' ')]"
}
trap cleanup EXIT
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none); java: $(java -version 2>&1 | head -1)"
df -h /mydata | tail -1; free -g | head -2
log "java before: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
ss -ltn | grep -E ":($PORTS)\b" && die "default HBase ports busy (B3a rule would need the alternate ports; not scripted)"
[ -d $HB ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $HB
rm -rf $RUN/conf; cp -r $HB/conf $RUN/conf
python3 - "$RUN" <<'PY'
import sys; run=sys.argv[1]; p=run+'/conf/hbase-site.xml'; s=open(p).read()
s=s.replace('<value>./tmp</value>','<value>%s/tmp</value>'%run)
add=''.join('  <property>\n    <name>%s</name>\n    <value>%s</value>\n  </property>\n'%kv for kv in
  [('hbase.rootdir','file://%s/hbase-root'%run),('hbase.zookeeper.property.dataDir','%s/zk'%run)])
s=s.replace('</configuration>',add+'</configuration>'); open(p,'w').write(s)
PY
grep -A1 '<name>' $RUN/conf/hbase-site.xml | grep -v '^--'
grep -cE 'write.buffer|maxmutations|periodicflush' $RUN/conf/hbase-site.xml | sed 's/^/client-conf write-buffer keys: /'
mkdir -p $RUN/logs $RUN/pids $RUN/tmp $RUN/zk $RUN/hbase-root $RUN/client
$HB/bin/hbase version 2>&1 | head -1
md5sum $B/harness/*
cp $B/harness/BmCap.java $B/harness/log4j2-client.properties $RUN/client/
CP="$($HB/bin/hbase classpath)"
echo "$CP" | tr ':' '\n' | grep -c hadoop-common | sed 's/^/hadoop-common entries in hbase classpath: /'
(cd $RUN/client && javac -cp "$CP" BmCap.java) || die "javac failed"
L4J=$(ls $HB/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')
CCP="$L4J$CP:$RUN/client"
t0=$(date +%s)
$HB/bin/start-hbase.sh
for i in $(seq 1 90); do echo status | $HB/bin/hbase shell -n > $O/status.out 2>&1; grep -q '1 servers' $O/status.out && break; sleep 2; done
grep -q '1 servers' $O/status.out || die "HBase not up"
log "HBase up after $(( $(date +%s) - t0 )) s: $(grep servers $O/status.out | head -1)"
MP=$(cat $RUN/pids/hbase-$USER-master.pid); log "standalone pid $MP: $(ps -o args= -p $MP | tr ' ' '\n' | grep -E '^-Xm|GC$' | tr '\n' ' ')"
echo "create 'bmcap','f'" | $HB/bin/hbase shell -n > $O/create.out 2>&1; tail -3 $O/create.out
echo "list_regions 'bmcap'" | $HB/bin/hbase shell -n 2>&1 | tail -4

hist() { $JCMD $1 GC.class_histogram 2>&1 | grep -E ' org\.apache\.hadoop\.hbase\.client\.Put$| org\.apache\.hadoop\.hbase\.KeyValue$| \[B$|^Total'; }
runH() {  # Series H
  local W=$1 F=$O/client-H-$1
  log "=== Series H W=$W"
  java -Xms1g -Xmx1g -XX:+ExitOnOutOfMemoryError -Xloggc:$F.gc -XX:+PrintGCDetails -XX:+PrintGCTimeStamps \
    -Dlog4j2.configurationFile=$RUN/client/log4j2-client.properties -cp "$CCP" \
    BmCap -D hbase.client.write.buffer=$W bmcap 6000 65536 1 10 60 > $F.out 2>&1 &
  CPID=$!; local tstart=$(date +%s)
  for i in $(seq 1 600); do grep -q '^READY' $F.out && break; kill -0 $CPID 2>/dev/null || break; sleep 0.1; done
  grep '^READY' $F.out || { log "no READY"; cat $F.out; }
  sleep 4; { echo "BASELINE $(date +%T.%N)"; hist $CPID; } > $O/base-H-$W.txt; cat $O/base-H-$W.txt
  : > $O/hist-H-$W.txt
  while kill -0 $CPID 2>/dev/null && ! grep -q '^WRITTEN' $F.out; do
    [ $(( $(date +%s) - tstart )) -gt 600 ] && { log "timeout"; kill -9 $CPID; break; }
    { echo "SAMPLE $(date +%T.%N)"; hist $CPID; } >> $O/hist-H-$W.txt; sleep 0.5
  done
  grep '^WRITTEN' $F.out
  if kill -0 $CPID 2>/dev/null; then
    $JCMD $CPID GC.run > /dev/null 2>&1; sleep 1; $JCMD $CPID GC.run > /dev/null 2>&1; sleep 1
    # defect 2 fix (2026-12-08): keep the full at-rest histogram, so its Total line is recorded
    { echo "REST $(date +%T.%N)"; $JCMD $CPID GC.class_histogram 2>&1; } > $O/rest-H-$W.txt
    $JSTAT -gc $CPID 1000 5 >> $O/rest-H-$W.txt 2>&1
    grep -E 'REST| org\.apache\.hadoop\.hbase\.client\.Put$| org\.apache\.hadoop\.hbase\.KeyValue$|^Total' $O/rest-H-$W.txt
  fi
  echo "samples: $(grep -c SAMPLE $O/hist-H-$W.txt); max Put in samples: $(awk '$4=="org.apache.hadoop.hbase.client.Put"{if($2>m)m=$2} END{print m+0}' $O/hist-H-$W.txt)"
  wait $CPID; local rc=$?; CPID=""; log "client exit $rc"
  grep -E '^(CLOSED|WRITTEN)|Exception|OutOfMemory' $F.out | head -5
  echo "truncate 'bmcap'" | $HB/bin/hbase shell -n > $F.truncate.out 2>&1; tail -2 $F.truncate.out
}
runO() {  # Series O
  local W=$1 F=$O/client-O-$1
  log "=== Series O W=$W"
  java -Xmx320m -XX:+ExitOnOutOfMemoryError -Xloggc:$F.gc -XX:+PrintGCDetails -XX:+PrintGCTimeStamps \
    -Dlog4j2.configurationFile=$RUN/client/log4j2-client.properties -cp "$CCP" \
    BmCap -D hbase.client.write.buffer=$W bmcap 6000 65536 1 0 0 > $F.out 2>&1 &
  CPID=$!; local tstart=$(date +%s)
  while kill -0 $CPID 2>/dev/null; do [ $(( $(date +%s) - tstart )) -gt 600 ] && { log "timeout"; kill -9 $CPID; }; sleep 1; done
  wait $CPID; local rc=$?; CPID=""
  log "client exit $rc; OOM lines: $(grep -c 'java.lang.OutOfMemoryError' $F.out)"
  grep -E '^(READY|WRITTEN|CLOSED)|OutOfMemory|Exception' $F.out | head -6
  echo "truncate 'bmcap'" | $HB/bin/hbase shell -n > $F.truncate.out 2>&1; tail -2 $F.truncate.out
}
for W in 4194304 33554432 134217728 1099511627776; do runH $W; done
for W in 4194304 33554432 134217728 1099511627776; do runO $W; done
ML=$(ls $RUN/logs/hbase-*-master-*.log | head -1)
for p in RegionTooBusy CallQueueTooBig responseTooSlow 'Large batch' ERROR; do echo "master log '$p': $(grep -c "$p" $ML)"; done
du -sh $RUN/hbase-root
log "cluster runs done"
