#!/usr/bin/env bash
# Cluster tier (B3 as amended A6-A12, 2026-12-10) on pc99, queue order 107.
# Source: standalone HBase (one HMaster JVM: master + RS + ZK on 2181), fresh per arm.
# Peer: standalone HBase (ZK 2182, ports 16100-16130), started once, table truncated between arms.
# Per arm: PE creates TestTable (info0, DisabledRegionSplitPolicy), scope 1 on info0, add_peer DISABLED, wait for the
# reader's 'inited' line, PE autoFlush load 4 x ROWS rows of 10,240 B, flush + compaction quiet, wal_roll,
# baseline live-heap x2 (30 s apart; H0 = second), set_peer_bandwidth 1024 + enable_peer, poll /jmx every 5 s until
# walReaderEditsBufferUsage is unchanged for 60 s (shippedBatches == 1), flush, live-heap H1, H1b 120 s later.
# On the node: setsid -f bash "$R/harness/run-cluster.sh" <instcheck|run> > "$R/logs/run-cluster-<mode>.out" 2>&1
set -uo pipefail
MODE=${1:-run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
R="/mydata/jingsong-s4-hbase/replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity-run1"
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
H="$R/hbase"
SPLIT=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy
CLASSES='org.apache.hadoop.hbase.KeyValue,[B,org.apache.hadoop.hbase.wal.WAL$Entry,org.apache.hadoop.hbase.wal.WALKeyImpl,org.apache.hadoop.hbase.replication.regionserver.WALEntryBatch'
PORTS='2181|2182|16000|16010|16020|16030|16100|16110|16120|16130'
# arm table: name C nb.batches quota(""=key absent) rows-per-client
if [ "$MODE" = instcheck ]; then
  ARMTAB="IC1 4194304 1 4294967296 2500
IC5 4194304 1 8388608 2500"; H1BWAIT=20
else
  ARMTAB="R1 16777216 1 4294967296 25000
R2 67108864 1 4294967296 25000
R3 134217728 1 4294967296 25000
R4 67108864 3 4294967296 25000
R5 134217728 1 - 25000"; H1BWAIT=120
fi
[ -n "${ONLY:-}" ] && ARMTAB=$(echo "$ARMTAB" | grep -E "^($ONLY) ")
POLLER=""
log() { echo "[$(date '+%F %T %Z') / $(TZ=UTC date '+%T UTC') / $(date +%s)] $*"; }
hsh() { local c=$1; shift; "$H/bin/hbase" --config "$R/conf-$c" shell -n "$@" 2>&1 | grep -v -E '^(SLF4J|WARN  \[main\] util.NativeCodeLoader)'; }
src_pid() { ps -eo pid,args | awk -v d="$R/src-logs" 'index($0,d) && /[o]rg.apache.hadoop.hbase.master.HMaster/{print $1}' | head -1; }
peer_pid() { ps -eo pid,args | awk -v d="$R/peer/logs" 'index($0,d) && /[o]rg.apache.hadoop.hbase.master.HMaster/{print $1}' | head -1; }
jmxread() { # prints "<used> <shippedBatches>" (NA when unreadable) from the source's master info port
  curl -s --max-time 4 "http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Replication" > "$1" 2>/dev/null
  u=$(grep -o '"source.walReaderEditsBufferUsage" *: *[0-9]*' "$1" | grep -o '[0-9]*$'); s=$(grep -o '"source.shippedBatches" *: *[0-9]*' "$1" | grep -o '[0-9]*$')
  echo "${u:-NA} ${s:-NA}"; }
stop_src() {
  local p; p=$(src_pid)
  [ -z "$p" ] && return 0
  log "stop source (pid $p)"
  HBASE_CONF_DIR="$R/conf-src" timeout 150 "$H/bin/stop-hbase.sh" > "$R/logs/stop-src.last" 2>&1
  python3 -I "$LIB/jvm.py" wait-exit $p --timeout 120 > /dev/null 2>&1 || { log "source did not exit in time: kill $p"; kill $p; sleep 10; }
  kill -0 $p 2>/dev/null && { log "kill -9 $p"; kill -9 $p; sleep 2; }
  return 0; }
stop_peer() {
  local p; p=$(peer_pid)
  [ -z "$p" ] && return 0
  log "stop peer (pid $p)"
  HBASE_CONF_DIR="$R/conf-peer" timeout 150 "$H/bin/stop-hbase.sh" > "$R/logs/stop-peer.last" 2>&1
  python3 -I "$LIB/jvm.py" wait-exit $p --timeout 120 > /dev/null 2>&1 || { kill $p; sleep 10; }
  kill -0 $p 2>/dev/null && kill -9 $p
  return 0; }
teardown() {
  log "teardown"
  [ -n "$POLLER" ] && { kill $POLLER 2>/dev/null; wait $POLLER 2>/dev/null; POLLER=""; }
  stop_src; stop_peer
  for p in $(ps -eo pid,args | awk '/[P]erformanceEvaluation/{print $1}'); do kill -9 $p; done
  sleep 2
  log "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l); ports: $(ss -ltn | grep -cE ":($PORTS) ")"
}
die() { log "FATAL $*"; teardown; exit 1; }
trap 'log "signal"; teardown; exit 2' INT TERM

site() { # $1 file, then key=value pairs
  local f=$1; shift
  { echo '<?xml version="1.0"?>'; echo '<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>'; echo '<configuration>'
    for kvp in "$@"; do echo "  <property><name>${kvp%%=*}</name><value>${kvp#*=}</value></property>"; done
    echo '</configuration>'; } > "$f"; }

log "mode $MODE; node $(hostname -s) ($(hostname -f)); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none); uname: $(uname -r)"
java -version 2>&1
python3 -I "$LIB/jvm.py" version
md5sum "$R"/harness/*.sh "$R"/harness/*.py
[ "$(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)" = 0 ] || die "java already running"
ss -ltn | grep -E ":($PORTS) " && die "ports busy"
if [ ! -x "$H/bin/hbase" ]; then cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H" || die "copy dist"; fi

# ---- peer (B3a/B3e step 1), once
rm -rf "${R:?}/peer" "${R:?}/conf-peer"; mkdir -p "$R/peer"; cp -r "$H/conf" "$R/conf-peer"
site "$R/conf-peer/hbase-site.xml" hbase.cluster.distributed=false "hbase.rootdir=file://$R/peer/root" "hbase.tmp.dir=$R/peer/tmp" \
  "hbase.zookeeper.property.dataDir=$R/peer/zk" hbase.zookeeper.property.clientPort=2182 hbase.master.port=16100 \
  hbase.master.info.port=16110 hbase.regionserver.port=16120 hbase.regionserver.info.port=16130 hbase.unsafe.stream.capability.enforce=false
cat >> "$R/conf-peer/hbase-env.sh" <<ENV
# stage 4, order 107 (B3a peer)
export JAVA_HOME=$JAVA_HOME
export HBASE_HEAPSIZE=1G
export HBASE_LOG_DIR=$R/peer/logs
export HBASE_PID_DIR=$R/peer/pids
export HBASE_IDENT_STRING=o107peer
ENV
HBASE_CONF_DIR="$R/conf-peer" "$H/bin/start-hbase.sh" 2>&1 | tail -2
python3 -I "$LIB/jvm.py" wait-http http://localhost:16110/ --timeout 120 > /dev/null || die "peer not up"
for i in $(seq 1 30); do echo status | hsh peer | grep -q '1 active master, 0 backup masters, 1 servers' && break; sleep 3; done
printf "create 'TestTable', {NAME => 'info0'}\nlist\n" | hsh peer | tee "$R/logs/peer-create.txt" | tail -3
log "peer up, pid $(peer_pid)"

while read -r ARM C NBB Q ROWS <&3; do
  OUTD="$R/cluster/$MODE/$ARM"
  log "===== ARM $ARM C=$C nb.batches=$NBB quota=$Q rows/client=$ROWS"
  rm -rf "${R:?}/src" "${R:?}/src-logs" "${R:?}/src-pids" "${OUTD:?}" "${R:?}/conf-src"
  mkdir -p "$R/src" "$OUTD"; cp -r "$H/conf" "$R/conf-src"
  QKV=""; [ "$Q" != "-" ] && QKV="replication.total.buffer.quota=$Q"
  site "$R/conf-src/hbase-site.xml" hbase.cluster.distributed=false "hbase.rootdir=file://$R/src/root" "hbase.tmp.dir=$R/src/tmp" \
    "hbase.zookeeper.property.dataDir=$R/src/zk" hbase.zookeeper.property.clientPort=2181 hbase.unsafe.stream.capability.enforce=false \
    hbase.wal.provider=filesystem hbase.regionserver.hlog.blocksize=4294967296 hbase.regionserver.logroll.period=86400000 \
    hbase.hregion.memstore.mslab.enabled=false replication.source.size.capacity=$C replication.source.nb.batches=$NBB $QKV
  cat >> "$R/conf-src/hbase-env.sh" <<ENV
# stage 4, order 107 (B3a source)
export JAVA_HOME=$JAVA_HOME
export HBASE_HEAPSIZE=4G
export HBASE_LOG_DIR=$R/src-logs
export HBASE_PID_DIR=$R/src-pids
export HBASE_IDENT_STRING=o107src
ENV
  printf '\n# stage 4, order 107 (A11): one DEBUG line per batch from the reader (recorded only)\nlogger.o107.name = org.apache.hadoop.hbase.replication.regionserver.ReplicationSourceWALReader\nlogger.o107.level = DEBUG\n' >> "$R/conf-src/log4j2.properties"
  cp "$R/conf-src/hbase-site.xml" "$OUTD/conf-src-hbase-site.xml"
  # ---- B3e 2.2 start
  HBASE_CONF_DIR="$R/conf-src" "$H/bin/start-hbase.sh" 2>&1 | tail -2
  python3 -I "$LIB/jvm.py" wait-http http://localhost:16010/ --timeout 120 > /dev/null || die "source not up"
  ok=0; for i in $(seq 1 40); do echo status | hsh src | grep -q '1 servers' && { ok=1; break; }; sleep 3; done
  [ $ok = 1 ] || die "source not ready"
  SP=$(src_pid); log "source up, pid $SP"; [ -n "$SP" ] || die "no source pid"
  SLOG=$(ls "$R"/src-logs/hbase-o107src-master-*.log)
  python3 -I "$LIB/jvm.py" direct $SP > /dev/null 2>&1   # starts the local JMX agent before any baseline
  # ---- B3e 2.3 table (PE, info0, one region; A7) + scope + peer (disabled)
  "$H/bin/hbase" --config "$R/conf-src" pe --nomapred --rows=1 --table=TestTable --splitPolicy=$SPLIT sequentialWrite 1 > "$OUTD/pe-create.log" 2>&1 < /dev/null || die "pe create"
  printf "alter 'TestTable', {NAME => 'info0', REPLICATION_SCOPE => '1'}\ndescribe 'TestTable'\n" | hsh src > "$OUTD/alter.txt"
  grep -oE "REPLICATION_SCOPE => '1'|DisabledRegionSplitPolicy" "$OUTD/alter.txt" | sort -u
  printf "add_peer '1', CLUSTER_KEY => 'localhost:2182:/hbase', STATE => 'DISABLED'\nlist_peers\n" | hsh src > "$OUTD/add-peer.txt"
  for i in $(seq 1 30); do grep -q "ReplicationSourceWALReaderThread : 1 inited" "$SLOG" && break; sleep 2; done
  grep -h "ReplicationSourceWALReaderThread : 1 inited" "$SLOG" | cut -c1-400 > "$OUTD/inited.txt"
  log "inited: $(grep -o 'replicationBatchSizeCapacity=.*' "$OUTD/inited.txt" | head -1)"
  [ -s "$OUTD/inited.txt" ] || die "reader not inited"
  # ---- B3e 2.4 load (A8: autoFlush, one row per WAL entry)
  log "PE start"
  "$H/bin/hbase" --config "$R/conf-src" pe --nomapred --autoFlush=true --valueSize=10240 --rows=$ROWS --table=TestTable --splitPolicy=$SPLIT sequentialWrite 4 > "$OUTD/pe.log" 2>&1 < /dev/null
  log "PE exit $?"; grep -E "Finished class|Summary" "$OUTD/pe.log" | tail -5 | cut -c1-200
  # ---- B3e 2.5 flush + quiet
  echo "flush 'TestTable'" | hsh src > /dev/null
  for i in $(seq 1 60); do st=$(echo "compaction_state 'TestTable'" | hsh src | grep -oE 'NONE|MINOR|MAJOR|MAJOR_AND_MINOR' | head -1); [ "$st" = NONE ] && break; sleep 5; done
  log "compaction_state $st"
  # ---- B3e 2.6 roll
  SN=$(ls "$R/src/root/WALs" | head -1); log "wal_roll $SN"
  echo "wal_roll '$SN'" | hsh src > "$OUTD/wal-roll.txt"; sleep 5
  ls -l "$R/src/root/WALs/$SN" > "$OUTD/wals-before.txt"
  # ---- B3e 2.7 baseline (A9: two readings 30 s apart, H0 = the second)
  log "B0 counter $(jmxread "$OUTD/jmx-b0.json")"
  python3 -I "$LIB/jvm.py" live-heap $SP --classes "$CLASSES" > "$OUTD/hist-H0a.json"; sleep 30
  python3 -I "$LIB/jvm.py" live-heap $SP --classes "$CLASSES" > "$OUTD/hist-H0.json"; log "H0 done: $(grep -o '"live_bytes": [0-9]*' "$OUTD/hist-H0.json")"
  # ---- B3e 2.8 throttle + enable
  ( while true; do echo "$(date +%s) $(jmxread "$OUTD/jmx.tmp")"; sleep 5; done ) > "$OUTD/used.tsv" 2>&1 &
  POLLER=$!
  printf "set_peer_bandwidth '1', 1024\nenable_peer '1'\nlist_peers\n" | hsh src > "$OUTD/enable-peer.txt"
  ENABLE=$(date +%s); echo "$ENABLE" > "$OUTD/enable.epoch"; log "peer enabled (epoch $ENABLE)"
  # ---- B3e 2.9 plateau: unchanged for 60 s, >0, shippedBatches == 1; timeout 600 s
  PL=NA
  for i in $(seq 1 120); do
    sleep 5
    PL=$(python3 -I - "$OUTD/used.tsv" "$ENABLE" <<'PY'
import sys
rows = [l.split() for l in open(sys.argv[1]) if len(l.split()) == 3]
rows = [(int(t), u, s) for t, u, s in rows if int(t) >= int(sys.argv[2]) and u != 'NA']
if not rows: print('NA'); sys.exit()
t_last, u_last, s_last = rows[-1]
same = [r for r in rows if r[1] == u_last]
first_same = t_last
for r in reversed(rows):
    if r[1] != u_last: break
    first_same = r[0]
print(u_last if (int(u_last) > 0 and t_last - first_same >= 60 and s_last == '1') else 'NA')
PY
)
    [ "$PL" != NA ] && break
  done
  log "plateau $PL ($(tail -1 "$OUTD/used.tsv"))"; echo "$PL" > "$OUTD/plateau.txt"
  # ---- B3e 2.10 plateau heap
  echo "flush 'TestTable'" | hsh src > /dev/null
  python3 -I "$LIB/jvm.py" live-heap $SP --classes "$CLASSES" > "$OUTD/hist-H1.json"; log "H1 done: $(grep -o '"live_bytes": [0-9]*' "$OUTD/hist-H1.json")"
  sleep $H1BWAIT
  python3 -I "$LIB/jvm.py" live-heap $SP --classes "$CLASSES" > "$OUTD/hist-H1b.json"; log "H1b done"
  sleep 6; kill $POLLER; wait $POLLER 2>/dev/null; POLLER=""
  grep -c "can't read more edits from WAL as buffer usage" "$SLOG" > "$OUTD/warn-count.txt"
  grep -m3 "can't read more edits from WAL as buffer usage" "$SLOG" | cut -c1-300 > "$OUTD/warn-first3.txt"
  grep "Read [0-9]* WAL entries eligible for replication" "$SLOG" | cut -c1-250 > "$OUTD/read-batches.txt"
  grep -E "bandwidth throttling changed|currentBandwidth=" "$SLOG" | cut -c1-300 > "$OUTD/throttle-lines.txt"
  grep -E "ERROR|Exception" "$SLOG" | grep -v "^\s*at " | cut -c1-300 | tail -20 > "$OUTD/src-errors-tail.txt"
  du -sb "$R"/src/root/WALs "$R"/src/root/oldWALs "$R"/src/root/data 2>&1 > "$OUTD/du.txt"
  python3 -I "$R/harness/check-cluster.py" "$OUTD" "$ARM" "$C" "$NBB" "$Q" | tee "$OUTD/check-cluster.out"
  stop_src
  printf "truncate 'TestTable'\n" | hsh peer > "$OUTD/peer-truncate.txt"
  mkdir -p "$OUTD/logs"; cp -a "$R"/src-logs/*.log "$R"/src-logs/*.out "$OUTD/logs/" 2>/dev/null; gzip -f "$OUTD"/logs/*.log 2>/dev/null
  rm -f "$OUTD/jmx.tmp"
  rm -rf "${R:?}/src"
done 3<<<"$ARMTAB"
teardown
python3 -I "$R/harness/check-cluster.py" --summary "$R/cluster/$MODE" | tee "$R/cluster/$MODE/summary.out"
python3 -I "$LIB/jvm.py" leftovers --ports 2181,2182,16000,16010,16020,16030,16100,16110,16120,16130 > "$R/cluster/$MODE/leftovers.json" 2>&1; log "leftovers exit $?"
log "done"
