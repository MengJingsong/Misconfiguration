#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A8), order 55, hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous.
# Runs ON the node (pc89). Pseudo-distributed HBase 2.6.7 on the local FS (B3a): HBase-managed ZooKeeper, HMaster and one
# HRegionServer, each started with hbase-daemon.sh --config $C/conf (ssh to localhost fails on these nodes); ports
# 2281/16100/16110/16120/16130 (B3a). Every arm is a fresh start on a wiped data dir (B3e step 8).
# Usage: cluster-run.sh precheck | arm <NAME> | arms
#   precheck: distribution copy (environment.md §4), compile HoldPutObserver (jar into $H/lib, A6) and CqLoad; starts nothing.
#   arm NAME: IC (pre-freeze instcheck: L = 48 MiB, CqLoad 8 x 2), ICN (pre-freeze: L = 2 GiB, 8 x 2), ICC (pre-freeze: L = 2 GiB, length 8, 8 x 2),
#             C1 C2 C3 C4 C5 (B3b).
#   arms:     C1 C2 C3 C4 C5 in that order.
set -uo pipefail
MODE=${1:?precheck|arm NAME|arms}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS HBASE_CLASSPATH HBASE_CONF_DIR
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes-run1
HN=$R/harness
C=$R/cluster; H=$R/hbase; CF=$C/conf; D=$C/data; OUTB=$C/out; HOLD=$R/hold
mkdir -p "$C" "$OUTB"
export HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-${MODE}${2:+-$2}.log
exec > >(tee -a "$LOG") 2>&1
JCMD=$JAVA_HOME/bin/jcmd
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE ${2:-} start $(ts) host $(hostname -s)"
grep -q ' o55 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o55: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

PORTS='2281|16100|16110|16120|16130'
javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-220; }
ports_busy() { ss -ltn | grep -E ":($PORTS)\b"; }
pidof_daemon() { cat "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid" 2>/dev/null; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
mlog() { ls "$HBASE_LOG_DIR"/hbase-*-master-*.log 2>/dev/null | head -1; }
jmx() { python3 "$HN/jmxread.py" snap "$(pidof_daemon regionserver)"; }
shell() { echo "$1" | "$H/bin/hbase" --config "$CF" shell -n 2>&1; }

write_conf() {   # $1 = hbase.ipc.server.max.callqueue.size, $2 = hbase.ipc.server.max.callqueue.length
  rm -rf "$CF"; mkdir -p "$CF"; cp -r "$H"/conf/* "$CF/"
  cat > "$CF/hbase-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/root</value></property>
  <property><name>hbase.wal.dir</name><value>file://$D/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$D/tmp</value></property>
  <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$D/zk</value></property>
  <property><name>hbase.zookeeper.property.clientPort</name><value>2281</value></property>
  <property><name>hbase.master.port</name><value>16100</value></property>
  <property><name>hbase.master.info.port</name><value>16110</value></property>
  <property><name>hbase.regionserver.port</name><value>16120</value></property>
  <property><name>hbase.regionserver.info.port</name><value>16130</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.regionserver.handler.count</name><value>4</value></property>
  <property><name>hbase.master.handler.count</name><value>30</value></property>
  <property><name>hbase.ipc.server.max.callqueue.length</name><value>$2</value></property>
  <property><name>hbase.netty.worker.count</name><value>8</value></property>
  <property><name>hbase.ipc.server.max.callqueue.size</name><value>$1</value></property>
</configuration>
XML
  sed -i 's/^\*\.period=10$/*.period=1/' "$CF/hadoop-metrics2-hbase.properties"
  cat >> "$CF/hbase-env.sh" <<ENV
# stage-4 o55 (B3a as amended A6). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_HEAPSIZE=2g
export HBASE_OFFHEAPSIZE=3g
export HBASE_MANAGES_ZK=true
export HBASE_REGIONSERVER_OPTS="\$HBASE_REGIONSERVER_OPTS -XX:NativeMemoryTracking=summary -Dcq.hold=$HOLD -Xloggc:\${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
ENV
  say "conf: max.callqueue.size=$1 max.callqueue.length=$2"
}

start_all() {
  mkdir -p "$HBASE_LOG_DIR" "$HBASE_PID_DIR"; rm -f "$HOLD"
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; ports_busy; return 1; }
  run "$H/bin/hbase-daemon.sh" --config "$CF" start zookeeper; sleep 3
  run "$H/bin/hbase-daemon.sh" --config "$CF" start master; sleep 3
  run "$H/bin/hbase-daemon.sh" --config "$CF" start regionserver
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
  sleep 3
}

waitpid_gone() { local p=$1 s=$2; for i in $(seq 1 "$s"); do kill -0 "$p" 2>/dev/null || return 0; sleep 1; done; return 1; }

stop_all() {
  local mp rp zp
  rm -f "$HOLD"
  mp=$(pidof_daemon master); rp=$(pidof_daemon regionserver); zp=$(pidof_daemon zookeeper)
  say "stopping: master=$mp rs=$rp zk=$zp"
  run timeout 180 "$H/bin/hbase" --config "$CF" master stop --shutDownCluster
  for p in $rp $mp; do
    [ -n "$p" ] || continue
    waitpid_gone "$p" 180 || { say "pid $p still alive -> TERM"; kill "$p"; sleep 10; kill -9 "$p" 2>/dev/null; }
  done
  run "$H/bin/hbase-daemon.sh" --config "$CF" stop zookeeper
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
  awk 'NR<=3 || $4=="[B" || /io.netty|ServerCall|CallRunner|ByteBuf/ || /^Total/' "$Q/histogram-full.txt" > "$Q/histogram-excerpt.txt"
  gzip -f "$Q/histogram-full.txt"
  tot=$(awk '/^Total/{print $3}' "$Q/histogram-excerpt.txt")
  b=$(awk '$4=="[B"{print $3}' "$Q/histogram-excerpt.txt" | head -1)
  nmt=$(sed -n 's/.*- *Internal (reserved=[0-9]*KB, committed=\([0-9]*\)KB).*/\1/p' "$Q/nmt.txt" | head -1)
  nmtt=$(sed -n 's/^Total: reserved=[0-9]*KB, committed=\([0-9]*\)KB.*/\1/p' "$Q/nmt.txt" | head -1)
  echo "MEM $L epoch=$(date +%s.%3N) histTotal=$tot bytesB=$b nmtInternalKB=$nmt nmtTotalKB=$nmtt vmrssKB=$rss" | tee -a "$O/mem.txt"
  echo "$(jmx) label=$L" | tee -a "$O/jmx-points.txt"
}

start_sampler() { ( exec python3 "$HN/jmxread.py" --loop 1 "$(pidof_daemon regionserver)" ) > "$O/samples.txt" 2>&1 & SAMPLER=$!; say "sampler pid $SAMPLER"; }
stop_sampler() { kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; say "sampler stopped"; }
mark() { echo "MARK $1 epoch=$(date +%s.%3N)" | tee -a "$O/marks.txt"; }
CCP() { cat "$C/cqload.cp"; }
cqload_fg() {   # $1 label, then C T value prefix
  local L=$1; shift
  java -Xmx2g -cp "$(CCP)" CqLoad cq "$@" > "$O/cqload-$L.out" 2>&1
  echo "CQLOADRUN $L rc=$? args=[$*]" | tee -a "$O/marks.txt"
  grep -E 'CQLOAD|FIRST' "$O/cqload-$L.out" | cut -c1-400
}
cqload_bg() { local L=$1; shift; ( exec java -Xmx2g -cp "$(CCP)" CqLoad cq "$@" ) > "$O/cqload-$L.out" 2>&1 & echo $!; }
cqline() { grep -E 'PROGRESS|CQLOAD' "$O/cqload-$1.out" | tail -1; }
sleep_until() { local w; w=$(python3 -c "import time;print(max(0.0,$1-time.time()))"); sleep "$w"; }
wait_pids() { local p i; for p in "$@"; do for i in $(seq 1 900); do kill -0 "$p" 2>/dev/null || break; sleep 1; done; kill -0 "$p" 2>/dev/null && { say "pid $p still alive -> kill"; kill "$p"; }; wait "$p" 2>/dev/null; done; }

validity() {   # $1 = expected size, $2 = expected length
  local rp; rp=$(pidof_daemon regionserver)
  tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|UseG1|UseConc|NativeMemory|cq.hold' | tr '\n' ' ' | tee "$O/rs-cmdline.txt"; echo
  grep -hE 'Instantiated default' "$(rslog)" | head -2 | tee "$O/rs-instantiated.txt"
  grep -hE 'Using .* for buffer allocation' "$(rslog)" | head -2 | tee "$O/rs-allocator.txt"
  curl -s http://localhost:16130/conf > "$O/rs-conf.xml"
  for k in hbase.ipc.server.max.callqueue.size hbase.ipc.server.max.callqueue.length hbase.regionserver.handler.count \
           hbase.netty.worker.count hbase.netty.rpcserver.allocator hbase.ipc.max.request.size; do
    v=$(grep -oE "<name>$k</name><value>[^<]*</value>" "$O/rs-conf.xml" | head -1); echo "${v:-<name>$k</name><value>(absent)</value>}"
  done | tee "$O/rs-conf-keys.txt"
  grep -q "<name>hbase.ipc.server.max.callqueue.size</name><value>$1</value>" "$O/rs-conf-keys.txt" \
    && grep -q "<name>hbase.ipc.server.max.callqueue.length</name><value>$2</value>" "$O/rs-conf-keys.txt" \
    && say "VALID config size=$1 length=$2" || say "INVALID config (expected size=$1 length=$2)"
}

arm() {   # $1 label, $2 max.callqueue.size, $3 max.callqueue.length, $4 C, $5 T
  local A=$1 QS=$2 QL=$3 NC=$4 NT=$5 t0 cp
  say "##### ARM $A size=$QS length=$QL load=${NC}x${NT}x4194304"
  export HBASE_LOG_DIR=$OUTB/$A; O=$HBASE_LOG_DIR
  rm -rf "$O" "${D:?}"; mkdir -p "$O" "$D"
  write_conf "$QS" "$QL"
  cp "$CF/hbase-site.xml" "$O/conf-hbase-site.xml"; cp "$CF/hbase-env.sh" "$O/conf-hbase-env.sh"; grep -n '^\*\.period' "$CF/hadoop-metrics2-hbase.properties" > "$O/conf-metrics-period.txt"
  start_all || { stop_all; return 1; }
  wait_regions 2 || { stop_all; return 1; }
  validity "$QS" "$QL"
  # B3e step 3 (A6: coprocessor class from $H/lib, one region: DisabledRegionSplitPolicy)
  shell "create 'cq', {NAME => 'f'}, {METADATA => {'SPLIT_POLICY' => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}}
alter 'cq', METHOD => 'table_att', 'coprocessor' => '|HoldPutObserver|1001|'
describe 'cq'" > "$O/shell-create.out"
  grep -E 'HoldPutObserver|ERROR' "$O/shell-create.out" | cut -c1-300 | head -5
  wait_regions 3 || { stop_all; return 1; }
  # discarded warm-up (A7): same client, 8 connections x 1 put of 4 MiB, no hold; must be 8 ok
  cqload_fg warm 8 1 4194304 w
  grep -q 'CQLOAD .* ok=8 byteCap=0 countCap=0 other=0' "$O/cqload-warm.out" && say "warm-up OK" || say "WARM-UP FAILED"
  sleep 10
  start_sampler
  mem B0; mark B0
  touch "$HOLD"; mark GATE_ON
  t0=$(date +%s.%3N); cp=$(cqload_bg main "$NC" "$NT" 4194304 r); mark LOAD_START; say "cqload pid $cp"
  sleep_until "$t0 + 30"; say "t+30: $(cqline main) | $(jmx)"
  sleep_until "$t0 + 45"; mark P_BEGIN; mem P; mark P_END; say "t+45: $(cqline main)"
  sleep_until "$t0 + 60"; say "t+60: $(cqline main) | $(jmx)"; rm -f "$HOLD"; mark GATE_OFF
  wait_pids "$cp"; mark LOAD_EXIT
  grep -E 'CQLOAD|FIRST' "$O/cqload-main.out" | cut -c1-400
  sleep 15; mark DRAIN; mem DRAIN
  sleep 2; stop_sampler
  grep -c 'too small' "$(rslog)" > "$O/rs-bytecap-msg-count.txt"
  cp "$(rslog)" "$O/rs.log.copy" 2>/dev/null
  shell "disable 'cq'
drop 'cq'" > "$O/shell-drop.out"
  stop_all
  rm -rf "${D:?}"
}

precheck() {
  [ -d "$H" ] || run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"
  "$H/bin/hbase" version 2>&1 | head -1
  mkdir -p "$C/cls"
  write_conf 1073741824 10000
  local HCP CCPX; HCP=$("$H/bin/hbase" --config "$CF" --internal-classpath classpath); CCPX=$("$H/bin/hbase" --config "$CF" classpath)
  run javac -source 8 -target 8 -cp "$HCP" -d "$C/cls" "$HN/cp/HoldPutObserver.java"
  run jar cf "$H/lib/o55-hold-cp.jar" -C "$C/cls" HoldPutObserver.class
  jar tf "$H/lib/o55-hold-cp.jar"
  run javac -source 8 -target 8 -cp "$CCPX" -d "$C/cls" "$HN/cp/CqLoad.java"
  echo "$(ls "$H"/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')$C/cls:$CF:$CCPX" > "$C/cqload.cp"
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -h /mydata | tail -1
}

case $MODE in
  precheck) precheck ;;
  arm)
    case ${2:?arm name} in
      IC)  arm IC 50331648 10000 8 2 ;;
      ICN) arm ICN 2147483648 10000 8 2 ;;
      ICC) arm ICC 2147483648 8 8 2 ;;
      C1) arm C1 67108864 10000 8 12 ;;
      C2) arm C2 134217728 10000 8 12 ;;
      C3) arm C3 268435456 10000 8 12 ;;
      C4) arm C4 2147483648 10000 8 12 ;;
      C5) arm C5 2147483648 8 8 12 ;;
      *) echo "unknown arm $2"; exit 2 ;;
    esac ;;
  arms)
    for a in C1 C2 C3 C4 C5; do "$0" arm "$a"; done ;;
esac
say "final java:"; javas
echo "=== cluster-run.sh $MODE ${2:-} end $(ts)"
