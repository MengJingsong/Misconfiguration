#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A9, 2026-12-10), order 79,
# hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent--autonomous.
# Runs ON the node (pc82). Usage: cluster-run.sh <phase> <step> [args]
#   phase = instcheck | main (output under $R/cluster/<phase>/)
#   steps: setup | S <F> <X> | load | R <case> | stop
#     setup : distribution copy (once) + tuner jar in its lib/, conf-base, start ZooKeeper and HMaster (conf-base)
#     S F X : Phase S boot: RS with the free-heap key for F (0 -> "0", 10 -> "210m", 20 -> unset, 30 -> "620m"),
#             memstore/bc 0.30, ranges ms [0.30, X], bc [0.30, 0.30]; observe 90 s; stop
#     load  : RS with the R-F10 conf; PE sequentialWrite 4 x 200,000 rows x 2,000 B (presplit 4, split disabled);
#             flush + major_compact; wait compaction NONE; stop RS
#     R case: case in F0 F10 F20 F30 ctl1 base; RS restart with the case conf; T0 = 'Starting, tuneOn' line;
#             wait the 4 TestTable regions; at T0+30 s capacity (JMX) + log counts; histogram W (discarded),
#             histogram pre; 1-s JMX poll; PE randomRead 4 x 200,000; poll 15 s more; histogram post; stop RS
#     stop  : stop master and ZooKeeper; leftovers
# Ports 22181/26000/26010/26020/26030. HBASE_OPTS=-XX:+UseG1GC for every JVM (so bin/hbase adds no CMS);
# RS -Xms2g -Xmx2g; master/ZK/clients HBASE_HEAPSIZE=1g.
set -uo pipefail
PHASE=${1:?phase}; STEP=${2:?step}; shift 2
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_CONF_DIR HBASE_LOG_DIR HBASE_PID_DIR
R=/mydata/jingsong-s4-hbase/hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent-run1
H=$R/harness; HB=$R/hbase; LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
P=$R/cluster/$PHASE
PORTS=22181,26000,26010,26020,26030
JV() { python3 "$LIB/jvm.py" "$@"; }
mkdir -p "$P"
exec > >(tee -a "$P/cluster-run.log") 2>&1
echo "=== cluster-run.sh $PHASE $STEP $* start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o79 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o79"; exit 3; }
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

prop() { echo "  <property><name>$1</name><value>$2</value></property>"; }
mkconf() {   # $1 dir, $2 F (0|10|20|30|base), $3 log dir; rest = extra name=value pairs
  local D=$1 F=$2 LD=$3; shift 3
  rm -rf "$D"; mkdir -p "$D" "$LD"
  cp "$HB"/conf/* "$D/"
  { echo '<?xml version="1.0"?>'; echo '<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>'; echo '<configuration>'
    prop hbase.cluster.distributed true
    prop hbase.rootdir "file://$P/hbase"
    prop hbase.tmp.dir "$P/tmp"
    prop hbase.zookeeper.quorum localhost
    prop hbase.zookeeper.property.clientPort 22181
    prop hbase.zookeeper.property.dataDir "$P/zk"
    prop hbase.master.port 26000
    prop hbase.master.info.port 26010
    prop hbase.regionserver.port 26020
    prop hbase.regionserver.info.port 26030
    prop hbase.unsafe.stream.capability.enforce false
    prop hbase.wal.provider filesystem
    case $F in
      0) prop hbase.regionserver.free.heap.min.memory.size 0 ;;
      10) prop hbase.regionserver.free.heap.min.memory.size 210m ;;
      30) prop hbase.regionserver.free.heap.min.memory.size 620m ;;
      *) : ;;   # 20 / base / none: unset (default 0.2)
    esac
    for kv in "$@"; do prop "${kv%%=*}" "${kv#*=}"; done
    echo '</configuration>'; } > "$D/hbase-site.xml"
  cat >> "$D/hbase-env.sh" <<ENV

# order 79 (B3a as amended A5)
export JAVA_HOME=$JAVA_HOME
export HBASE_MANAGES_ZK=true
export HBASE_LOG_DIR=$LD
export HBASE_PID_DIR=$P/pids
export HBASE_HEAPSIZE=1g
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC"
ENV
}
rsconf() {   # $1 = case dir; $2 = F; rest = extra
  local A=$1; shift
  mkconf "$A/conf-rs" "$1" "$A/logs" "${@:2}"
  grep -E 'free.heap|memstore.size|block.cache.size|tuner|o79' "$A/conf-rs/hbase-site.xml"
}
rspid() { cat "$P"/pids/hbase-*-regionserver.pid 2>/dev/null; }
rslog() { ls "$1"/logs/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
stoprs() {   # $1 case dir
  local A=$1 RP; RP=$(rspid)
  [ -n "$RP" ] && kill -0 "$RP" 2>/dev/null || { echo "RS not running"; rm -f "$P"/pids/hbase-*-regionserver.pid; return 0; }
  "$HB/bin/hbase-daemon.sh" --config "$A/conf-rs" stop regionserver > "$A/stop-rs.out" 2>&1
  JV wait-exit "$RP" --timeout 180 >/dev/null; kill -0 "$RP" 2>/dev/null && { echo "kill RS $RP"; kill "$RP"; sleep 10; kill -9 "$RP" 2>/dev/null; }
  rm -f "$P"/pids/hbase-*-regionserver.pid
  echo "RS $RP stopped epoch $(date +%s.%N)"
}
startrs() {   # $1 case dir -> sets RPID, RL
  local A=$1
  rm -f "$P"/pids/hbase-*-regionserver.pid
  "$HB/bin/hbase-daemon.sh" --config "$A/conf-rs" start regionserver > "$A/start-rs.out" 2>&1
  for i in $(seq 1 30); do RPID=$(rspid); [ -n "$RPID" ] && RL=$(rslog "$A") && [ -n "$RL" ] && break; sleep 1; done
  echo "RS pid=$RPID log=$RL start epoch $(date +%s.%N)"
  echo "RS args: $(ps -o args= -p "$RPID" | tr ' ' '\n' | grep -E '^-Xm|UseG1|UseConcMark|UseParallel' | sort -u | tr '\n' ' ')"
}
mark() { echo "MARK $1 $(date +%s.%N) $(wc -l < "$RL" 2>/dev/null || echo 0)" | tee -a "$A/marks.txt"; }
heapmax() { JV jmx "$RPID" java.lang:type=Memory HeapMemoryUsage > "$A/heap-mxbean.json" 2>&1; tr -d '\n' < "$A/heap-mxbean.json" | cut -c1-300; echo; }

case $STEP in
setup)
  J=$(ps -eo user,comm | awk -v u="$USER" '$1==u && $2=="java"'); [ -n "$J" ] && { echo "java of $USER running before start"; ps -u "$USER" -o pid,cmd; exit 3; }
  ss -ltn | grep -E ":(22181|26000|26010|26020|26030)\b" && { echo "port busy"; exit 3; }
  [ -e "$P/hbase" ] && { echo "$P/hbase exists"; exit 2; }
  if [ ! -x "$HB/bin/hbase" ]; then cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$HB" || exit 3; fi
  if [ ! -f "$HB/lib/o79-tuner.jar" ]; then
    mkdir -p "$R/tuner/classes"
    CP=$("$HB/bin/hbase" --internal-classpath classpath 2>/dev/null)
    javac -cp "$CP" -d "$R/tuner/classes" "$H/tuner/o79/FixedProposalTuner.java" || { echo "tuner compile failed"; exit 3; }
    jar cf "$HB/lib/o79-tuner.jar" -C "$R/tuner/classes" . || exit 3
  fi
  sha256sum "$HB/lib/o79-tuner.jar" "$H/tuner/o79/FixedProposalTuner.java"
  df -h /mydata | tail -1
  mkdir -p "$P"/{hbase,tmp,zk,pids}
  mkconf "$P/conf-base" base "$P/logs-base"
  "$HB/bin/hbase-daemon.sh" --config "$P/conf-base" start zookeeper
  JV wait-port localhost 22181 --timeout 60 || echo "zk port not up"
  "$HB/bin/hbase-daemon.sh" --config "$P/conf-base" start master
  JV wait-port localhost 26010 --timeout 120 || echo "master UI not up"
  echo "zk pid $(cat "$P"/pids/hbase-*-zookeeper.pid) master pid $(cat "$P"/pids/hbase-*-master.pid)"
  ;;
S)
  F=${1:?F}; X=${2:?X}; A=$P/S-F$F-X$X; [ -e "$A" ] && { echo "$A exists"; exit 2; }; mkdir -p "$A"
  rsconf "$A" "$F" hbase.regionserver.global.memstore.size=0.30 hfile.block.cache.size=0.30 \
    hbase.regionserver.global.memstore.size.min.range=0.30 hbase.regionserver.global.memstore.size.max.range=$X \
    hfile.block.cache.size.min.range=0.30 hfile.block.cache.size.max.range=0.30
  startrs "$A"; mark started
  EXIT=""; for i in $(seq 1 90); do sleep 1; kill -0 "$RPID" 2>/dev/null || { EXIT=$(date +%s.%N); break; }; done
  [ -z "$EXIT" ] && sleep 2
  if kill -0 "$RPID" 2>/dev/null; then ALIVE=yes; else ALIVE=no; fi
  mark observed
  echo "alive90=$ALIVE exit_epoch=${EXIT:-none}" | tee "$A/state.txt"
  if [ $ALIVE = yes ]; then heapmax; JV http-jmx http://localhost:26010/jmx 'Hadoop:service=HBase,name=Master,sub=Server' > "$A/master-server.json" 2>&1
     grep -o '"numRegionServers": [0-9]*' "$A/master-server.json"; fi
  stoprs "$A"
  cp "$RL" "$A/rs.log.copy"
  grep -E 'exceeds the allowed heap usage|Region server startup failed|Unhandled|ABORTING|Starting, tuneOn|RegionServer heap memory allocation is invalid' "$A/rs.log.copy" | cut -c1-400 | tee "$A/key-lines.txt"
  ;;
load)
  A=$P/load; [ -e "$A" ] && { echo "$A exists"; exit 2; }; mkdir -p "$A"
  rsconf "$A" 10 hbase.regionserver.global.memstore.size=0.30 hfile.block.cache.size=0.30 \
    hbase.regionserver.global.memstore.size.min.range=0.10 hbase.regionserver.global.memstore.size.max.range=0.50 \
    hfile.block.cache.size.min.range=0.10 hfile.block.cache.size.max.range=0.50 \
    hbase.regionserver.heapmemory.tuner.class=o79.FixedProposalTuner hbase.regionserver.heapmemory.tuner.period=5000 \
    o79.tuner.memstore=0.30 o79.tuner.blockcache=0.50
  startrs "$A"; mark started
  ML=$(ls "$P"/logs-base/hbase-*-master-*.log)
  JV wait-log "$ML" 'Master has completed initialization' --timeout 300 || echo "master not initialized"
  mark master-init
  echo "--- PE load start epoch $(date +%s.%N)"
  "$HB/bin/hbase" --config "$P/conf-base" pe --nomapred --presplit=4 \
     --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy \
     --rows=200000 --valueSize=2000 --compress=NONE --blockEncoding=NONE sequentialWrite 4 > "$A/pe-load.out" 2>&1
  echo "--- PE load rc=$? end epoch $(date +%s.%N)"; grep -E 'Finished|Summary|Exception' "$A/pe-load.out" | head -8
  mark pe-load-end
  "$HB/bin/hbase" --config "$P/conf-base" shell -n "$H/flush-compact.rb" > "$A/shell-flush-compact.out" 2>&1; echo "flush+compact rc=$?"
  sleep 10
  for i in $(seq 1 60); do
    "$HB/bin/hbase" --config "$P/conf-base" shell -n "$H/compaction-state.rb" > "$A/shell-cstate.out" 2>&1
    S=$(grep -oE '^(NONE|MINOR|MAJOR|MAJOR_AND_MINOR)$' "$A/shell-cstate.out" | head -1); echo "compaction_state=$S epoch $(date +%s)"
    [ "$S" = NONE ] && break; sleep 10
  done
  mark compact-done
  du -sh "$P/hbase/data/default/TestTable" 2>/dev/null
  find "$P/hbase/data/default/TestTable" -path '*/info0/*' -type f -printf '%s %p\n' 2>/dev/null | sort -k2 | tee "$A/hfiles.txt"
  stoprs "$A"
  cp "$RL" "$A/rs.log.copy"
  ;;
R)
  C=${1:?case}; A=$P/R-$C; [ -e "$A" ] && { echo "$A exists"; exit 2; }; mkdir -p "$A"
  BASEK=(hbase.regionserver.global.memstore.size=0.30 hfile.block.cache.size=0.30)
  RANGE=(hbase.regionserver.global.memstore.size.min.range=0.10 hbase.regionserver.global.memstore.size.max.range=0.50
         hfile.block.cache.size.min.range=0.10 hfile.block.cache.size.max.range=0.50
         hbase.regionserver.heapmemory.tuner.class=o79.FixedProposalTuner hbase.regionserver.heapmemory.tuner.period=5000
         o79.tuner.memstore=0.30)
  case $C in
    F0) rsconf "$A" 0 "${BASEK[@]}" "${RANGE[@]}" o79.tuner.blockcache=0.50 ;;
    F10) rsconf "$A" 10 "${BASEK[@]}" "${RANGE[@]}" o79.tuner.blockcache=0.50 ;;
    F20) rsconf "$A" 20 "${BASEK[@]}" "${RANGE[@]}" o79.tuner.blockcache=0.50 ;;
    F30) rsconf "$A" 30 "${BASEK[@]}" "${RANGE[@]}" o79.tuner.blockcache=0.50 ;;
    ctl1) rsconf "$A" 30 "${BASEK[@]}" "${RANGE[@]}" o79.tuner.blockcache=0.40 ;;
    base) rsconf "$A" 20 "${BASEK[@]}" ;;
    *) echo "unknown case $C"; exit 2 ;;
  esac
  startrs "$A"; mark started
  JV wait-log "$RL" 'HeapMemoryManager.*Starting, tuneOn' --timeout 180 || echo "NO Starting line"
  T0=$(date +%s.%N); mark T0
  JV direct "$RPID" > "$A/attach-warmup.json" 2>&1; echo "attach warm-up rc=$?"
  for i in $(seq 1 180); do n=$(grep -c 'Opened TestTable,' "$RL"); [ "$n" -ge 4 ] && break; sleep 1; done
  echo "TestTable regions opened: $(grep -c 'Opened TestTable,' "$RL")"; mark regions-open
  W=$(python3 -c "import time;print(max(0.0, $T0 + 30 - time.time()))"); sleep "$W"
  mark window-end
  JV jmx "$RPID" 'Hadoop:service=HBase,name=RegionServer,sub=Server' blockCacheSize blockCacheFreeSize blockCacheEvictionCount memStoreHeapSize regionCount > "$A/cap.json" 2>&1
  tr -d '\n' < "$A/cap.json"; echo
  heapmax
  head -n "$(awk '$2=="window-end"{print $4}' "$A/marks.txt")" "$RL" > "$A/rs-window.log"
  echo "window: exceeds=$(grep -c 'from HeapMemoryTuner exceeds' "$A/rs-window.log") setting=$(grep -c 'Setting block cache heap size to' "$A/rs-window.log") alarm=$(grep -c 'above heap occupancy alarm' "$A/rs-window.log") $(grep -o 'Starting, tuneOn=[a-z]*' "$A/rs-window.log")"
  HEAP() { echo "--- live-heap $1 epoch $(date +%s.%N)"; JV live-heap "$RPID" --classes 'org.apache.hadoop.hbase.io.hfile.LruCachedBlock,org.apache.hadoop.hbase.io.hfile.ExclusiveMemHFileBlock,org.apache.hadoop.hbase.io.hfile.SharedMemHFileBlock,[B' > "$A/heap-$1.json"; tr -d '\n ' < "$A/heap-$1.json" | cut -c1-400; echo; mark "heap-$1"; }
  HEAP W
  HEAP pre
  setsid python3 "$LIB/jvm.py" poll "$RPID" 1000 1500 \
    'Hadoop:service=HBase,name=RegionServer,sub=Server#blockCacheSize' \
    'Hadoop:service=HBase,name=RegionServer,sub=Server#blockCacheFreeSize' \
    'Hadoop:service=HBase,name=RegionServer,sub=Server#blockCacheEvictionCount' \
    'Hadoop:service=HBase,name=RegionServer,sub=Server#memStoreHeapSize' > "$A/poll.tsv" 2> "$A/poll.err" < /dev/null &
  PP=$!
  sleep 3; mark pe-start
  "$HB/bin/hbase" --config "$P/conf-base" pe --nomapred --rows=200000 randomRead 4 > "$A/pe-read.out" 2>&1
  echo "--- PE read rc=$? epoch $(date +%s.%N)"; grep -E 'Finished|Summary|Exception' "$A/pe-read.out" | head -8
  mark pe-end
  sleep 15
  kill -- -"$PP" 2>/dev/null; sleep 1; kill -9 -- -"$PP" 2>/dev/null; wait "$PP" 2>/dev/null
  mark poll-end
  echo "poll rows: $(wc -l < "$A/poll.tsv")"
  HEAP post
  stoprs "$A"
  cp "$RL" "$A/rs.log.copy"
  grep -E 'Starting, tuneOn|from HeapMemoryTuner exceeds|Setting block cache heap size|above heap occupancy alarm|below the heap occupancy alarm' "$A/rs.log.copy" | cut -c1-300 > "$A/hmm-lines.txt"
  echo "hmm lines: $(wc -l < "$A/hmm-lines.txt")"
  ;;
stop)
  A=$P; RL=/dev/null
  stoprs "$P/load" >/dev/null 2>&1
  MP=$(cat "$P"/pids/hbase-*-master.pid 2>/dev/null); ZP=$(cat "$P"/pids/hbase-*-zookeeper.pid 2>/dev/null)
  "$HB/bin/hbase-daemon.sh" --config "$P/conf-base" stop master > "$P/stop-master.out" 2>&1
  [ -n "$MP" ] && { JV wait-exit "$MP" --timeout 120 >/dev/null; kill -0 "$MP" 2>/dev/null && { kill "$MP"; sleep 10; kill -9 "$MP" 2>/dev/null; }; }
  "$HB/bin/hbase-daemon.sh" --config "$P/conf-base" stop zookeeper > "$P/stop-zk.out" 2>&1
  [ -n "$ZP" ] && { JV wait-exit "$ZP" --timeout 60 >/dev/null; kill -0 "$ZP" 2>/dev/null && { kill "$ZP"; sleep 5; kill -9 "$ZP" 2>/dev/null; }; }
  sleep 3
  JV leftovers --ports "$PORTS" --ignore "cluster-run.sh|chain.sh|tee -a|until grep|sleep " > "$P/leftovers.json" 2>&1; echo "leftovers rc=$?"
  cat "$P/leftovers.json" | head -20
  ;;
*) echo "unknown step $STEP"; exit 2 ;;
esac
echo "=== cluster-run.sh $PHASE $STEP $* end $(date '+%F %T %Z') epoch $(date +%s)"
