#!/usr/bin/env bash
# Cluster tier (B3 as amended A4-A6), order 44, hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength--autonomous.
# Adapted from order 41's cluster-run.sh. Runs ON the node (pc72). Pseudo-distributed HBase 2.6.7 on the local FS:
# HBase-managed ZooKeeper, HMaster and one HRegionServer in separate JVMs started with hbase-daemon.sh --config (ssh to
# localhost fails on these nodes). Two conf dirs: conf-master (ZK + master, heap 1g, Parallel GC, no scheduler keys) and
# conf-rs (RS: FifoRpcSchedulerFactory, 4 handlers, L, SimpleRpcServer, allocator pool off, byte cap, gate file;
# -Xms3g -Xmx3g Parallel GC, NMT summary, GC log). Every arm is a full restart on the same data dir.
# Usage: cluster-run.sh precheck | setup | instcheck | arm <NAME> | arms
#   precheck:  distribution copy, coprocessor jar, QFill classes + classpath, QFill --selftest; starts nothing.
#   setup:     one start: create table qtest (family f, DisabledRegionSplitPolicy, gate coprocessor); stop.
#   instcheck: instrument check before the freeze (below the limit, no claim reading): L=16, warm-up, MEM, gate on,
#              QFill 3 x 4 MiB (3 < H), JMX samples, MEM, gate off, DRAIN MEM, stop.
#   arm NAME:  A (L=16) D (key unset: 4 x 10 = 40) B (L=48) C (L=96) C1 (L=1000) C2 (L=1000, byte cap 128 MiB).
#   arms:      all six in that order.
set -uo pipefail
MODE=${1:?precheck|setup|instcheck|arm NAME|arms}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS HBASE_CLASSPATH HBASE_CONF_DIR
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength-run1
HN=$R/harness
C=$R/cluster; H=$C/hbase; CM=$C/conf-master; CR=$C/conf-rs; D=$C/data; OUTB=$C/out
GATE=$C/gate
N=128; VB=4194304; HOLD=90
mkdir -p "$C" "$OUTB"
export HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-${MODE}${2:+-$2}.log
exec > >(tee -a "$LOG") 2>&1
JCMD=$JAVA_HOME/bin/jcmd
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE ${2:-} start $(ts) host $(hostname -s)"
grep -q ' o44 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o44: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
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

write_conf() {   # $1 = L (hbase.ipc.server.max.callqueue.length; "unset" = key omitted), $2 = hbase.ipc.server.max.callqueue.size
  rm -rf "$CM" "$CR"; mkdir -p "$CM" "$CR"
  cp -r "$H"/conf/* "$CM/"; cp -r "$H"/conf/* "$CR/"
  { echo '<?xml version="1.0"?>'; echo '<configuration>'; site_common; cat <<XML
  <property><name>hbase.catalogjanitor.interval</name><value>3600000</value></property>
  <property><name>hbase.balancer.period</name><value>3600000</value></property>
XML
    echo '</configuration>'; } > "$CM/hbase-site.xml"
  { echo '<?xml version="1.0"?>'; echo '<configuration>'; site_common; cat <<XML
  <property><name>hbase.region.server.rpc.scheduler.factory.class</name><value>org.apache.hadoop.hbase.regionserver.FifoRpcSchedulerFactory</value></property>
  <property><name>hbase.regionserver.handler.count</name><value>4</value></property>
  <property><name>hbase.ipc.server.max.callqueue.size</name><value>$2</value></property>
  <property><name>hbase.rpc.server.impl</name><value>org.apache.hadoop.hbase.ipc.SimpleRpcServer</value></property>
  <property><name>hbase.server.allocator.pool.enabled</name><value>false</value></property>
  <property><name>test.gate.file</name><value>$GATE</value></property>
XML
    [ "$1" = unset ] || echo "  <property><name>hbase.ipc.server.max.callqueue.length</name><value>$1</value></property>"
    echo '</configuration>'; } > "$CR/hbase-site.xml"
  cat > "$CM/hbase-env.sh" <<ENV
# stage-4 o44 conf-master (B3a as amended A4). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=1g
export HBASE_OPTS="-XX:+UseParallelGC"
ENV
  cat > "$CR/hbase-env.sh" <<ENV
# stage-4 o44 conf-rs (B3a as amended A4). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=3g
export HBASE_OPTS="-XX:+UseParallelGC"
export HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g -XX:+UseParallelGC -XX:NativeMemoryTracking=summary -Xloggc:\${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
ENV
  say "conf: L=$1 max.callqueue.size=$2"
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
  local rp L=$1 Q tot b nmt nmtt rss
  rp=$(pidof_daemon regionserver); Q=$O/mem-$L; mkdir -p "$Q"
  $JCMD "$rp" GC.run > /dev/null; sleep 1; $JCMD "$rp" GC.run > /dev/null; sleep 1
  $JCMD "$rp" GC.class_histogram > "$Q/histogram-full.txt" 2>&1
  $JCMD "$rp" VM.native_memory summary > "$Q/nmt.txt" 2>&1
  rss=$(awk '/VmRSS/{print $2}' /proc/$rp/status)
  awk 'NR<=3 || $4=="[B" || /ServerCall|CallRunner|FifoRpcScheduler|SimpleServer|MutateRequest|KeyValue|ByteBuff/ || /^Total/' "$Q/histogram-full.txt" > "$Q/histogram-excerpt.txt"
  gzip -f "$Q/histogram-full.txt"
  tot=$(awk '/^Total/{print $3}' "$Q/histogram-excerpt.txt")
  b=$(awk '$4=="[B"{print $3}' "$Q/histogram-excerpt.txt" | head -1)
  nmt=$(sed -n 's/.*- *Internal (reserved=[0-9]*KB, committed=\([0-9]*\)KB).*/\1/p' "$Q/nmt.txt" | head -1)
  nmtt=$(sed -n 's/^Total: reserved=[0-9]*KB, committed=\([0-9]*\)KB.*/\1/p' "$Q/nmt.txt" | head -1)
  echo "MEM $L epoch=$(date +%s.%3N) histTotal=$tot bytesB=$b nmtInternalKB=$nmt nmtTotalKB=$nmtt vmrssKB=$rss" | tee -a "$O/mem.txt"
  echo "$(jmx) label=$L" | tee -a "$O/jmx-points.txt"
}

start_sampler() { ( exec python3 "$HN/jmxread.py" --loop 1 ) > "$O/samples.txt" 2>&1 & SAMPLER=$!; say "sampler pid $SAMPLER"; }
stop_sampler() { kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; say "sampler stopped"; }
mark() { echo "MARK $1 epoch=$(date +%s.%3N)" | tee -a "$O/marks.txt"; }

qfill() {   # $1 = label, then N valueBytes prefix hold; foreground
  local L=$1; shift
  java -Xmx4g -XX:MaxDirectMemorySize=4g -cp "$(cat "$C/qfill.cp")" qtest.QFill "$@" > "$O/qfill-$L.out" 2>&1
  local rc=$?; echo "QFILLRUN $L rc=$rc args=[$*]" | tee -a "$O/marks.txt"
  grep -E '^QFILL (SENT|FINAL|firstTooBig|firstOther|location)' "$O/qfill-$L.out" | cut -c1-300
  return $rc
}
qfill_bg() { local L=$1; shift; ( exec java -Xmx4g -XX:MaxDirectMemorySize=4g -cp "$(cat "$C/qfill.cp")" qtest.QFill "$@" ) > "$O/qfill-$L.out" 2>&1 & echo $!; }
qline() { grep -E '^QFILL (HOLD|SENT)' "$O/qfill-$1.out" | tail -1; }
sleep_until() { local w; w=$(python3 -c "import time;print(max(0.0,$1-time.time()))"); sleep "$w"; }

validity() {   # $1 = expected L
  local rp; rp=$(pidof_daemon regionserver)
  tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|UseParallel|UseG1|UseConc|NativeMemory' | tr '\n' ' ' | tee "$O/rs-cmdline.txt"; echo
  grep -h 'Using FifoRpcScheduler as user call queue' "$(rslog)" | tee "$O/rs-scheduler.txt"
  grep -hE 'Creating org.apache.hadoop.hbase.ipc.[A-Za-z]*RpcServer' "$(rslog)" | cut -c1-200 | tee "$O/rs-rpcserver.txt"
  curl -s http://localhost:16030/conf > "$O/rs-conf.xml"
  for k in hbase.ipc.server.max.callqueue.length hbase.region.server.rpc.scheduler.factory.class hbase.regionserver.handler.count \
           hbase.ipc.server.max.callqueue.size hbase.rpc.server.impl hbase.server.allocator.pool.enabled test.gate.file; do
    grep -oE "<name>$k</name><value>[^<]*</value>" "$O/rs-conf.xml" | head -1 || echo "$k ABSENT"
  done | tee "$O/rs-conf-keys.txt"
  grep -q "Using FifoRpcScheduler as user call queue; handlerCount=4; maxQueueLength=$1\$" "$O/rs-scheduler.txt" \
    && grep -q 'SimpleRpcServer' "$O/rs-rpcserver.txt" && say "VALID config L=$1" || say "INVALID config (expected L=$1)"
}

boot_arm() {   # $1 = arm label, $2 = L (or unset), $3 = max.callqueue.size, $4 = expected effective L
  export HBASE_LOG_DIR=$OUTB/$1; O=$HBASE_LOG_DIR
  rm -rf "$O"; mkdir -p "$O"
  write_conf "$2" "$3"
  cp "$CM/hbase-site.xml" "$O/conf-master-hbase-site.xml"; cp "$CR/hbase-site.xml" "$O/conf-rs-hbase-site.xml"; cp "$CR/hbase-env.sh" "$O/conf-rs-hbase-env.sh"
  start_all || return 1
  wait_regions 3 || return 1
  validity "$4"
  # discarded warm-up (gate absent), sequential: 20 x 1 KiB and 3 x 4 MiB puts must all succeed
  qfill warm1 20 1024 "W$1a-" -1; qfill warm2 3 $VB "W$1b-" -1
  grep -q 'FINAL.*done_ok=20 ' "$O/qfill-warm1.out" && grep -q 'FINAL.*done_ok=3 ' "$O/qfill-warm2.out" && say "warm-up OK" || say "WARM-UP FAILED"
  sleep 15
  return 0
}

arm_std() {   # $1 label, $2 L (or unset), $3 max.callqueue.size, $4 expected effective L
  local A=$1 t0 qp
  say "##### ARM $A L=$2 (effective $4) size=$3 valueBytes=$VB N=$N hold=$HOLD"
  boot_arm "$A" "$2" "$3" "$4" || { stop_all; return 1; }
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
  grep -E '^QFILL (FINAL|firstTooBig|firstOther)' "$O/qfill-main.out" | cut -c1-300
  sleep 15; mem DRAIN
  stop_sampler
  cp "$(rslog)" "$O/rs.log.copy" 2>/dev/null
  stop_all
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  mkdir -p "$C/cp/cls"
  write_conf 16 4294967296
  local HCP; HCP=$("$H/bin/hbase" --config "$CM" --internal-classpath classpath)
  run javac -source 8 -target 8 -cp "$HCP" -d "$C/cp/cls" "$HN/qtest/GateBypassObserver.java" "$HN/qtest/QFill.java"
  run jar cf "$H/lib/qtest-gate.jar" -C "$C/cp/cls" qtest/GateBypassObserver.class
  jar tf "$H/lib/qtest-gate.jar"
  echo "$(ls "$H"/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')$C/cp/cls:$HCP" > "$C/qfill.cp"
  java -cp "$(cat "$C/qfill.cp")" qtest.QFill --selftest | tee "$C/qfill-selftest.txt"
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -h /mydata | tail -1
}

setup() {
  export HBASE_LOG_DIR=$OUTB/setup; O=$HBASE_LOG_DIR
  rm -rf "$D" "$O"; mkdir -p "$D" "$O"
  write_conf 16 4294967296
  start_all || { stop_all; return 1; }
  wait_regions 2 || { stop_all; return 1; }
  shell "create 'qtest', {NAME => 'f'}, {METADATA => {'SPLIT_POLICY' => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}}
alter 'qtest', METHOD => 'table_att', 'coprocessor' => '|qtest.GateBypassObserver|1073741823|'
describe 'qtest'
list" | tee "$O/shell-create.out"
  sleep 5; jmx
  stop_all
}

instcheck() {
  local t0 qp
  boot_arm instcheck 16 4294967296 16 || { stop_all; return 1; }
  start_sampler
  mem B0; mark B0
  touch "$GATE"; mark GATE_ON
  t0=$(date +%s.%3N); qp=$(qfill_bg main 3 $VB IC- 30); mark QFILL_START
  sleep_until "$t0 + 20"; mark WIN_BEGIN; mem P; say "t+20: $(qline main)"
  sleep_until "$t0 + 30"; mark WIN_END; rm -f "$GATE"; mark GATE_OFF
  for i in $(seq 1 120); do kill -0 "$qp" 2>/dev/null || break; sleep 1; done; wait "$qp" 2>/dev/null; mark QFILL_EXIT
  grep -E '^QFILL (FINAL|firstOther)' "$O/qfill-main.out"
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
      A) arm_std A 16 4294967296 16 ;;
      D) arm_std D unset 4294967296 40 ;;
      B) arm_std B 48 4294967296 48 ;;
      C) arm_std C 96 4294967296 96 ;;
      C1) arm_std C1 1000 4294967296 1000 ;;
      C2) arm_std C2 1000 134217728 1000 ;;
      *) echo "unknown arm $2"; exit 2 ;;
    esac ;;
  arms)
    for a in A D B C C1 C2; do "$0" arm "$a"; done ;;
esac
say "final java:"; javas
echo "=== cluster-run.sh $MODE ${2:-} end $(ts)"
