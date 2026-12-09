#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A7), order 45, hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous.
# Adapted from order 44's cluster-run.sh (itself from order 41). Runs ON the node (pc99). Pseudo-distributed HBase 2.6.7 on the local FS:
# HBase-managed ZooKeeper, HMaster and one HRegionServer in separate JVMs started with hbase-daemon.sh --config (ssh to
# localhost fails on these nodes). Two conf dirs: conf-master (ZK + master, heap 1g, Parallel GC, no scheduler keys) and
# conf-rs (RS: FifoRpcSchedulerFactory, 8 handlers, L, default NettyRpcServer with hbase.netty.rpcserver.allocator=heap,
# byte cap, gate file; -Xms6g -Xmx6g Parallel GC, NMT summary, GC log). Every arm is a full restart on the same data dir.
# Usage: cluster-run.sh precheck | setup | instcheck | arm <NAME> | arms
#   precheck:  distribution copy, coprocessor jar, Flood classes + classpath, Flood --selftest; starts nothing.
#   setup:     one start: create table gate (family f, DisabledRegionSplitPolicy, GateObserver coprocessor); stop.
#   instcheck: instrument check before the freeze (below the limit, no claim reading): L=16, warm-up, MEM, gate on,
#              Flood 3 x 1 MiB (3 < 8 handlers), JMX samples, MEM, gate off, DRAIN MEM, stop.
#   arm NAME:  A (L=16) D (key unset: 8 x 10 = 80) B (L=320) C1 (L=100000) C2 (L=100000, byte cap 64 MiB);
#              recorded only: X (key unset, default pooled direct allocator) Z (L=0, start-up).
#   arms:      A D B C1 C2 X Z in that order.
set -uo pipefail
MODE=${1:?precheck|setup|instcheck|arm NAME|arms}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS HBASE_CLASSPATH HBASE_CONF_DIR
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-run1
HN=$R/harness
C=$R/cluster; H=$C/hbase; CM=$C/conf-master; CR=$C/conf-rs; D=$C/data; OUTB=$C/out
GATE=$C/gate
N=640; VB=1048576; HOLD=90
mkdir -p "$C" "$OUTB"
export HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-${MODE}${2:+-$2}.log
exec > >(tee -a "$LOG") 2>&1
JCMD=$JAVA_HOME/bin/jcmd
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE ${2:-} start $(ts) host $(hostname -s)"
grep -q ' o45 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o45: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-220; }
ports_busy() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; }
pidof_daemon() { cat "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid" 2>/dev/null; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
mlog() { ls "$HBASE_LOG_DIR"/hbase-*-master-*.log 2>/dev/null | head -1; }
jmx() { python3 "$HN/jmxread.py" snap; }
shell() { echo "$1" | "$H/bin/hbase" --config "$CM" shell -n 2>&1; }

site_common() {
  cat <<XML
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/root</value></property>
  <property><name>hbase.wal.dir</name><value>file://$D/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$D/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$D/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
XML
}

write_conf() {   # $1 = L (hbase.ipc.server.max.callqueue.length; "unset" = key omitted), $2 = hbase.ipc.server.max.callqueue.size, $3 = heap|default (allocator)
  rm -rf "$CM" "$CR"; mkdir -p "$CM" "$CR"
  cp -r "$H"/conf/* "$CM/"; cp -r "$H"/conf/* "$CR/"
  { echo '<?xml version="1.0"?>'; echo '<configuration>'; site_common; cat <<XML
  <property><name>hbase.catalogjanitor.interval</name><value>3600000</value></property>
  <property><name>hbase.balancer.period</name><value>3600000</value></property>
  <property><name>hbase.master.rpc.scheduler.factory.class</name><value>org.apache.hadoop.hbase.regionserver.SimpleRpcSchedulerFactory</value></property>
XML
    echo '</configuration>'; } > "$CM/hbase-site.xml"
  { echo '<?xml version="1.0"?>'; echo '<configuration>'; site_common; cat <<XML
  <property><name>hbase.region.server.rpc.scheduler.factory.class</name><value>org.apache.hadoop.hbase.regionserver.FifoRpcSchedulerFactory</value></property>
  <property><name>hbase.master.rpc.scheduler.factory.class</name><value>org.apache.hadoop.hbase.regionserver.SimpleRpcSchedulerFactory</value></property>
  <property><name>hbase.regionserver.handler.count</name><value>8</value></property>
  <property><name>hbase.ipc.server.max.callqueue.size</name><value>$2</value></property>
  <property><name>hbase.balancer.period</name><value>3600000</value></property>
  <property><name>test.gate.file</name><value>$GATE</value></property>
XML
    [ "${3:-heap}" = default ] || echo "  <property><name>hbase.netty.rpcserver.allocator</name><value>heap</value></property>"
    [ "$1" = unset ] || echo "  <property><name>hbase.ipc.server.max.callqueue.length</name><value>$1</value></property>"
    echo '</configuration>'; } > "$CR/hbase-site.xml"
  cat > "$CM/hbase-env.sh" <<ENV
# stage-4 o45 conf-master (B3a as amended A5). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=1g
export HBASE_OPTS="-XX:+UseParallelGC"
ENV
  cat > "$CR/hbase-env.sh" <<ENV
# stage-4 o45 conf-rs (B3a as amended A5). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=6g
export HBASE_OPTS="-XX:+UseParallelGC"
export HBASE_REGIONSERVER_OPTS="-Xms6g -Xmx6g -XX:+UseParallelGC -XX:NativeMemoryTracking=summary -Xloggc:\${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
ENV
  say "conf: L=$1 max.callqueue.size=$2 allocator=${3:-heap}"
}

start_all() {
  mkdir -p "$HBASE_LOG_DIR" "$HBASE_PID_DIR"; rm -f "$GATE"
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; ports_busy; return 1; }
  run "$H/bin/hbase-daemon.sh" --config "$CM" start zookeeper; sleep 3
  run "$H/bin/hbase-daemon.sh" --config "$CM" start master; sleep 3
  run "$H/bin/hbase-daemon.sh" --config "$CR" start regionserver
  local t0=$(date +%s)
  while :; do
    if grep -q 'Master has completed initialization' "$(mlog)" 2>/dev/null; then say "master initialized ($(( $(date +%s)-t0 )) s)"; break; fi
    [ $(( $(date +%s)-t0 )) -gt 300 ] && { say "NOT READY after 300 s"; return 1; }
    sleep 3
  done
  return 0
}

wait_regions() {   # $1 = minimum region count on the RS
  local t0=$(date +%s) n
  while :; do
    n=$(jmx | sed -n 's/.* regionCount=\([0-9]*\).*/\1/p')
    [ -n "$n" ] && [ "$n" -ge "$1" ] && { say "regions online: $n ($(( $(date +%s)-t0 )) s)"; break; }
    [ $(( $(date +%s)-t0 )) -gt 300 ] && { say "regions NOT online after 300 s: $n"; return 1; }
    sleep 3
  done
  sleep 5
}

waitpid_gone() { local p=$1 s=$2; for i in $(seq 1 "$s"); do kill -0 "$p" 2>/dev/null || return 0; sleep 1; done; return 1; }

stop_all() {
  local mp rp zp
  rm -f "$GATE"
  mp=$(pidof_daemon master); rp=$(pidof_daemon regionserver); zp=$(pidof_daemon zookeeper)
  say "stopping: master=$mp rs=$rp zk=$zp"
  run timeout 180 "$H/bin/hbase" --config "$CM" master stop --shutDownCluster
  for p in $rp $mp; do
    [ -n "$p" ] || continue
    waitpid_gone "$p" 180 || { say "pid $p still alive -> TERM"; kill "$p"; sleep 10; kill -9 "$p" 2>/dev/null; }
  done
  run "$H/bin/hbase-daemon.sh" --config "$CM" stop zookeeper
  [ -n "$zp" ] && { waitpid_gone "$zp" 60 || { say "zk $zp still alive -> KILL"; kill -9 "$zp"; }; }
  sleep 2
  say "java after stop:"; javas
  say "ports after stop:"; ports_busy
  return 0
}

mem() {   # $1 = label. GC.run x2, live histogram (full GC), NMT summary, VmRSS of the RS.
  local rp L=$1 Q tot b cc nmt nmtt rss
  rp=$(pidof_daemon regionserver); Q=$O/mem-$L; mkdir -p "$Q"
  $JCMD "$rp" GC.run > /dev/null; sleep 1; $JCMD "$rp" GC.run > /dev/null; sleep 1
  $JCMD "$rp" GC.class_histogram > "$Q/histogram-full.txt" 2>&1
  $JCMD "$rp" VM.native_memory summary > "$Q/nmt.txt" 2>&1
  rss=$(awk '/VmRSS/{print $2}' /proc/$rp/status)
  awk 'NR<=3 || $4=="[B" || $4=="[C" || /ServerCall|CallRunner|FifoRpcScheduler|NettyServer|PoolChunk|PooledHeapByteBuf|MutateRequest|KeyValue|ByteBuff/ || /^Total/' "$Q/histogram-full.txt" > "$Q/histogram-excerpt.txt"
  gzip -f "$Q/histogram-full.txt"
  tot=$(awk '/^Total/{print $3}' "$Q/histogram-excerpt.txt")
  b=$(awk '$4=="[B"{print $3}' "$Q/histogram-excerpt.txt" | head -1)
  cc=$(awk '$4=="[C"{print $3}' "$Q/histogram-excerpt.txt" | head -1)
  nmt=$(sed -n 's/.*- *Internal (reserved=[0-9]*KB, committed=\([0-9]*\)KB).*/\1/p' "$Q/nmt.txt" | head -1)
  nmtt=$(sed -n 's/^Total: reserved=[0-9]*KB, committed=\([0-9]*\)KB.*/\1/p' "$Q/nmt.txt" | head -1)
  echo "MEM $L epoch=$(date +%s.%3N) histTotal=$tot bytesB=$b charsC=$cc nmtInternalKB=$nmt nmtTotalKB=$nmtt vmrssKB=$rss" | tee -a "$O/mem.txt"
  echo "$(jmx) label=$L" | tee -a "$O/jmx-points.txt"
}

start_sampler() { ( exec python3 "$HN/jmxread.py" --loop 1 ) > "$O/samples.txt" 2>&1 & SAMPLER=$!; say "sampler pid $SAMPLER"; }
stop_sampler() { kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; say "sampler stopped"; }
mark() { echo "MARK $1 epoch=$(date +%s.%3N)" | tee -a "$O/marks.txt"; }

qfill() {   # $1 = label, then N valueBytes prefix hold; foreground
  local L=$1; shift
  java -Xmx2g -XX:MaxDirectMemorySize=4g -cp "$(cat "$C/flood.cp")" o45.Flood "$@" > "$O/flood-$L.out" 2>&1
  local rc=$?; echo "FLOODRUN $L rc=$rc args=[$*]" | tee -a "$O/marks.txt"
  grep -E '^FLOOD (SENT|FINAL|firstLen|firstBytes|firstOther|location)' "$O/flood-$L.out" | cut -c1-300
  return $rc
}
qfill_bg() { local L=$1; shift; ( exec java -Xmx2g -XX:MaxDirectMemorySize=4g -cp "$(cat "$C/flood.cp")" o45.Flood "$@" ) > "$O/flood-$L.out" 2>&1 & echo $!; }
qline() { grep -E '^FLOOD (HOLD|SENT)' "$O/flood-$1.out" | tail -1; }
sleep_until() { local w; w=$(python3 -c "import time;print(max(0.0,$1-time.time()))"); sleep "$w"; }

validity() {   # $1 = expected L
  local rp; rp=$(pidof_daemon regionserver)
  tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|UseParallel|UseG1|UseConc|NativeMemory' | tr '\n' ' ' | tee "$O/rs-cmdline.txt"; echo
  grep -h 'Using FifoRpcScheduler as user call queue' "$(rslog)" | tee "$O/rs-scheduler.txt"
  grep -hE 'Creating org.apache.hadoop.hbase.ipc.[A-Za-z]*RpcServer|for buffer allocation' "$(rslog)" | cut -c1-200 | tee "$O/rs-rpcserver.txt"
  curl -s http://localhost:16030/conf > "$O/rs-conf.xml"
  for k in hbase.ipc.server.max.callqueue.length hbase.region.server.rpc.scheduler.factory.class hbase.regionserver.handler.count \
           hbase.ipc.server.max.callqueue.size hbase.rpc.server.impl hbase.netty.rpcserver.allocator test.gate.file; do
    grep -oE "<name>$k</name><value>[^<]*</value>" "$O/rs-conf.xml" | head -1 || echo "$k ABSENT"
  done | tee "$O/rs-conf-keys.txt"
  local alloc='HeapByteBufAllocator for buffer allocation'; [ "${2:-heap}" = default ] && alloc='PooledByteBufAllocator for buffer allocation'
  grep -q "Using FifoRpcScheduler as user call queue; handlerCount=8; maxQueueLength=$1\$" "$O/rs-scheduler.txt" \
    && grep -q 'NettyRpcServer' "$O/rs-rpcserver.txt" && grep -q "$alloc" "$O/rs-rpcserver.txt" && say "VALID config L=$1 allocator=${2:-heap}" || say "INVALID config (expected L=$1 allocator=${2:-heap})"
}

boot_arm() {   # $1 = arm label, $2 = L (or unset), $3 = max.callqueue.size, $4 = expected effective L, $5 = heap|default
  export HBASE_LOG_DIR=$OUTB/$1; O=$HBASE_LOG_DIR
  rm -rf "$O"; mkdir -p "$O"
  write_conf "$2" "$3" "${5:-heap}"
  cp "$CM/hbase-site.xml" "$O/conf-master-hbase-site.xml"; cp "$CR/hbase-site.xml" "$O/conf-rs-hbase-site.xml"; cp "$CR/hbase-env.sh" "$O/conf-rs-hbase-env.sh"
  start_all || return 1
  wait_regions 3 || return 1
  validity "$4" "${5:-heap}"
  # discarded warm-up (gate absent), sequential: 20 x 1 KiB and 3 x 1 MiB puts must all succeed
  qfill warm1 20 1024 "W$1a-" -1; qfill warm2 3 $VB "W$1b-" -1
  grep -q 'FINAL.* ok=20 ' "$O/flood-warm1.out" && grep -q 'FINAL.* ok=3 ' "$O/flood-warm2.out" && say "warm-up OK" || say "WARM-UP FAILED"
  sleep 15
  return 0
}

arm_std() {   # $1 label, $2 L (or unset), $3 max.callqueue.size, $4 expected effective L, $5 heap|default
  local A=$1 t0 qp
  say "##### ARM $A L=$2 (effective $4) size=$3 allocator=${5:-heap} valueBytes=$VB N=$N hold=$HOLD"
  boot_arm "$A" "$2" "$3" "$4" "${5:-heap}" || { stop_all; return 1; }
  start_sampler
  mem B0; mark B0
  touch "$GATE"; mark GATE_ON
  t0=$(date +%s.%3N); qp=$(qfill_bg main "$N" "$VB" "$A-" "$HOLD"); mark QFILL_START; say "qfill pid $qp"
  sleep_until "$t0 + 20"; mark WIN_BEGIN; say "t+20: $(qline main)"
  sleep_until "$t0 + 40"; mem P; say "t+40: $(qline main)"
  sleep_until "$t0 + 70"; mem P2; say "t+70: $(qline main)"
  sleep_until "$t0 + 90"; say "t+90: $(qline main)"; mark WIN_END; rm -f "$GATE"; mark GATE_OFF
  for i in $(seq 1 600); do kill -0 "$qp" 2>/dev/null || break; sleep 1; done
  kill -0 "$qp" 2>/dev/null && { say "qfill still alive after 600 s -> kill"; kill "$qp"; }
  wait "$qp" 2>/dev/null; mark QFILL_EXIT
  grep -E '^FLOOD (FINAL|firstLen|firstBytes|firstOther)' "$O/flood-main.out" | cut -c1-300
  sleep 15; mem DRAIN
  stop_sampler
  cp "$(rslog)" "$O/rs.log.copy" 2>/dev/null
  stop_all
}

arm_z() {   # recorded only (A7): L=0 -> the RS is expected to fail at start with IllegalArgumentException (line 63)
  export HBASE_LOG_DIR=$OUTB/Z; O=$HBASE_LOG_DIR
  rm -rf "$O"; mkdir -p "$O"
  say "##### ARM Z L=0 (recorded only)"
  write_conf 0 2147483648 heap
  cp "$CR/hbase-site.xml" "$O/conf-rs-hbase-site.xml"
  mkdir -p "$HBASE_LOG_DIR" "$HBASE_PID_DIR"; rm -f "$GATE"
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  run "$H/bin/hbase-daemon.sh" --config "$CM" start zookeeper; sleep 3
  run "$H/bin/hbase-daemon.sh" --config "$CM" start master; sleep 3
  run "$H/bin/hbase-daemon.sh" --config "$CR" start regionserver; sleep 2
  local rp; rp=$(pidof_daemon regionserver); say "Z: RS pid $rp"
  local t0=$(date +%s)
  while [ $(( $(date +%s)-t0 )) -lt 120 ]; do kill -0 "$rp" 2>/dev/null || break; sleep 3; done
  if kill -0 "$rp" 2>/dev/null; then say "Z: RS pid $rp ALIVE after $(( $(date +%s)-t0 )) s"; else say "Z: RS pid $rp EXITED after $(( $(date +%s)-t0 )) s"; fi
  grep -hE 'IllegalArgumentException|ArrayBlockingQueue|FifoRpcScheduler|ABORTING|Aborting|STOPPED' "$(rslog)" 2>/dev/null | cut -c1-300 | head -20 | tee "$O/z-rs-log-excerpt.txt"
  grep -h -A3 'IllegalArgumentException' "$(rslog)" "$O"/*.out 2>/dev/null | grep -E 'at java.util.concurrent.ArrayBlockingQueue|at org.apache.hadoop.hbase.ipc.FifoRpcScheduler' | sort -u | head -5 | tee -a "$O/z-rs-log-excerpt.txt"
  cp "$(rslog)" "$O/rs.log.copy" 2>/dev/null
  stop_all
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  mkdir -p "$C/cp/cls"
  write_conf 16 2147483648
  local HCP; HCP=$("$H/bin/hbase" --config "$CM" --internal-classpath classpath)
  run javac -source 8 -target 8 -cp "$HCP" -d "$C/cp/cls" "$HN/o45/GateObserver.java" "$HN/o45/Flood.java"
  run jar cf "$H/lib/o45-gate.jar" -C "$C/cp/cls" o45/GateObserver.class
  jar tf "$H/lib/o45-gate.jar"
  echo "$(ls "$H"/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')$C/cp/cls:$HCP" > "$C/flood.cp"
  java -cp "$(cat "$C/flood.cp")" o45.Flood --selftest | tee "$C/flood-selftest.txt"
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -h /mydata | tail -1
}

setup() {
  export HBASE_LOG_DIR=$OUTB/setup; O=$HBASE_LOG_DIR
  rm -rf "$D" "$O"; mkdir -p "$D" "$O"
  write_conf 16 2147483648
  start_all || { stop_all; return 1; }
  wait_regions 2 || { stop_all; return 1; }
  shell "create 'gate', {NAME => 'f'}, {METADATA => {'SPLIT_POLICY' => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}}
alter 'gate', METHOD => 'table_att', 'coprocessor' => '|o45.GateObserver|1001|'
balance_switch false
describe 'gate'
list" | tee "$O/shell-create.out"
  sleep 5; jmx
  stop_all
}

instcheck() {
  local t0 qp
  boot_arm instcheck 16 2147483648 16 || { stop_all; return 1; }
  start_sampler
  mem B0; mark B0
  touch "$GATE"; mark GATE_ON
  t0=$(date +%s.%3N); qp=$(qfill_bg main 3 $VB IC- 30); mark QFILL_START
  sleep_until "$t0 + 20"; mark WIN_BEGIN; mem P; say "t+20: $(qline main)"
  sleep_until "$t0 + 30"; mark WIN_END; rm -f "$GATE"; mark GATE_OFF
  for i in $(seq 1 120); do kill -0 "$qp" 2>/dev/null || break; sleep 1; done; wait "$qp" 2>/dev/null; mark QFILL_EXIT
  grep -E '^FLOOD (FINAL|firstOther)' "$O/flood-main.out"
  sleep 10; mem DRAIN
  stop_sampler
  tail -3 "$O/samples.txt"
  cp "$(rslog)" "$O/rs.log.copy" 2>/dev/null
  stop_all
}

case $MODE in
  precheck) precheck ;;
  setup) setup ;;
  instcheck) instcheck ;;
  arm)
    case ${2:?arm name} in
      A) arm_std A 16 2147483648 16 ;;
      D) arm_std D unset 2147483648 80 ;;
      B) arm_std B 320 2147483648 320 ;;
      C1) arm_std C1 100000 2147483648 100000 ;;
      C2) arm_std C2 100000 67108864 100000 ;;
      X) arm_std X unset 2147483648 80 default ;;
      Z) arm_z ;;
      *) echo "unknown arm $2"; exit 2 ;;
    esac ;;
  arms)
    for a in A D B C1 C2 X Z; do "$0" arm "$a"; done ;;
esac
say "final java:"; javas
echo "=== cluster-run.sh $MODE ${2:-} end $(ts)"
