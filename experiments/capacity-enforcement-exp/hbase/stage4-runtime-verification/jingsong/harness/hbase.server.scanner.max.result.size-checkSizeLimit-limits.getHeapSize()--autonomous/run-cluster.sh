#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A7, 2026-12-10) on pc72, queue order 83.
# Pseudo-distributed HBase 2.6.7 (ZooKeeper, HMaster, HRegionServer started one by one with hbase-daemon.sh) from a
# distribution copy; HoldObserver coprocessor in the RS; ScanProbe client JVMs; measure-lib for the RS live heap,
# JMX poll, process exit and leftovers.
# On the node: setsid -f bash "$R/harness/run-cluster.sh" <instcheck|run> > "$R/logs/run-cluster-<mode>.out" 2>&1
set -uo pipefail
MODE=${1:-run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
R="/mydata/jingsong-s4-hbase/hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize-run1"
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
H="$R/hbase"
OUTD="$R/cluster/$MODE"
CPD="$R/cp"
export HBASE_CONF_DIR="$R/conf"
FQDN=$(hostname -f)
if [ "$MODE" = instcheck ]; then NROWS=3000; TB=capprobe_check; else NROWS=30000; TB=capprobe; fi
CLASSES='[B,org.apache.hadoop.hbase.SizeCachedNoTagsKeyValue,org.apache.hadoop.hbase.client.Result'
POLLER=""
log() { echo "[$(date '+%F %T %Z') / $(TZ=UTC date '+%T UTC') / $(date +%s)] $*"; }
shell() { "$H/bin/hbase" --config "$R/conf" shell -n 2>&1; }
daemon_pids() { ps -eo pid,args | awk '/[o]rg.apache.hadoop.hbase.(master.HMaster|regionserver.HRegionServer|zookeeper.HQuorumPeer)/{print $1}'; }
rs_pid() { ps -eo pid,args | awk '/[o]rg.apache.hadoop.hbase.regionserver.HRegionServer/{print $1}' | head -1; }
teardown() {
  log "teardown"
  rm -f "$CPD/HOLD"
  [ -n "$POLLER" ] && { kill $POLLER 2>/dev/null; wait $POLLER 2>/dev/null; }
  for p in $(ps -eo pid,args | awk '/[S]canProbe|[J]mxAttach/{print $1}'); do kill -9 $p 2>/dev/null; done
  if ps -eo args | grep -q '[H]Master'; then timeout 120 "$H/bin/hbase" --config "$R/conf" master stop --shutDownCluster 2>&1 | tail -2; fi
  for p in $(ps -eo pid,args | awk '/[o]rg.apache.hadoop.hbase.(master.HMaster|regionserver.HRegionServer)/{print $1}'); do
    python3 -I "$LIB/jvm.py" wait-exit $p --timeout 120 > /dev/null 2>&1; done
  "$H/bin/hbase-daemon.sh" --config "$R/conf" stop zookeeper 2>&1 | tail -1
  for p in $(daemon_pids); do python3 -I "$LIB/jvm.py" wait-exit $p --timeout 60 > /dev/null 2>&1; done
  for p in $(daemon_pids); do log "kill -9 leftover $p"; kill -9 $p; done
  sleep 2
  log "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l); ports: $(ss -ltn | grep -cE ':(2181|16000|16010|16020|16030) ')"
}
die() { log "FATAL $*"; teardown; exit 1; }
log "mode $MODE; node $(hostname -s) ($FQDN); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none); uname: $(uname -r)"
java -version 2>&1
python3 -I "$LIB/jvm.py" version
[ "$(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)" = 0 ] || die "java already running"
ss -ltn | grep -E ':(2181|16000|16010|16020|16030) ' && die "ports busy"
# ---- B3a as amended A5: distribution copy (no build), conf
if [ ! -x "$H/bin/hbase" ]; then cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H" || die "copy dist"; fi
rm -rf "${R:?}/conf" "${R:?}/root" "${R:?}/wal" "${R:?}/tmp" "${R:?}/zk" "${R:?}/pids" "${R:?}/cp" "${R:?}/logs/hbase"
mkdir -p "$OUTD" "$R/logs/hbase" "$R/pids" "$R/probe" "$R/cpjar" "$R/root" "$R/wal" "$R/tmp" "$R/zk" "$CPD"
cp -r "$H/conf" "$R/conf"
python3 -I - "$R/conf/hbase-site.xml" "$R" <<'PY'
import sys
f, R = sys.argv[1], sys.argv[2]
props = [("hbase.cluster.distributed", "true"), ("hbase.rootdir", "file://%s/root" % R),
         ("hbase.wal.dir", "file://%s/wal" % R), ("hbase.tmp.dir", "%s/tmp" % R),
         ("hbase.zookeeper.property.dataDir", "%s/zk" % R), ("hbase.zookeeper.quorum", "localhost"),
         ("hbase.unsafe.stream.capability.enforce", "false"),
         ("hbase.server.allocator.pool.enabled", "false"),
         ("hbase.coprocessor.region.classes", "HoldObserver"), ("capprobe.dir", "%s/cp" % R),
         ("hbase.server.scanner.max.result.size", "8388608")]
body = "".join("  <property>\n    <name>%s</name>\n    <value>%s</value>\n  </property>\n" % kv for kv in props)
open(f, "w").write('<?xml version="1.0"?>\n<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>\n<configuration>\n%s</configuration>\n' % body)
PY
cat >> "$R/conf/hbase-env.sh" <<ENV
# stage 4, order 83 (B3a as amended A5)
export JAVA_HOME=$JAVA_HOME
export HBASE_OPTS="-Djava.net.preferIPv4Stack=true"
export HBASE_CLASSPATH=$R/cpjar/holdobserver.jar
export HBASE_MASTER_OPTS="-Xms1g -Xmx1g"
export HBASE_ZOOKEEPER_OPTS="-Xmx512m"
export HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g -Xmn256m -XX:+UseParallelGC -XX:NativeMemoryTracking=summary -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:$R/logs/hbase/rs-gc.log"
export HBASE_LOG_DIR=$R/logs/hbase
export HBASE_PID_DIR=$R/pids
export HBASE_MANAGES_ZK=true
ENV
cat "$R/conf/hbase-site.xml"; tail -10 "$R/conf/hbase-env.sh"
# ---- instruments: coprocessor jar and probe
cp "$R/harness/HoldObserver.java" "$R/harness/ScanProbe.java" "$R/probe/"; md5sum "$R"/harness/*.java "$R"/harness/*.py "$R"/harness/*.sh
(mkdir -p "$R/probe/cp-classes"; cd "$R/probe" && javac -nowarn -cp "$H/lib/*" -d "$R/probe/cp-classes" HoldObserver.java 2>&1 | grep -v '^Note:' ; jar cf "$R/cpjar/holdobserver.jar" -C "$R/probe/cp-classes" .) || die "coprocessor build"
CP="$("$H/bin/hbase" --config "$R/conf" classpath):$(ls $H/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')"
(cd "$R/probe" && javac -nowarn -cp "$CP" ScanProbe.java 2>&1 | grep -v '^Note:') ; [ -f "$R/probe/ScanProbe.class" ] || die "javac probe"
unzip -l "$R/cpjar/holdobserver.jar" | grep HoldObserver
# ---- B3e step 3: start daemons one by one
for d in zookeeper master regionserver; do "$H/bin/hbase-daemon.sh" --config "$R/conf" start $d 2>&1 | tail -1; sleep 3; done
python3 -I "$LIB/jvm.py" ready hbase regionserver --timeout 180 || die "RS not ready"
for i in $(seq 1 90); do grep -q 'Master has completed initialization' "$R"/logs/hbase/*master*.log 2>/dev/null && break; sleep 2; done
grep -q 'Master has completed initialization' "$R"/logs/hbase/*master*.log || die "master not ready"
echo "status" | shell | grep -E 'servers' | tee "$OUTD/status.txt"
grep -q ' 1 servers, 0 dead' "$OUTD/status.txt" || { sleep 10; echo status | shell | tee "$OUTD/status.txt"; grep -q ' 1 servers, 0 dead' "$OUTD/status.txt" || die "no live RS"; }
RS=$(rs_pid); log "cluster ready; RS pid $RS"
grep -h 'HoldObserver' "$R"/logs/hbase/*regionserver*.log | head -3
for p in $(daemon_pids); do echo "$p $(ps -o args= -p $p | grep -oE 'proc_[a-z]+' | head -1) $(/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd $p VM.flags 2>&1 | tr ' ' '\n' | grep -E 'MaxHeapSize|UseConcMarkSweepGC|UseG1GC|UseParallelGC|NewSize' | tr '\n' ' ')"; done | tee "$OUTD/daemon-flags.txt"
# ---- B3e step 4: load, flush, major compact; check one region / one file
log "load start ($NROWS rows into $TB)"
java -Xmx2g -cp "$R/probe:$CP" ScanProbe load $TB $NROWS > "$OUTD/load.log" 2>&1 || die "load failed"
grep -E '^(JVM|LOADED)' "$OUTD/load.log"; log "load done"
printf "flush '$TB'\nmajor_compact '$TB'\n" | shell > "$OUTD/flush-compact.log"
st=""
for i in $(seq 1 120); do
  sleep 5
  st=$(echo "compaction_state '$TB'" | shell | grep -oE 'NONE|MAJOR_AND_MINOR|MAJOR|MINOR' | head -1)
  log "compaction_state $TB=$st"; [ "$st" = NONE ] && break
done
[ "$st" = NONE ] || die "compaction not finished"
for i in $(seq 1 40); do
  nf=$(find "$R/root/data/default/$TB" -path '*/f/*' -type f | wc -l); [ "$nf" = 1 ] && break; sleep 10; done
n=$(ls -d "$R"/root/data/default/$TB/*/ 2>/dev/null | grep -vc '\.tabledesc\|\.tmp'); log "$TB region dirs: $n; store files: $nf"
find "$R/root/data/default/$TB" -path '*/f/*' -type f -exec ls -l {} \; | tee "$OUTD/storefiles.txt"
F1=$(find "$R/root/data/default/$TB" -path '*/f/*' -type f | head -1)
"$H/bin/hbase" --config "$R/conf" hfile -m -f "file://$F1" 2>/dev/null | grep -E 'entries=|dataIndexCount|numDataIndexLevels|totalUncom|avgValueLen|avgKeyLen|blocksize|BLOCKSIZE' | head -12 | tee "$OUTD/hfile-meta.txt"
[ "$nf" = 1 ] || die "$TB has $nf store files"
echo "describe '$TB'" | shell | grep -iE 'SPLIT_POLICY|BLOCKSIZE' | head -3
du -sh "$R/root" "$R/wal"
# ---- B3d instruments: measure-lib warm-up (starts the RS local JMX agent), JMX poll (1 s, whole session)
python3 -I "$LIB/jvm.py" direct $RS > "$OUTD/direct-warmup.json" 2>&1
python3 -I "$LIB/jvm.py" poll $RS 1000 7200 'Hadoop:service=HBase,name=RegionServer,sub=Server#ScanSize_max' \
  'Hadoop:service=HBase,name=RegionServer,sub=Server#ScanSize_num_ops' 'Hadoop:service=HBase,name=RegionServer,sub=IPC#ResponseSize_max' \
  'Hadoop:service=HBase,name=RegionServer,sub=IPC#sentBytes' > "$OUTD/jmx-poll.tsv" 2>&1 &
POLLER=$!
serverL() { curl -s "http://$FQDN:16030/conf" | python3 -I -c 'import sys,re;s=sys.stdin.read();m=re.search(r"<name>hbase.server.scanner.max.result.size</name>\s*<value>(\d+)</value>",s);print(m.group(1) if m else "NA")'; }
setL() {
  python3 -I - "$R/conf/hbase-site.xml" "$1" <<'PY'
import sys, re
f, v = sys.argv[1], sys.argv[2]; s = open(f).read()
s = re.sub(r"(<name>hbase.server.scanner.max.result.size</name>\s*<value>)\d+(</value>)", r"\g<1>%s\g<2>" % v, s)
open(f, "w").write(s)
PY
  grep -A1 'hbase.server.scanner.max.result.size' "$R/conf/hbase-site.xml" | tr -d '\n '; echo
  echo "update_all_config" | shell | tail -1
  sleep 3
  log "SETL want=$1 /conf=$(serverL) reloads=$(grep -c 'Reloading the configuration from disk' "$R"/logs/hbase/*regionserver*.log)"
}
arm() {   # name clientMax held(0/1)
  local name=$1 cm=$2 held=$3 o=$OUTD/$1
  ps -eo args | grep -q '[H]RegionServer' || die "RegionServer died"
  local sl; sl=$(serverL)
  echo "ARM $name start $(date +%s%3N) serverL=$sl clientMax=$cm held=$held" >> "$CPD/rpc.log"
  log "ARM $name START serverL=$sl clientMax=$cm held=$held"
  if [ "$held" = 1 ]; then
    python3 -I "$LIB/jvm.py" live-heap $RS --classes "$CLASSES" > $o.base.json 2>&1
    rm -f "$CPD/HELD"; echo 2 > "$CPD/HOLD"
  fi
  java -Xmx4g -cp "$R/probe:$CP" ScanProbe scan $TB $cm $name > $o.probe.out 2>&1 &
  local pid=$!
  if [ "$held" = 1 ]; then
    for i in $(seq 1 600); do [ -f "$CPD/HELD" ] && break; kill -0 $pid 2>/dev/null || break; sleep 0.2; done
    if [ -f "$CPD/HELD" ]; then
      sleep 0.5
      python3 -I "$LIB/jvm.py" live-heap $RS --classes "$CLASSES" > $o.held.json 2>&1
      cp "$CPD/HELD" $o.held.txt; log "$name HELD $(cat $o.held.txt)"
    else
      log "$name hold not reached"; echo "NOTHELD" > $o.held.txt
    fi
    rm -f "$CPD/HOLD"
  fi
  local t0=$(date +%s)
  while kill -0 $pid 2>/dev/null; do
    [ $(( $(date +%s) - t0 )) -gt 400 ] && { log "$name timeout, kill"; kill -9 $pid; }
    sleep 0.5
  done
  wait $pid; log "$name exit $?"
  echo "ARM $name end $(date +%s%3N)" >> "$CPD/rpc.log"
  grep -E '^(DONE|ERROR)|Exception' $o.probe.out | head -3
  [ "$held" = 1 ] && for j in base held; do python3 -I -c 'import json,sys
d=json.load(open(sys.argv[1]));c=d.get("classes",{})
print("LIVE",sys.argv[2],"total",d.get("live_bytes"),"[B",c.get("[B",{}).get("bytes"),"kv",c.get("org.apache.hadoop.hbase.SizeCachedNoTagsKeyValue",{}).get("instances"),"secs",d.get("seconds"))' $o.$j.json $j 2>&1; done
  sleep 2
}
log "SETL startup /conf=$(serverL)"
if [ "$MODE" = instcheck ]; then
  arm W0 4294967296 0
  arm I8 4294967296 1
  setL 1048576
  arm I1 4294967296 0
  setL 2147483648
  arm I2G 4294967296 1
  arm IPC 1048576 0
else
  arm W0 4294967296 0
  arm A8a 4294967296 1; arm A8b 4294967296 0; arm A8c 4294967296 0
  setL 1048576
  arm A1a 4294967296 1; arm A1b 4294967296 0; arm A1c 4294967296 0
  setL 104857600
  arm A100a 4294967296 1; arm A100b 4294967296 0; arm A100c 4294967296 0
  setL 2147483648
  arm A2Ga 4294967296 1; arm A2Gb 4294967296 0; arm A2Gc 4294967296 0
  arm PCa 8388608 1; arm PCb 8388608 0
  arm REF 4294967296 0
  setL 8388608
  arm B8a 4294967296 1; arm B8b 4294967296 0; arm B8c 4294967296 0
fi
cp "$CPD/rpc.log" "$OUTD/rpc.log"
grep -hE 'ABORT|session expired|OutOfMemory|UnknownScanner|LeaseException|RowTooBig' "$R"/logs/hbase/*.log | head -5
grep -h 'Reloading the configuration from disk' "$R"/logs/hbase/*regionserver*.log > "$OUTD/rs-reload-lines.txt"
log "runs done"
teardown
python3 -I "$LIB/jvm.py" leftovers --ports 2181,16000,16010,16020,16030 --ignore "run-cluster.sh|check-cluster.py" > "$OUTD/leftovers.json" 2>&1; log "leftovers exit $?"
python3 -I "$R/harness/check-cluster.py" "$OUTD" $NROWS | tee "$OUTD/check-cluster.out"
log "done"
