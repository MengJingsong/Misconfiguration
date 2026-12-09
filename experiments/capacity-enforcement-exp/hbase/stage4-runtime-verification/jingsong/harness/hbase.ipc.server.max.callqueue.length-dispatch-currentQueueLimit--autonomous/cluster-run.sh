#!/usr/bin/env bash
# Cluster tier (B3 as amended A4-A6, 2026-12-08), order 52, hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous.
# Adapted from the order-43 harness. Runs ON the node (pc75). Pseudo-distributed HBase 2.6.7 on the local FS: HBase-managed
# ZooKeeper, HMaster and one HRegionServer in separate JVMs started with hbase-daemon.sh --config (ssh to localhost fails).
# conf-master: ZK + master (heap 1g, G1). conf-rs: RS with the filed B3a keys (handler.count 10, factor default 0.1 -> 1 queue,
# callqueue.type default fifo, SimpleRpcServer, allocator pool off, max.callqueue.size), L (key omitted for "unset"),
# -Xms3g -Xmx3g G1 (explicit), NMT summary, GC log. Gate (A4): SlowPutGate holds prePut while the gate file is ABSENT
# ("open" = touch, "close" = rm), then bypasses the put.
# Usage: cluster-run.sh precheck | setup | instcheck | cluster <L10|L50|U100|L200|PC|SC|IC|ICP> | all
set -uo pipefail
MODE=${1:?precheck|setup|instcheck|cluster NAME|all}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS HBASE_CLASSPATH HBASE_CONF_DIR
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-run1
HN=$R/harness
C=$R/cluster; H=$C/hbase; CM=$C/conf-master; CR=$C/conf-rs; D=$C/data; OUTB=$C/out
GATE=$C/gate
MIB=1048576
mkdir -p "$C" "$OUTB"
export HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-${MODE}${2:+-$2}.log
exec > >(tee -a "$LOG") 2>&1
JCMD=$JAVA_HOME/bin/jcmd
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE ${2:-} start $(ts) host $(hostname -s)"
grep -q ' o52 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o52: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-220; }
ports_busy() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; }
pidof_daemon() { cat "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid" 2>/dev/null; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
mlog() { ls "$HBASE_LOG_DIR"/hbase-*-master-*.log 2>/dev/null | head -1; }
jmx() { python3 "$HN/jmxread.py" snap; }
shell() { echo "$1" | "$H/bin/hbase" --config "$CM" shell -n 2>&1; }
gate_open() { touch "$GATE"; mark "GATE_OPEN${1:+_$1}"; }
gate_close() { rm -f "$GATE"; mark "GATE_CLOSE${1:+_$1}"; }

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

write_conf() {   # $1 = L ("unset" = key omitted), $2 = hbase.ipc.server.max.callqueue.size. Rewritten at every boot (lesson o49).
  rm -rf "$CM" "$CR"; mkdir -p "$CM" "$CR"
  cp -r "$H"/conf/* "$CM/"; cp -r "$H"/conf/* "$CR/"
  { echo '<?xml version="1.0"?>'; echo '<configuration>'; site_common; cat <<XML
  <property><name>hbase.catalogjanitor.interval</name><value>3600000</value></property>
  <property><name>hbase.balancer.period</name><value>3600000</value></property>
XML
    echo '</configuration>'; } > "$CM/hbase-site.xml"
  { echo '<?xml version="1.0"?>'; echo '<configuration>'; site_common; cat <<XML
  <property><name>hbase.regionserver.handler.count</name><value>10</value></property>
  <property><name>hbase.rpc.server.impl</name><value>org.apache.hadoop.hbase.ipc.SimpleRpcServer</value></property>
  <property><name>hbase.server.allocator.pool.enabled</name><value>false</value></property>
  <property><name>hbase.ipc.server.max.callqueue.size</name><value>$2</value></property>
XML
    [ "$1" = unset ] || echo "  <property><name>hbase.ipc.server.max.callqueue.length</name><value>$1</value></property>"
    echo '</configuration>'; } > "$CR/hbase-site.xml"
  cat > "$CM/hbase-env.sh" <<ENV
# stage-4 o52 conf-master (B3a as amended A4). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=1g
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_CLASSPATH=$C/cp/slowput.jar
ENV
  cat > "$CR/hbase-env.sh" <<ENV
# stage-4 o52 conf-rs (B3a as filed + A4). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=3g
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_CLASSPATH=$C/cp/slowput.jar
export HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g -XX:+UseG1GC -XX:NativeMemoryTracking=summary -Xloggc:\${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
ENV
  say "conf: L=$1 max.callqueue.size=$2"
}

set_L() {   # online edit of conf-rs (no restart): remove any L line, add L=$1
  sed -i '/<name>hbase.ipc.server.max.callqueue.length<\/name>/d' "$CR/hbase-site.xml"
  sed -i "s#</configuration>#  <property><name>hbase.ipc.server.max.callqueue.length</name><value>$1</value></property>\n</configuration>#" "$CR/hbase-site.xml"
  grep -o '<name>hbase.ipc.server.max.callqueue.length</name><value>[0-9]*</value>' "$CR/hbase-site.xml"
}

start_all() {
  mkdir -p "$HBASE_LOG_DIR" "$HBASE_PID_DIR"; touch "$GATE"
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
  touch "$GATE"   # open the gate first (B4)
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
  local rp L=$1 Q tot b nmt nmtt rss cc
  rp=$(pidof_daemon regionserver); Q=$O/mem-$L; mkdir -p "$Q"
  $JCMD "$rp" GC.run > /dev/null; sleep 1; $JCMD "$rp" GC.run > /dev/null; sleep 1
  $JCMD "$rp" GC.class_histogram > "$Q/histogram-full.txt" 2>&1
  $JCMD "$rp" VM.native_memory summary > "$Q/nmt.txt" 2>&1
  rss=$(awk '/VmRSS/{print $2}' /proc/$rp/status)
  awk 'NR<=3 || $4=="[B" || $4=="[C" || /ServerCall|CallRunner|SimpleServerRpcConnection|HeapByteBuffer|LinkedBlockingQueue|PoolChunk/ || /^Total/' "$Q/histogram-full.txt" > "$Q/histogram-excerpt.txt"
  gzip -f "$Q/histogram-full.txt"
  tot=$(awk '/^Total/{print $3}' "$Q/histogram-excerpt.txt")
  b=$(awk '$4=="[B"{print $3}' "$Q/histogram-excerpt.txt" | head -1)
  cc=$(awk '$4=="[C"{print $3}' "$Q/histogram-excerpt.txt" | head -1)
  nmt=$(sed -n 's/.*- *Internal (reserved=[0-9]*KB, committed=\([0-9]*\)KB).*/\1/p' "$Q/nmt.txt" | head -1)
  nmtt=$(sed -n 's/^Total: reserved=[0-9]*KB, committed=\([0-9]*\)KB.*/\1/p' "$Q/nmt.txt" | head -1)
  echo "MEM $L epoch=$(date +%s.%3N) histTotal=$tot bytesB=$b bytesC=$cc nmtInternalKB=$nmt nmtTotalKB=$nmtt vmrssKB=$rss" | tee -a "$O/mem.txt"
  echo "$(jmx) label=$L" | tee -a "$O/jmx-points.txt"
}

start_sampler() { ( exec python3 "$HN/jmxread.py" --loop 1 ) > "$O/samples.txt" 2>&1 & SAMPLER=$!; say "sampler pid $SAMPLER"; }
stop_sampler() { kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; say "sampler stopped"; }
mark() { echo "MARK $1 epoch=$(date +%s.%3N)" | tee -a "$O/marks.txt"; }

flood() {   # foreground: $1 = label, then CqFlood args
  local L=$1; shift
  java -Xmx4g -XX:MaxDirectMemorySize=4g -cp "$(cat "$C/cq.cp")" CqFlood "$@" > "$O/cq-$L.out" 2>&1
  local rc=$?; echo "CQRUN $L rc=$rc args=[$*]" | tee -a "$O/marks.txt"
  grep -E '^CQ (SENT|FINAL|firstTooBig|firstOther|location)' "$O/cq-$L.out" | cut -c1-300
  return $rc
}
flood_bg() { local L=$1; shift; ( exec java -Xmx4g -XX:MaxDirectMemorySize=4g -cp "$(cat "$C/cq.cp")" CqFlood "$@" ) > "$O/cq-$L.out" 2>&1 & echo $!; }
cqline() { grep -E '^CQ (HOLD|SENT)' "$O/cq-$1.out" | tail -1; }
sleep_until() { local w; w=$(python3 -c "import time;print(max(0.0,$1-time.time()))"); sleep "$w"; }
wait_flood() {   # $1 pid, $2 label
  for i in $(seq 1 900); do kill -0 "$1" 2>/dev/null || break; sleep 1; done
  kill -0 "$1" 2>/dev/null && { say "flood $2 still alive after 900 s -> kill"; kill "$1"; }
  wait "$1" 2>/dev/null; mark "FLOOD_EXIT_$2"
  grep -E '^CQ (FINAL|firstTooBig|firstOther)' "$O/cq-$2.out" | cut -c1-300
}
wait_queue_empty() {
  local t0=$(date +%s) n
  while :; do
    n=$(jmx | sed -n 's/.* numCallsInGeneralQueue=\([0-9]*\).*/\1/p')
    [ "$n" = 0 ] && { say "general queue empty"; break; }
    [ $(( $(date +%s)-t0 )) -gt 300 ] && { say "general queue NOT empty after 300 s: $n"; break; }
    sleep 2
  done
  sleep 5
}

validity() {   # $1 = expected L (effective)
  local rp; rp=$(pidof_daemon regionserver)
  tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|UseG1|UseConc|UseParallel|NativeMemory' | tr '\n' ' ' | tee "$O/rs-cmdline.txt"; echo
  grep -h 'Instantiated default.FPBQ' "$(rslog)" | tee "$O/rs-instantiated.txt"
  grep -hE 'Creating org.apache.hadoop.hbase.ipc.[A-Za-z]*RpcServer' "$(rslog)" | cut -c1-200 | tee "$O/rs-rpcserver.txt"
  curl -s http://localhost:16030/conf > "$O/rs-conf.xml"
  for k in hbase.ipc.server.max.callqueue.length hbase.ipc.server.callqueue.type hbase.regionserver.handler.count \
           hbase.ipc.server.callqueue.handler.factor hbase.ipc.server.max.callqueue.size hbase.rpc.server.impl \
           hbase.server.allocator.pool.enabled hbase.ipc.server.read.threadpool.size; do
    grep -oE "<name>$k</name><value>[^<]*</value>" "$O/rs-conf.xml" | head -1
  done | tee "$O/rs-conf-keys.txt"
  grep -q "default.FPBQ.Fifo with queueClass=class java.util.concurrent.LinkedBlockingQueue; numCallQueues=1, maxQueueLength=$1, handlerCount=10" "$O/rs-instantiated.txt" \
    && say "VALID config L=$1" || say "INVALID config (expected L=$1)"
}

boot() {   # $1 = start label, $2 = L or unset, $3 = max.callqueue.size, $4 = effective L
  export HBASE_LOG_DIR=$OUTB/$1; O=$HBASE_LOG_DIR
  rm -rf "$O"; mkdir -p "$O"
  write_conf "$2" "$3"
  cp "$CM/hbase-site.xml" "$O/conf-master-hbase-site.xml"; cp "$CR/hbase-site.xml" "$O/conf-rs-hbase-site.xml"; cp "$CR/hbase-env.sh" "$O/conf-rs-hbase-env.sh"
  start_all || return 1
  wait_regions 3 || return 1
  validity "$4"
  # sequential warm-up with the gate open (A5): 20 x 1 KiB and 2 x 1 MiB puts must all succeed
  flood warm1 20 1 1024 "W$1a-" -1; flood warm2 2 1 $MIB "W$1b-" -1
  grep -q 'FINAL.*done_ok=20 ' "$O/cq-warm1.out" && grep -q 'FINAL.*done_ok=2 ' "$O/cq-warm2.out" && say "warm-up OK" || say "WARM-UP FAILED"
  sleep 15
  start_sampler
  return 0
}

sub_main() {   # $1 sub label, $2 N, $3 valueBytes, $4 hold s, $5 P offset, $6 P2 offset. 1 connection. MEM at B0, P, P2.
  local S=$1 N=$2 VB=$3 HOLD=$4 t0 fp
  say "----- sub-run $S: $N puts x $VB B, 1 connection, hold $HOLD s"
  mem "$S.B0"
  gate_close "$S"
  t0=$(date +%s.%3N); fp=$(flood_bg "$S" "$N" 1 "$VB" "$S-" "$HOLD"); mark "FLOOD_START_$S"; say "flood pid $fp"
  sleep_until "$t0 + $5"; mark "P_BEGIN_$S"; mem "$S.P"; say "t+$5: $(cqline "$S")"
  sleep_until "$t0 + $6"; mem "$S.P2"; say "t+$6: $(cqline "$S")"
  sleep_until "$t0 + $HOLD"; say "t+$HOLD: $(cqline "$S")"; gate_open "$S"
  wait_flood "$fp" "$S"
  wait_queue_empty
}

sub_race() {   # $1 N, $2 valueBytes, $3 hold, $4 P offset. 8 connections (recorded-only memory)
  local S=race t0 fp
  say "----- sub-run race: $1 puts x $2 B, 8 connections, hold $3 s"
  mem "$S.B0"
  gate_close "$S"
  t0=$(date +%s.%3N); fp=$(flood_bg "$S" "$1" 8 "$2" "R-" "$3"); mark "FLOOD_START_$S"
  sleep_until "$t0 + $4"; mem "$S.P"; say "t+$4: $(cqline "$S")"
  sleep_until "$t0 + $3"; gate_open "$S"
  wait_flood "$fp" "$S"
  wait_queue_empty
}

sub_online() {   # $1 lower value, $2 raise value, $3 N, $4 valueBytes, $5 hold, $6 P offset; update_config sent with the gate open and the queue empty
  local SN t0 fp ph to
  SN=$(curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' | python3 -c 'import json,sys;print(json.load(sys.stdin)["beans"][0]["tag.serverName"])')
  say "servername $SN"
  for to in "$1" "$2"; do
    ph=on$to
    say "----- sub-run $ph: set L=$to, update_config, $3 puts x $4 B, hold $5 s"
    set_L "$to"; mark "UPDATE_$ph"; shell "update_config '$SN'" > "$O/shell-update$to.out"; mark "UPDATE_DONE_$ph"
    grep -E 'ERROR|Exception|Took' "$O/shell-update$to.out" | head -3
    sleep 15
    grep -h 'Reloading the configuration from disk' "$(rslog)" | sed "s/^/$ph: /" | tail -2
    grep -h 'Requested soft limit' "$(rslog)" > "$O/warn-lines.txt"; say "$ph: WARN lines so far: $(wc -l < "$O/warn-lines.txt")"
    mem "$ph.B0"
    gate_close "$ph"
    t0=$(date +%s.%3N); fp=$(flood_bg "$ph" "$3" 1 "$4" "$ph-" "$5"); mark "FLOOD_START_$ph"
    sleep_until "$t0 + $6"; mem "$ph.P"; say "t+$6: $(cqline "$ph")"
    sleep_until "$t0 + $5"; gate_open "$ph"
    wait_flood "$fp" "$ph"
    wait_queue_empty
  done
  grep -h 'Reloading the configuration from disk' "$(rslog)" > "$O/reload-lines.txt"; say "reload lines: $(wc -l < "$O/reload-lines.txt")"
}

sub_drain() {   # $1 N, $2 valueBytes, $3 max in flight. Gate open; then drainU unpaced (recorded only)
  say "----- sub-run drain (gate open, <= $3 in flight)"
  mark "FLOOD_START_drain"; flood drain "$1" 1 "$2" "D-" 0 "$3"; mark "FLOOD_EXIT_drain"
  wait_queue_empty
  say "----- sub-run drainU (gate open, unpaced; recorded only)"
  mark "FLOOD_START_drainU"; flood drainU "$1" 1 "$2" "DU-" 0; mark "FLOOD_EXIT_drainU"
  wait_queue_empty
}

finish() {
  stop_sampler
  grep -c 'Requested soft limit' "$(rslog)" | sed 's/^/softLimitWarnLines=/' | tee -a "$O/marks.txt"
  cp "$(rslog)" "$O/rs.log.copy" 2>/dev/null
  stop_all
}

G=1073741824; G4=4294967296
cluster() {   # $1 = start name
  case $1 in
    L10)  boot L10 10 $G4 10 || { stop_all; return 1; }; sub_main main 400 $MIB 120 30 90; sub_race 400 $MIB 60 45; sub_drain 400 $MIB 10; finish ;;
    L50)  boot L50 50 $G4 50 || { stop_all; return 1; }; sub_main main 400 $MIB 120 30 90; finish ;;
    U100) boot U100 unset $G4 100 || { stop_all; return 1; }; sub_main main 400 $MIB 120 30 90; sub_online 20 400 400 $MIB 60 45; finish ;;
    L200) boot L200 200 $G4 200 || { stop_all; return 1; }; sub_main main 400 $MIB 120 30 90; finish ;;
    PC)   boot PC 200 52428800 200 || { stop_all; return 1; }; sub_main main 400 $MIB 120 30 90; finish ;;
    SC)   boot SC unset $G4 100 || { stop_all; return 1; }; sub_main main 400 524288 120 30 90; finish ;;
    # pre-freeze instrument checks (small; not readings of the claim): every band exercised once
    IC)   boot IC 5 $G 5 || { stop_all; return 1; }; sub_main main 40 65536 40 15 25; sub_race 40 65536 30 20; sub_online 3 400 40 65536 30 20; sub_drain 40 65536 5; finish ;;
    ICP)  boot ICP 200 1100000 200 || { stop_all; return 1; }; sub_main main 40 65536 40 15 25; finish ;;
    *) echo "unknown start $1"; return 2 ;;
  esac
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  mkdir -p "$C/cp/cls" "$C/cp/gate"
  write_conf 10 $G4
  local HCP; HCP=$("$H/bin/hbase" --config "$CM" --internal-classpath classpath)
  run javac -source 8 -target 8 -cp "$HCP" -d "$C/cp/gate" "$HN/cq/SlowPutGate.java"
  run jar cf "$C/cp/slowput.jar" -C "$C/cp/gate" SlowPutGate.class
  jar tf "$C/cp/slowput.jar"
  run javac -source 8 -target 8 -cp "$HCP" -d "$C/cp/cls" "$HN/cq/CqFlood.java"
  echo "$(ls "$H"/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')$C/cp/cls:$HCP" > "$C/cq.cp"
  java -cp "$(cat "$C/cq.cp")" CqFlood --selftest | tee "$C/cq-selftest.txt"
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -h /mydata | tail -1
}

setup() {
  export HBASE_LOG_DIR=$OUTB/setup; O=$HBASE_LOG_DIR
  rm -rf "$D" "$O"; mkdir -p "$D" "$O"
  write_conf 10 $G4
  start_all || { stop_all; return 1; }
  wait_regions 2 || { stop_all; return 1; }
  shell "create 'cq', {NAME => 'f'}, {METADATA => {'SPLIT_POLICY' => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}}
alter 'cq', METHOD => 'table_att', 'coprocessor' => '|SlowPutGate|1001|gate.file=$GATE'
describe 'cq'
put 'cq', 'warm', 'f:q', 'x'
get 'cq', 'warm'
list" | tee "$O/shell-create.out"
  sleep 5; jmx
  stop_all
}

case $MODE in
  precheck) precheck ;;
  setup) setup ;;
  instcheck) for a in IC ICP; do "$0" cluster "$a"; done ;;
  cluster) cluster "${2:?start name}" ;;
  all) for a in L10 L50 U100 L200 PC SC; do "$0" cluster "$a"; done ;;
esac
say "final java:"; javas
echo "=== cluster-run.sh $MODE ${2:-} end $(ts)"
