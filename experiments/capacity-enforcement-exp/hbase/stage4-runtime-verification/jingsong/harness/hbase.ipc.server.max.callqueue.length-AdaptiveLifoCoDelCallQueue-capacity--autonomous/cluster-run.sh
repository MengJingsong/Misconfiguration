#!/usr/bin/env bash
# Cluster tier (B3 as amended A4-A8), order 41, hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous.
# Runs ON the node (pc75). Pseudo-distributed HBase 2.6.7 on the local FS: HBase-managed ZooKeeper, HMaster and one
# HRegionServer in separate JVMs started with hbase-daemon.sh --config (ssh to localhost fails on these nodes). Two conf
# dirs (B3a): conf-master (ZK + master, heap 1g) and conf-rs (RS: codel, 1 handler, factor 0, L, heap allocator,
# 1 netty worker, gate file; -Xmx2g -Xms2g G1, NMT summary, GC log). Every arm is a full restart on the same data dir.
# Usage: cluster-run.sh precheck | setup | instcheck | arm <NAME> | arms
#   precheck:  distribution copy, gate jar, QFill classes + classpath, QFill --selftest (classifier known-answer); starts nothing.
#   setup:     one start: create table qtest (family f, DisabledRegionSplitPolicy, gate coprocessor); stop.
#   instcheck: instrument check before the freeze (no claim reading: below the limit): L=10, warm-up, MEM reading,
#              gate on, QFill 5 x 1 KiB (5 < L+1), JMX samples, MEM reading, gate off, stop.
#   arm NAME:  L10 L50 L100 L200 L400 (main sweep), ONLINE, PC (byte-cap positive control), SC (2 MiB size control).
#   arms:      all eight in that order.
set -uo pipefail
MODE=${1:?precheck|setup|instcheck|arm NAME|arms}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS HBASE_CLASSPATH HBASE_CONF_DIR
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity-run1
HN=$R/harness
C=$R/cluster; H=$C/hbase; CM=$C/conf-master; CR=$C/conf-rs; D=$C/data; OUTB=$C/out
GATE=$C/gate
mkdir -p "$C" "$OUTB"
export HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-${MODE}${2:+-$2}.log
exec > >(tee -a "$LOG") 2>&1
JCMD=$JAVA_HOME/bin/jcmd
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE ${2:-} start $(ts) host $(hostname -s)"
grep -q ' o41 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o41: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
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

write_conf() {   # $1 = L (hbase.ipc.server.max.callqueue.length), $2 = hbase.ipc.server.max.callqueue.size
  rm -rf "$CM" "$CR"; mkdir -p "$CM" "$CR"
  cp -r "$H"/conf/* "$CM/"; cp -r "$H"/conf/* "$CR/"
  { echo '<?xml version="1.0"?>'; echo '<configuration>'; site_common; echo '</configuration>'; } > "$CM/hbase-site.xml"
  { echo '<?xml version="1.0"?>'; echo '<configuration>'; site_common; cat <<XML
  <property><name>hbase.ipc.server.callqueue.type</name><value>codel</value></property>
  <property><name>hbase.regionserver.handler.count</name><value>1</value></property>
  <property><name>hbase.ipc.server.callqueue.handler.factor</name><value>0</value></property>
  <property><name>hbase.ipc.server.max.callqueue.length</name><value>$1</value></property>
  <property><name>hbase.ipc.server.max.callqueue.size</name><value>$2</value></property>
  <property><name>hbase.netty.rpcserver.allocator</name><value>heap</value></property>
  <property><name>hbase.netty.worker.count</name><value>1</value></property>
  <property><name>test.gate.file</name><value>$GATE</value></property>
XML
    echo '</configuration>'; } > "$CR/hbase-site.xml"
  cat > "$CM/hbase-env.sh" <<ENV
# stage-4 o41 conf-master (B3a). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=1g
export HBASE_OPTS="-XX:+UseG1GC"
ENV
  cat > "$CR/hbase-env.sh" <<ENV
# stage-4 o41 conf-rs (B3a as amended A6). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=2g
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_REGIONSERVER_OPTS="-Xms2g -XX:+UseG1GC -XX:NativeMemoryTracking=summary -Xloggc:\${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
ENV
  say "conf: L=$1 max.callqueue.size=$2"
}

set_L() {   # online edit of conf-rs (no restart)
  sed -i "s#<name>hbase.ipc.server.max.callqueue.length</name><value>[0-9]*</value>#<name>hbase.ipc.server.max.callqueue.length</name><value>$1</value>#" "$CR/hbase-site.xml"
  grep -o '<name>hbase.ipc.server.max.callqueue.length</name><value>[0-9]*</value>' "$CR/hbase-site.xml"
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
  awk 'NR<=3 || $4=="[B" || /io.netty|ServerCall|CallRunner|NettyServerCall|PoolChunk/ || /^Total/' "$Q/histogram-full.txt" > "$Q/histogram-excerpt.txt"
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
  tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|UseG1|UseConc|NativeMemory' | tr '\n' ' ' | tee "$O/rs-cmdline.txt"; echo
  grep -h 'Instantiated default.FPBQ' "$(rslog)" | tee "$O/rs-instantiated.txt"
  grep -hE 'Using .* for buffer allocation' "$(rslog)" | head -2 | tee "$O/rs-allocator.txt"
  curl -s http://localhost:16030/conf > "$O/rs-conf.xml"
  for k in hbase.ipc.server.max.callqueue.length hbase.ipc.server.callqueue.type hbase.regionserver.handler.count \
           hbase.ipc.server.callqueue.handler.factor hbase.ipc.server.max.callqueue.size hbase.netty.rpcserver.allocator \
           hbase.netty.worker.count test.gate.file; do
    grep -oE "<name>$k</name><value>[^<]*</value>" "$O/rs-conf.xml" | head -1
  done | tee "$O/rs-conf-keys.txt"
  grep -q "maxQueueLength=$1, handlerCount=1" "$O/rs-instantiated.txt" && grep -q 'AdaptiveLifoCoDelCallQueue; numCallQueues=1' "$O/rs-instantiated.txt" \
    && say "VALID config L=$1" || say "INVALID config (expected L=$1)"
}

boot_arm() {   # $1 = arm label, $2 = L, $3 = max.callqueue.size
  export HBASE_LOG_DIR=$OUTB/$1; O=$HBASE_LOG_DIR
  rm -rf "$O"; mkdir -p "$O"
  write_conf "$2" "$3"
  cp "$CM/hbase-site.xml" "$O/conf-master-hbase-site.xml"; cp "$CR/hbase-site.xml" "$O/conf-rs-hbase-site.xml"; cp "$CR/hbase-env.sh" "$O/conf-rs-hbase-env.sh"
  start_all || return 1
  wait_regions 3 || return 1
  validity "$2"
  # discarded warm-up (gate absent): 20 x 1 KiB and 2 x 1 MiB puts must all succeed
  qfill warm1 20 1024 "W$1a-" -1; qfill warm2 2 1048576 "W$1b-" -1   # sequential (A6: a concurrent warm-up overflows L=10)
  grep -q 'FINAL.*done_ok=20 ' "$O/qfill-warm1.out" && grep -q 'FINAL.*done_ok=2 ' "$O/qfill-warm2.out" && say "warm-up OK" || say "WARM-UP FAILED"
  sleep 15
  return 0
}

arm_std() {   # $1 label, $2 L, $3 max.callqueue.size, $4 valueBytes, $5 N
  local A=$1 L=$2 QS=$3 VB=$4 N=$5 t0 qp
  say "##### ARM $A L=$L size=$QS valueBytes=$VB N=$N"
  boot_arm "$A" "$L" "$QS" || { stop_all; return 1; }
  start_sampler
  mem B0; mark B0
  touch "$GATE"; mark GATE_ON
  t0=$(date +%s.%3N); qp=$(qfill_bg main "$N" "$VB" "$A-" 120); mark QFILL_START; say "qfill pid $qp"
  sleep_until "$t0 + 30"; say "t+30: $(qline main)"
  sleep_until "$t0 + 60"; mark P_BEGIN; mem P; say "t+60: $(qline main)"; mark P_END
  sleep_until "$t0 + 100"; mem P2; say "t+100: $(qline main)"
  sleep_until "$t0 + 120"; say "t+120: $(qline main)"; rm -f "$GATE"; mark GATE_OFF
  for i in $(seq 1 600); do kill -0 "$qp" 2>/dev/null || break; sleep 1; done
  kill -0 "$qp" 2>/dev/null && { say "qfill still alive after 600 s -> kill"; kill "$qp"; }
  wait "$qp" 2>/dev/null; mark QFILL_EXIT
  grep -E '^QFILL (FINAL|firstTooBig|firstOther)' "$O/qfill-main.out" | cut -c1-300
  sleep 15; mem DRAIN
  stop_sampler
  grep -c 'Requested soft limit' "$(rslog)" | sed 's/^/softLimitWarnLines=/' | tee -a "$O/marks.txt"
  cp "$(rslog)" "$O/rs.log.copy" 2>/dev/null
  stop_all
}

arm_online() {   # A8 (2026-12-08): each update_config is sent while the general handler is free and the queue empty
  local A=ONLINE ph t0 qp SN
  say "##### ARM ONLINE 100 -> 200 -> 400 (A8: update between fills)"
  boot_arm "$A" 100 1073741824 || { stop_all; return 1; }
  start_sampler
  mem B0; mark B0
  SN=$(curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' | python3 -c 'import json,sys;print(json.load(sys.stdin)["beans"][0]["tag.serverName"])')
  say "servername $SN"
  for ph in A B C; do
    if [ "$ph" = B ]; then set_L 200; mark UPDATE200; shell "update_config '$SN'" > "$O/shell-update200.out"; mark UPDATE200_DONE; grep -E 'ERROR|Exception|Took' "$O/shell-update200.out" | head -3; sleep 15; fi
    if [ "$ph" = C ]; then set_L 400; mark UPDATE400; shell "update_config '$SN'" > "$O/shell-update400.out"; mark UPDATE400_DONE; grep -E 'ERROR|Exception|Took' "$O/shell-update400.out" | head -3; sleep 15; fi
    grep -h 'Reloading the configuration from disk' "$(rslog)" | sed "s/^/phase $ph: /" | tail -2
    grep -h 'Requested soft limit' "$(rslog)" > "$O/warn-lines.txt"; say "phase $ph: WARN lines so far: $(wc -l < "$O/warn-lines.txt")"
    touch "$GATE"; mark GATE_ON_$ph
    t0=$(date +%s.%3N); qp=$(qfill_bg "$ph" 600 1048576 "O$ph-" 60); mark QFILL_${ph}_START
    sleep_until "$t0 + 45"; mark P$ph; mem P$ph; say "$ph: $(qline "$ph")"
    sleep_until "$t0 + 60"; rm -f "$GATE"; mark GATE_OFF_$ph
    for i in $(seq 1 600); do kill -0 "$qp" 2>/dev/null || break; sleep 1; done
    kill -0 "$qp" 2>/dev/null && { say "qfill $ph still alive -> kill"; kill "$qp"; }
    mark QFILL_${ph}_EXIT
    grep -E '^QFILL (FINAL|firstTooBig|firstOther)' "$O/qfill-$ph.out" | cut -c1-300
    sleep 5
  done
  grep -h 'Reloading the configuration from disk' "$(rslog)" > "$O/reload-lines.txt"; say "reload lines: $(wc -l < "$O/reload-lines.txt")"
  sleep 10; mem DRAIN
  stop_sampler
  grep -c 'Requested soft limit' "$(rslog)" | sed 's/^/softLimitWarnLines=/' | tee -a "$O/marks.txt"
  cp "$(rslog)" "$O/rs.log.copy" 2>/dev/null
  stop_all
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  mkdir -p "$C/cp/cls"
  write_conf 10 1073741824
  local HCP; HCP=$("$H/bin/hbase" --config "$CM" --internal-classpath classpath)
  run javac -source 8 -target 8 -cp "$HCP" -d "$C/cp/cls" "$HN/qtest/GatePutObserver.java" "$HN/qtest/QFill.java"
  run jar cf "$H/lib/qtest-gate.jar" -C "$C/cp/cls" qtest/GatePutObserver.class
  jar tf "$H/lib/qtest-gate.jar"
  echo "$(ls "$H"/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')$C/cp/cls:$HCP" > "$C/qfill.cp"
  java -cp "$(cat "$C/qfill.cp")" qtest.QFill --selftest | tee "$C/qfill-selftest.txt"
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -h /mydata | tail -1
}

setup() {
  export HBASE_LOG_DIR=$OUTB/setup; O=$HBASE_LOG_DIR
  rm -rf "$D" "$O"; mkdir -p "$D" "$O"
  write_conf 10 1073741824
  start_all || { stop_all; return 1; }
  wait_regions 2 || { stop_all; return 1; }
  shell "create 'qtest', {NAME => 'f'}, {METADATA => {'SPLIT_POLICY' => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}}
alter 'qtest', METHOD => 'table_att', 'coprocessor' => '|qtest.GatePutObserver|1073741823|'
describe 'qtest'
list" | tee "$O/shell-create.out"
  sleep 5; jmx
  stop_all
}

instcheck() {
  local t0 qp
  boot_arm instcheck 10 1073741824 || { stop_all; return 1; }
  start_sampler
  mem B0
  touch "$GATE"; mark GATE_ON
  t0=$(date +%s.%3N); qp=$(qfill_bg main 5 1024 IC- 40)
  sleep_until "$t0 + 30"; mem P; say "t+30: $(qline main)"
  sleep_until "$t0 + 40"; rm -f "$GATE"; mark GATE_OFF
  for i in $(seq 1 120); do kill -0 "$qp" 2>/dev/null || break; sleep 1; done; wait "$qp" 2>/dev/null
  grep -E '^QFILL (FINAL|firstOther)' "$O/qfill-main.out"
  stop_sampler
  tail -5 "$O/samples.txt"
  stop_all
}

case $MODE in
  precheck) precheck ;;
  setup) setup ;;
  instcheck) instcheck ;;
  arm)
    case ${2:?arm name} in
      L10) arm_std L10 10 1073741824 1048576 600 ;;
      L50) arm_std L50 50 1073741824 1048576 600 ;;
      L100) arm_std L100 100 1073741824 1048576 600 ;;
      L200) arm_std L200 200 1073741824 1048576 600 ;;
      L400) arm_std L400 400 1073741824 1048576 600 ;;
      ONLINE) arm_online ;;
      PC) arm_std PC 400 104857600 1048576 600 ;;
      SC) arm_std SC 100 1073741824 2097152 600 ;;
      *) echo "unknown arm $2"; exit 2 ;;
    esac ;;
  arms)
    for a in L10 L50 L100 L200 L400 ONLINE PC SC; do "$0" arm "$a"; done ;;
esac
say "final java:"; javas
echo "=== cluster-run.sh $MODE ${2:-} end $(ts)"
