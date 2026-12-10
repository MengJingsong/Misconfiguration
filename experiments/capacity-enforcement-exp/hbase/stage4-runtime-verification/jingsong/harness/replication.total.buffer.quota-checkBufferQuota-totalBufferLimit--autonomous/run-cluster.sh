#!/usr/bin/env bash
# Cluster tier (B3 as amended A3-A7, 2026-12-10) on pc75, queue order 103.
# Source "cluster" (HQuorumPeer + HMaster + HRegionServer, conf-src) and sink "cluster" (HMaster + HRegionServer,
# conf-sink, same ZooKeeper, znode /hbase-sink), pseudo-distributed, started daemon by daemon with hbase-daemon.sh
# from a distribution copy. Per arm: 3 peers added, all disabled (A6), sink RS stopped, PE workload written,
# flush + compaction wait, B0 baseline (counter + live histogram x2), enable the 3 peers, observe 120 s (JMX every 5 s),
# then live histogram x2 30 s apart, WARN count, du. measure-lib live-heap (jcmd GC.class_histogram Total after GC +
# finalization) for heap; /jmx via curl for the counter.
# On the node: setsid -f bash "$R/harness/run-cluster.sh" <instcheck|run> > "$R/logs/run-cluster-<mode>.out" 2>&1
set -uo pipefail
MODE=${1:-run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
R="/mydata/jingsong-s4-hbase/replication.total.buffer.quota-checkBufferQuota-totalBufferLimit-run1"
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
H="$R/hbase"
SPLIT=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy
CLASSES='org.apache.hadoop.hbase.wal.WAL$Entry,org.apache.hadoop.hbase.KeyValue,[B,org.apache.hadoop.hbase.regionserver.wal.FSWALEntry,org.apache.hadoop.hbase.replication.regionserver.WALEntryBatch'
if [ "$MODE" = instcheck ]; then ARMS="IC"; ROWS=1000; OBS=60; else ARMS="${ARMS:-L8 L32 L64 CTRL}"; ROWS=8000; OBS=120; fi
POLLER=""
log() { echo "[$(date '+%F %T %Z') / $(TZ=UTC date '+%T UTC') / $(date +%s)] $*"; }
daemon_pids() { ps -eo pid,args | awk '/[o]rg.apache.hadoop.hbase.(master.HMaster|regionserver.HRegionServer|zookeeper.HQuorumPeer)/{print $1}'; }
src_rs_pid() { ps -eo pid,args | awk -v d="$R/run/logs-src" 'index($0,d) && /[o]rg.apache.hadoop.hbase.regionserver.HRegionServer/{print $1}' | head -1; }
sink_rs_pid() { ps -eo pid,args | awk -v d="$R/run/logs-sink" 'index($0,d) && /[o]rg.apache.hadoop.hbase.regionserver.HRegionServer/{print $1}' | head -1; }
hsh() { local c=$1; shift; "$H/bin/hbase" --config "$R/conf-$c" shell -n "$@" 2>&1 | grep -v -E '^(SLF4J|WARN  \[main\] util.NativeCodeLoader)'; }
jmxval() { curl -s --max-time 3 "http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Replication" > "$1.tmp" 2>/dev/null
  v=$(grep -o '"source.walReaderEditsBufferUsage" *: *[0-9]*' "$1.tmp" | grep -o '[0-9]*$'); echo "${v:-NA}"; }
teardown() {
  log "teardown"
  [ -n "$POLLER" ] && { kill $POLLER 2>/dev/null; wait $POLLER 2>/dev/null; POLLER=""; }
  for c in sink src; do
    for d in regionserver master; do
      [ -f "$R/run/pids-$c/hbase-$c-$d.pid" ] && HBASE_PID_DIR="$R/run/pids-$c" timeout 90 "$H/bin/hbase-daemon.sh" --config "$R/conf-$c" stop $d 2>&1 | tail -1
    done
  done
  for p in $(ps -eo pid,args | awk '/[o]rg.apache.hadoop.hbase.(master.HMaster|regionserver.HRegionServer)/{print $1}'); do
    python3 -I "$LIB/jvm.py" wait-exit $p --timeout 90 > /dev/null 2>&1; done
  HBASE_PID_DIR="$R/run/pids-src" "$H/bin/hbase-daemon.sh" --config "$R/conf-src" stop zookeeper 2>&1 | tail -1
  for p in $(daemon_pids); do python3 -I "$LIB/jvm.py" wait-exit $p --timeout 60 > /dev/null 2>&1; done
  for p in $(daemon_pids); do log "kill -9 leftover $p"; kill -9 $p; done
  for p in $(ps -eo pid,args | awk '/[P]erformanceEvaluation/{print $1}'); do kill -9 $p; done
  sleep 2
  log "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l); ports: $(ss -ltn | grep -cE ':(2181|16000|16010|16020|16030|16100|16110|16120|16130) ')"
}
die() { log "FATAL $*"; teardown; exit 1; }
trap 'log "signal"; teardown; exit 2' INT TERM

write_site() { # $1 = src|sink, $2 = L (bytes) or "" (key absent)
  python3 -I - "$R/conf-$1/hbase-site.xml" "$R" "$1" "$2" <<'PY'
import sys
f, R, c, L = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
run = R + "/run"
p = [("hbase.cluster.distributed", "true"),
     ("hbase.rootdir", "file://%s/%s-root" % (run, c)), ("hbase.tmp.dir", "%s/%s-tmp" % (run, c)),
     ("hbase.zookeeper.quorum", "localhost"), ("hbase.zookeeper.property.clientPort", "2181"),
     ("hbase.zookeeper.property.dataDir", "%s/zk" % run),
     ("hbase.unsafe.stream.capability.enforce", "false"), ("hbase.wal.provider", "filesystem"),
     ("hbase.regionserver.hlog.blocksize", "268435456")]
if c == "src":
    p += [("zookeeper.znode.parent", "/hbase"), ("replication.source.size.capacity", "16777216"),
          ("hbase.hregion.memstore.mslab.enabled", "false")]
    if L:
        p += [("replication.total.buffer.quota", L)]
else:
    p += [("zookeeper.znode.parent", "/hbase-sink"), ("hbase.master.port", "16100"),
          ("hbase.master.info.port", "16110"), ("hbase.regionserver.port", "16120"),
          ("hbase.regionserver.info.port", "16130")]
body = "".join("  <property>\n    <name>%s</name>\n    <value>%s</value>\n  </property>\n" % kv for kv in p)
open(f, "w").write('<?xml version="1.0"?>\n<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>\n<configuration>\n%s</configuration>\n' % body)
PY
}

log "mode $MODE; arms $ARMS; node $(hostname -s) ($(hostname -f)); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none); uname: $(uname -r)"
java -version 2>&1
python3 -I "$LIB/jvm.py" version
md5sum "$R"/harness/*.sh "$R"/harness/*.py
[ "$(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)" = 0 ] || die "java already running"
ss -ltn | grep -E ':(2181|16000|16010|16020|16030|16100|16110|16120|16130) ' && die "ports busy"
if [ ! -x "$H/bin/hbase" ]; then cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H" || die "copy dist"; fi

for ARM in $ARMS; do
  case $ARM in
    IC) L=8388608 ;; L8) L=8388608 ;; L32) L=33554432 ;; L64) L=67108864 ;; CTRL) L="" ;;
    *) die "unknown arm $ARM" ;;
  esac
  OUTD="$R/cluster/$MODE/$ARM"
  log "===== ARM $ARM L=${L:-absent(default 268435456)} rows/thread=$ROWS"
  rm -rf "${R:?}/run" "${OUTD:?}"
  mkdir -p "$R/run" "$OUTD"
  for c in src sink; do
    rm -rf "${R:?}/conf-$c"; cp -r "$H/conf" "$R/conf-$c"
  done
  write_site src "$L"; write_site sink ""
  cat >> "$R/conf-src/hbase-env.sh" <<ENV
# stage 4, order 103 (B3a as amended A3-A5)
export JAVA_HOME=$JAVA_HOME
export HBASE_MANAGES_ZK=true
export HBASE_OPTS="-Djava.net.preferIPv4Stack=true"
export HBASE_LOG_DIR=$R/run/logs-src
export HBASE_PID_DIR=$R/run/pids-src
export HBASE_IDENT_STRING=src
export HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g -XX:+UseG1GC -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:$R/run/logs-src/rs-gc.log"
export HBASE_MASTER_OPTS="-Xmx1g"
export HBASE_ZOOKEEPER_OPTS="-Xmx512m"
ENV
  cat >> "$R/conf-sink/hbase-env.sh" <<ENV
# stage 4, order 103 (B3a as amended A3-A5)
export JAVA_HOME=$JAVA_HOME
export HBASE_MANAGES_ZK=false
export HBASE_OPTS="-Djava.net.preferIPv4Stack=true"
export HBASE_LOG_DIR=$R/run/logs-sink
export HBASE_PID_DIR=$R/run/pids-sink
export HBASE_IDENT_STRING=sink
export HBASE_REGIONSERVER_OPTS="-Xmx1g"
export HBASE_MASTER_OPTS="-Xmx1g"
ENV
  cp "$R/conf-src/hbase-site.xml" "$OUTD/conf-src-hbase-site.xml"; cp "$R/conf-sink/hbase-site.xml" "$OUTD/conf-sink-hbase-site.xml"
  grep -A1 -E 'total.buffer|size.capacity|mslab' "$R/conf-src/hbase-site.xml"
  # ---- step 2: start
  for d in zookeeper master regionserver; do
    HBASE_PID_DIR="$R/run/pids-src" "$H/bin/hbase-daemon.sh" --config "$R/conf-src" start $d 2>&1 | tail -1; sleep 3
  done
  for d in master regionserver; do
    HBASE_PID_DIR="$R/run/pids-sink" "$H/bin/hbase-daemon.sh" --config "$R/conf-sink" start $d 2>&1 | tail -1
  done
  ok=0
  for i in $(seq 1 30); do
    s1=$(echo status | hsh src | grep -c '1 servers'); s2=$(echo status | hsh sink | grep -c '1 servers')
    if [ "$s1" -ge 1 ] && [ "$s2" -ge 1 ]; then ok=1; break; fi; sleep 5
  done
  [ $ok = 1 ] || die "clusters not up"
  log "both clusters up (1 live server each)"
  # ---- step 3: table (one region, A5), scope 1
  "$H/bin/hbase" --config "$R/conf-src" pe --nomapred --rows=1 --table=TestTable --splitPolicy=$SPLIT sequentialWrite 1 > "$OUTD/pe-create.log" 2>&1 || die "pe create"
  printf "alter 'TestTable', {NAME => 'info0', REPLICATION_SCOPE => '1'}\ndescribe 'TestTable'\n" | hsh src | tee "$OUTD/alter.txt" | grep -E "REPLICATION_SCOPE|SPLIT_POLICY|ERROR" | head -5
  # ---- step 4: 3 peers, then all disabled (A6)
  printf "add_peer '1', CLUSTER_KEY => 'localhost:2181:/hbase-sink'\nadd_peer '2', CLUSTER_KEY => 'localhost:2181:/hbase-sink'\nadd_peer '3', CLUSTER_KEY => 'localhost:2181:/hbase-sink'\n" | hsh src > "$OUTD/add-peers.txt"
  for i in $(seq 1 30); do
    n=$(grep -c "is replicating from cluster=" "$R"/run/logs-src/hbase-src-regionserver-*.log); [ "$n" -ge 3 ] && break; sleep 2; done
  log "sources replicating lines: $n"; [ "$n" -ge 3 ] || die "sources not started"
  printf "disable_peer '1'\ndisable_peer '2'\ndisable_peer '3'\nlist_peers\n" | hsh src | tee "$OUTD/disable-peers.txt" | grep -E "DISABLED|ENABLED" | head -5
  # ---- step 5: stop the sink RS
  HBASE_PID_DIR="$R/run/pids-sink" "$H/bin/hbase-daemon.sh" --config "$R/conf-sink" stop regionserver 2>&1 | tail -1
  p=$(sink_rs_pid); [ -n "$p" ] && python3 -I "$LIB/jvm.py" wait-exit $p --timeout 90 > /dev/null 2>&1
  sleep 5
  "$H/bin/hbase" --config "$R/conf-src" zkcli ls /hbase-sink/rs 2>&1 | tail -2 | tee "$OUTD/sink-rs-znode.txt"
  RS=$(src_rs_pid); [ -n "$RS" ] || die "no source RS"
  log "source RS pid $RS; sink RS pid now: '$(sink_rs_pid)'"
  # ---- counter poller (every 5 s), whole arm
  ( while true; do echo "$(date +%s) $(jmxval "$OUTD/jmx")"; sleep 5; done ) > "$OUTD/used.csv" 2>&1 &
  POLLER=$!
  # ---- step 7: workload (peers disabled)
  log "PE start"
  "$H/bin/hbase" --config "$R/conf-src" pe --nomapred --autoFlush=true --valueSize=8192 --rows=$ROWS --table=TestTable --splitPolicy=$SPLIT sequentialWrite 4 > "$OUTD/pe.log" 2>&1
  log "PE exit $?"; grep -E "Finished|Summary|rows" "$OUTD/pe.log" | tail -6
  # ---- step 8a: flush, compaction quiet, baseline B0 (peers disabled)
  echo "flush 'TestTable'" | hsh src > /dev/null
  for i in $(seq 1 36); do st=$(echo "compaction_state 'TestTable'" | hsh src | grep -oE 'NONE|MINOR|MAJOR|MAJOR_AND_MINOR' | head -1); [ "$st" = NONE ] && break; sleep 5; done
  log "compaction_state $st"; sleep 30
  log "B0 counter $(jmxval "$OUTD/jmx")"
  python3 -I "$LIB/jvm.py" live-heap $RS --classes "$CLASSES" --top 80 > "$OUTD/hist-b0-a.json"; log "hist b0-a done"; sleep 30
  python3 -I "$LIB/jvm.py" live-heap $RS --classes "$CLASSES" > "$OUTD/hist-b0-b.json"; log "hist b0-b done"
  ENABLE=$(date +%s); echo "$ENABLE" > "$OUTD/enable.epoch"
  log "enable peers (epoch $ENABLE)"
  printf "enable_peer '1'\nenable_peer '2'\nenable_peer '3'\n" | hsh src > "$OUTD/enable-peers.txt"
  sleep $OBS
  # ---- step 8b: flush, histograms a/b 30 s apart, WARN count, du
  echo "flush 'TestTable'" | hsh src > /dev/null; sleep 30
  python3 -I "$LIB/jvm.py" live-heap $RS --classes "$CLASSES" --top 80 > "$OUTD/hist-a.json"; log "hist a done"; sleep 30
  python3 -I "$LIB/jvm.py" live-heap $RS --classes "$CLASSES" > "$OUTD/hist-b.json"; log "hist b done"
  kill $POLLER; wait $POLLER 2>/dev/null; POLLER=""
  RSLOG=$(ls "$R"/run/logs-src/hbase-src-regionserver-*.log)
  grep -o "peer=[0-9]*, can't read more edits from WAL as buffer usage [0-9]*B exceeds limit [0-9]*B" "$RSLOG" > "$OUTD/warn-lines.txt"
  grep -E "ReplicationSourceWALReaderThread : .* inited|is replicating from cluster=|No replication sinks found|Waiting for peers" "$RSLOG" | cut -c1-400 | head -40 > "$OUTD/rs-replication-lines.txt"
  log "WARN lines: $(wc -l < "$OUTD/warn-lines.txt")"
  du -sb "$R"/run/src-root/WALs "$R"/run/src-root/oldWALs "$R"/run/src-root/data 2>&1 | tee "$OUTD/du.txt"
  echo "list_peers" | hsh src > "$OUTD/list-peers-end.txt"
  python3 -I "$R/harness/check-cluster.py" "$OUTD" "$ARM" "${L:-268435456}" | tee "$OUTD/check-cluster.out"
  teardown
  mkdir -p "$OUTD/logs"; cp -a "$R"/run/logs-src "$R"/run/logs-sink "$OUTD/logs/" 2>/dev/null
  gzip -f "$OUTD"/logs/*/*.log 2>/dev/null
  rm -f "$OUTD"/jmx.tmp
done
log "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
log "done"
