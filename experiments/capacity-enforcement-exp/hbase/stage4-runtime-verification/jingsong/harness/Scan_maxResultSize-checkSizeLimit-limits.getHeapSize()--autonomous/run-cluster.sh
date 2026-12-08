#!/usr/bin/env bash
# Cluster tier (B3 as amended A4-A6) on pc75: pseudo-distributed HBase (ZooKeeper, HMaster, HRegionServer
# started one by one with hbase-daemon.sh) from a distribution copy; MrsProbe client JVMs; RS JMX poller.
# On the node: setsid -f bash "$R/harness/run-cluster.sh" > "$R/logs/run-cluster.out" 2>&1
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
R="/mydata/jingsong-s4-hbase/Scan_maxResultSize-checkSizeLimit-limits.getHeapSize-run1"
H="$R/hbase"
OUTD="$R/cluster"
export HBASE_CONF_DIR="$R/conf"
JMXQ='http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'
POLLER=""
log() { echo "[$(date '+%F %T %Z') / $(TZ=UTC date '+%T UTC') / $(date +%s)] $*"; }
hb() { "$H/bin/hbase" --config "$R/conf" "$@"; }
shell() { "$H/bin/hbase" --config "$R/conf" shell -n 2>&1; }
daemon_pids() { ps -eo pid,args | awk '/[o]rg.apache.hadoop.hbase.(master.HMaster|regionserver.HRegionServer|zookeeper.HQuorumPeer)/{print $1}'; }
teardown() {
  log "teardown"
  [ -n "$POLLER" ] && kill $POLLER 2>/dev/null
  for p in $(ps -eo pid,args | awk '/[M]rsProbe/{print $1}'); do kill -9 $p 2>/dev/null; done
  if ps -eo args | grep -q '[H]Master'; then timeout 120 "$H/bin/hbase" --config "$R/conf" master stop --shutDownCluster 2>&1 | tail -2; fi
  for i in $(seq 1 60); do ps -eo args | grep -qE '[H]Master|[H]RegionServer' || break; sleep 2; done
  "$H/bin/hbase-daemon.sh" --config "$R/conf" stop zookeeper 2>&1 | tail -1
  for i in $(seq 1 30); do [ -z "$(daemon_pids)" ] && break; sleep 2; done
  for p in $(daemon_pids); do log "kill -9 leftover $p"; kill -9 $p; done
  log "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l); ports: $(ss -ltn | grep -cE ':(2181|16000|16010|16020|16030) ')"
}
die() { log "FATAL $*"; teardown; exit 1; }
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none); uname: $(uname -r)"
java -version 2>&1
[ "$(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)" = 0 ] || die "java already running"
ss -ltn | grep -E ':(2181|16000|16010|16020|16030) ' && die "ports busy"
# ---- B3a as amended A4: distribution copy, conf
if [ ! -x "$H/bin/hbase" ]; then cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H" || die "copy dist"; fi
rm -rf "${R:?}/conf" "${R:?}/root" "${R:?}/wal" "${R:?}/tmp" "${R:?}/zk" "${R:?}/pids"
mkdir -p "$OUTD" "$R/logs/hbase" "$R/pids" "$R/probe" "$R/root" "$R/wal" "$R/tmp" "$R/zk"
cp -r "$H/conf" "$R/conf"
python3 -I - "$R/conf/hbase-site.xml" "$R" <<'PY'
import sys
f, R = sys.argv[1], sys.argv[2]
props = {"hbase.cluster.distributed": "true", "hbase.rootdir": "file://%s/root" % R,
         "hbase.wal.dir": "file://%s/wal" % R, "hbase.tmp.dir": "%s/tmp" % R,
         "hbase.zookeeper.property.dataDir": "%s/zk" % R, "hbase.zookeeper.quorum": "localhost",
         "hbase.unsafe.stream.capability.enforce": "false"}
body = "".join("  <property>\n    <name>%s</name>\n    <value>%s</value>\n  </property>\n" % kv for kv in props.items())
open(f, "w").write('<?xml version="1.0"?>\n<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>\n<configuration>\n%s</configuration>\n' % body)
PY
cat >> "$R/conf/hbase-env.sh" <<ENV
# stage 4 (B3a as amended A4)
export JAVA_HOME=$JAVA_HOME
export HBASE_HEAPSIZE=2g
export HBASE_MASTER_OPTS="-Xmx1g"
export HBASE_ZOOKEEPER_OPTS="-Xmx512m"
export HBASE_LOG_DIR=$R/logs/hbase
export HBASE_PID_DIR=$R/pids
export HBASE_MANAGES_ZK=true
ENV
cat "$R/conf/hbase-site.xml"; tail -9 "$R/conf/hbase-env.sh"
# ---- B3e step 2: start daemons one by one
for d in zookeeper master regionserver; do "$H/bin/hbase-daemon.sh" --config "$R/conf" start $d 2>&1 | tail -1; sleep 3; done
for i in $(seq 1 90); do grep -q 'Master has completed initialization' "$R"/logs/hbase/*master*.log 2>/dev/null && break; sleep 2; done
grep -q 'Master has completed initialization' "$R"/logs/hbase/*master*.log || die "master not ready"
echo "status" | shell | grep -E 'servers|live' | tee "$OUTD/status.txt"
grep -q ' 1 servers, 0 dead' "$OUTD/status.txt" || { sleep 10; echo status | shell | tee "$OUTD/status.txt"; grep -q ' 1 servers, 0 dead' "$OUTD/status.txt" || die "no live RS"; }
log "cluster ready"
for p in $(daemon_pids); do echo "$p $(ps -o args= -p $p | grep -oE 'proc_[a-z]+' | head -1) $(jcmd $p VM.flags 2>&1 | tr ' ' '\n' | grep -E 'MaxHeapSize|UseConcMarkSweepGC|UseG1GC' | tr '\n' ' ')"; done | tee "$OUTD/daemon-flags.txt"
# ---- B3c: tables, load, flush, major compact
printf "create 'mrs', {NAME=>'f'}, {SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}\ncreate 'mrs_wide', {NAME=>'f'}, {SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}\n" | shell | tail -4
cp "$R/harness/MrsProbe.java" "$R/probe/"; md5sum "$R/harness/MrsProbe.java"
CP="$(hb classpath):$H/lib/client-facing-thirdparty/*"
(cd "$R/probe" && javac -cp "$CP" MrsProbe.java) || die "javac"
log "load start"
java -Xmx2g -cp "$R/probe:$CP" MrsProbe load > "$R/logs/load.log" 2>&1 || die "load failed"
grep -E '^(JVM|LOADED)' "$R/logs/load.log"; log "load done"
printf "flush 'mrs'\nflush 'mrs_wide'\nmajor_compact 'mrs'\nmajor_compact 'mrs_wide'\n" | shell > "$R/logs/flush-compact.log"
s1=""; s2=""
for i in $(seq 1 120); do
  sleep 5
  s1=$(echo "compaction_state 'mrs'" | shell | grep -oE 'NONE|MAJOR_AND_MINOR|MAJOR|MINOR' | head -1)
  s2=$(echo "compaction_state 'mrs_wide'" | shell | grep -oE 'NONE|MAJOR_AND_MINOR|MAJOR|MINOR' | head -1)
  log "compaction_state mrs=$s1 mrs_wide=$s2"; [ "$s1" = NONE ] && [ "$s2" = NONE ] && break
done
[ "$s1" = NONE ] && [ "$s2" = NONE ] || die "compaction not finished"
sleep 10
for tb in mrs mrs_wide; do
  n=$(ls -d "$R"/root/data/default/$tb/*/ 2>/dev/null | wc -l); log "$tb regions on disk: $n"
  find "$R/root/data/default/$tb" -path '*/f/*' -type f -exec ls -l {} \;
  [ "$n" = 1 ] || die "$tb has $n regions"
done
echo "describe 'mrs'" | shell | grep -iE 'SPLIT_POLICY' | head -2
du -sh "$R/root" "$R/wal"
# ---- B3d: JMX instrument check and poller (1 s), whole session
curl -s "$JMXQ" | python3 -I -c 'import sys,json;b=json.load(sys.stdin)["beans"][0];print("JMXCHECK ScanSize_max",b["ScanSize_max"],"ScanSize_num_ops",b["ScanSize_num_ops"])' || die "JMX instrument check"
( while :; do
    v=$(curl -s "$JMXQ" | python3 -I -c 'import sys,json;b=json.load(sys.stdin)["beans"][0];print(b["ScanSize_max"],b["ScanSize_num_ops"],b.get("ScanSize_min",-1))' 2>/dev/null)
    echo "$(date +%s.%N | cut -c1-14) $v"; sleep 1
  done ) > "$OUTD/jmx.txt" 2>&1 &
POLLER=$!
histo() { jcmd $1 GC.run > /dev/null 2>&1; jcmd $1 GC.run_finalization > /dev/null 2>&1; jcmd $1 GC.run > /dev/null 2>&1; jcmd $1 GC.class_histogram > $2 2>&1; }
run_probe() {   # name table m n partial filter nexts
  local name=$1 o=$OUTD/$1
  log "RUN $name START table=$2 m=$3 n=$4 partial=$5 rowFilter=$6 nexts=$7"
  java -Xmx8g -XX:+UseG1GC -cp "$R/probe:$CP" MrsProbe probe $2 $3 $4 $5 $6 $7 > $o.probe.out 2>&1 &
  local pid=$! t0=$(date +%s) gb=0 gh=0
  jstat -gc $pid 1000 > $o.jstat.txt 2>&1 &
  local jpid=$!
  while kill -0 $pid 2>/dev/null; do
    if [ $gb = 0 ] && grep -q '^PHASE BASELINE' $o.probe.out; then histo $pid $o.hist-base.txt; gb=1; log "$name base hist"; fi
    if [ $gh = 0 ] && grep -q '^PHASE HELD' $o.probe.out; then sleep 1; histo $pid $o.hist-held.txt; gh=1; log "$name held hist"; fi
    [ $(( $(date +%s) - t0 )) -gt 400 ] && { log "$name timeout, jstack + kill"; jstack $pid > $o.jstack.txt 2>&1; kill -9 $pid; }
    sleep 0.5
  done
  wait $pid; log "$name exit $?"
  kill $jpid 2>/dev/null; wait $jpid 2>/dev/null
  log "RUN $name END"
  grep -E '^(JVM|H0|PHASE END)' $o.probe.out
  grep -E 'Exception|ERROR|OutOfMemory' $o.probe.out | head -3
  for h in base held; do awk -v h=$h '$1=="Total"{print "HIST", h, "total", $3} $4=="[B"{print "HIST", h, "[B", $2, $3}' $o.hist-$h.txt; done
  ps -eo args | grep -q '[H]RegionServer' || die "RegionServer died"
  sleep 25   # JMX histogram windows (B3d as amended A5)
}
sleep 25
run_probe C1 mrs 1048576 10 true false 2
run_probe C2 mrs 4194304 10 true false 2
run_probe C3 mrs 16777216 10 true false 2
run_probe C4 mrs 67108864 10 true false 2
run_probe C5 mrs -1 10 true false 2
# ---- C6: server ceiling 4 MiB online
python3 -I - "$R/conf/hbase-site.xml" <<'PY'
import sys
f = sys.argv[1]; s = open(f).read()
s = s.replace("</configuration>", "  <property>\n    <name>hbase.server.scanner.max.result.size</name>\n    <value>4194304</value>\n  </property>\n</configuration>")
open(f, "w").write(s)
PY
grep -A1 'hbase.server.scanner.max.result.size' "$R/conf/hbase-site.xml"
echo "update_all_config" | shell | tail -2
sleep 5; log "config reloads in RS log: $(grep -c 'Reloading the configuration from disk' "$R"/logs/hbase/*regionserver*.log)"
run_probe C6 mrs 67108864 10 true false 2
python3 -I - "$R/conf/hbase-site.xml" <<'PY'
import sys
f = sys.argv[1]; s = open(f).read()
s = s.replace("  <property>\n    <name>hbase.server.scanner.max.result.size</name>\n    <value>4194304</value>\n  </property>\n", "")
open(f, "w").write(s)
PY
log "ceiling entries left in conf: $(grep -c 'hbase.server.scanner.max.result.size' "$R/conf/hbase-site.xml")"
echo "update_all_config" | shell | tail -2
sleep 5; log "config reloads in RS log: $(grep -c 'Reloading the configuration from disk' "$R"/logs/hbase/*regionserver*.log)"
sleep 20
run_probe C7 mrs_wide 1048576 2 false false 1
run_probe C8 mrs_wide 1048576 1 true true 1
# ---- B3e step 5: repeat C1-C4
run_probe C1r mrs 1048576 10 true false 2
run_probe C2r mrs 4194304 10 true false 2
run_probe C3r mrs 16777216 10 true false 2
run_probe C4r mrs 67108864 10 true false 2
grep -hE 'ABORT|session expired|OutOfMemory|UnknownScanner|LeaseException|RowTooBig' "$R"/logs/hbase/*.log | head -5
log "runs done"
teardown
log "done"
