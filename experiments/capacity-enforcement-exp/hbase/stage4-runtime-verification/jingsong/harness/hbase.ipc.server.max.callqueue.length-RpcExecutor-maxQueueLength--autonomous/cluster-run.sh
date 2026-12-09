#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A8, 2026-12-08), order 53, hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength--autonomous.
# Adapted from the order-51 cluster-run.sh (itself from order 43). Runs ON the node (pc72). Pseudo-distributed HBase
# 2.6.7 on the local FS: HBase-managed ZooKeeper, HMaster and one HRegionServer in separate JVMs started with
# hbase-daemon.sh --config (ssh to localhost fails on these nodes). conf-master: ZK + master (heap 1g, G1).
# conf-rs: RS with the B3a keys as filed: handler.count 10, callqueue.handler.factor 0.1 (-> 1 general queue),
# callqueue.type fifo, read.ratio 0, max.callqueue.size 1 GiB (128 MiB in boot K4, 64 MiB in the instcheck boot),
# hbase.ipc.server.max.callqueue.length per boot (unset / 50 / 250 / 1000); A5: hbase.netty.rpcserver.allocator=unpooled,
# -Xms4g -Xmx4g G1 (HBASE_HEAPSIZE 4g as filed, G1 explicit), -XX:MaxDirectMemorySize=4g, NMT summary, GC log.
# Hold (A5, replaces the 1-h SleepObserver): QueueHoldObserver.prePut sleeps while the flag file EXISTS, then bypasses.
# hold = touch, release = rm. Client (A5): QueueFlood, one AsyncConnection, W puts of 512 KiB, second burst at +20 s.
# Usage: cluster-run.sh precheck | setup | instcheck | boot <K0|K1|K2|K3|K4> | all
set -uo pipefail
MODE=${1:?precheck|setup|instcheck|boot NAME|all}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS HBASE_CLASSPATH HBASE_CONF_DIR
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength-run1
HN=$R/harness
C=$R/cluster; H=$C/hbase; CM=$C/conf-master; CR=$C/conf-rs; D=$C/data; OUTB=$C/out
FLAG=$C/hold.flag
mkdir -p "$C" "$OUTB"
export HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-${MODE}${2:+-$2}.log
exec > >(tee -a "$LOG") 2>&1
JCMD=$JAVA_HOME/bin/jcmd
VB=524288; HOLD=60; B2AT=20; GIB=1073741824
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE ${2:-} start $(ts) host $(hostname -s)"
grep -q ' o53 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o53: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-220; }
ports_busy() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; }
pidof_daemon() { cat "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid" 2>/dev/null; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
mlog() { ls "$HBASE_LOG_DIR"/hbase-*-master-*.log 2>/dev/null | head -1; }
jmx() { python3 "$HN/jmxread.py" snap; }
shell() { echo "$1" | "$H/bin/hbase" --config "$CM" shell -n 2>&1; }
hold_on() { touch "$FLAG"; mark "HOLD_ON${1:+_$1}"; }
hold_off() { rm -f "$FLAG"; mark "HOLD_OFF${1:+_$1}"; }

site_common() {
  cat <<XML
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/root</value></property>
  <property><name>hbase.wal.dir</name><value>file://$D/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$D/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$D/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
  <property><name>qhold.flag.path</name><value>$FLAG</value></property>
XML
}

write_conf() {   # $1 = L for hbase.ipc.server.max.callqueue.length, or "unset"; $2 = max.callqueue.size (bytes)
  rm -rf "$CM" "$CR"; mkdir -p "$CM" "$CR"
  cp -r "$H"/conf/* "$CM/"; cp -r "$H"/conf/* "$CR/"
  { echo '<?xml version="1.0"?>'; echo '<configuration>'; site_common; echo '</configuration>'; } > "$CM/hbase-site.xml"
  { echo '<?xml version="1.0"?>'; echo '<configuration>'; site_common; cat <<XML
  <property><name>hbase.netty.rpcserver.allocator</name><value>unpooled</value></property>
  <property><name>hbase.regionserver.handler.count</name><value>10</value></property>
  <property><name>hbase.ipc.server.callqueue.handler.factor</name><value>0.1</value></property>
  <property><name>hbase.ipc.server.callqueue.type</name><value>fifo</value></property>
  <property><name>hbase.ipc.server.callqueue.read.ratio</name><value>0</value></property>
  <property><name>hbase.ipc.server.max.callqueue.size</name><value>${2:-$GIB}</value></property>
XML
    [ "$1" = unset ] || echo "  <property><name>hbase.ipc.server.max.callqueue.length</name><value>$1</value></property>"
    echo '</configuration>'; } > "$CR/hbase-site.xml"
  cat > "$CM/hbase-env.sh" <<ENV
# stage-4 o53 conf-master (B3a as amended). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=1g
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_CLASSPATH=$C/cp/qhold.jar
ENV
  cat > "$CR/hbase-env.sh" <<ENV
# stage-4 o53 conf-rs (B3a as amended). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_CLASSPATH=$C/cp/qhold.jar
export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:+UseG1GC -XX:MaxDirectMemorySize=4g -XX:NativeMemoryTracking=summary -Xloggc:\${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
ENV
  say "conf: max.callqueue.length=$1 max.callqueue.size=${2:-$GIB}"
}

set_L() {   # online edit of conf-rs (no restart): drop any line of the key, add it with value $1
  python3 - "$CR/hbase-site.xml" "$1" <<'PY'
import sys
p, v = sys.argv[1], sys.argv[2]
k = "hbase.ipc.server.max.callqueue.length"
lines = [l for l in open(p).read().split("\n") if "<name>%s</name>" % k not in l]
i = lines.index("</configuration>")
lines.insert(i, "  <property><name>%s</name><value>%s</value></property>" % (k, v))
open(p, "w").write("\n".join(lines))
PY
  grep -o '<name>hbase.ipc.server.max.callqueue.length</name><value>[0-9]*</value>' "$CR/hbase-site.xml"
}

start_all() {
  mkdir -p "$HBASE_LOG_DIR" "$HBASE_PID_DIR"; rm -f "$FLAG"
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
  rm -f "$FLAG"   # release the hold first (B4)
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
  awk 'NR<=3 || $4=="[B" || $4=="[C" || /io.netty|ServerCall|CallRunner|NettyServerCall|LinkedBlockingQueue|MonitoredRPC/ || /^Total/' "$Q/histogram-full.txt" > "$Q/histogram-excerpt.txt"
  gzip -f "$Q/histogram-full.txt"
  tot=$(awk '/^Total/{print $3}' "$Q/histogram-excerpt.txt")
  b=$(awk '$4=="[B"{print $3}' "$Q/histogram-excerpt.txt" | head -1)
  nmt=$(sed -n 's/.*- *Internal (reserved=[0-9]*KB, committed=\([0-9]*\)KB).*/\1/p' "$Q/nmt.txt" | head -1)
  nmtt=$(sed -n 's/^Total: reserved=[0-9]*KB, committed=\([0-9]*\)KB.*/\1/p' "$Q/nmt.txt" | head -1)
  echo "MEM $L epoch=$(date +%s.%3N) histTotal=${tot:-NA} bytesB=${b:-NA} nmtInternalKB=${nmt:-NA} nmtTotalKB=${nmtt:-NA} vmrssKB=${rss:-NA}" | tee -a "$O/mem.txt"
  echo "$(jmx) label=$L" | tee -a "$O/jmx-points.txt"
}

start_sampler() { ( exec python3 "$HN/jmxread.py" --loop 1 ) > "$O/samples.txt" 2>&1 & SAMPLER=$!; say "sampler pid $SAMPLER"; }
stop_sampler() { kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; say "sampler stopped"; }
mark() { echo "MARK $1 epoch=$(date +%s.%3N)" | tee -a "$O/marks.txt"; }

flood() {   # foreground: $1 = label, then QueueFlood args
  local L=$1; shift
  java -Xmx4g -XX:MaxDirectMemorySize=4g -cp "$(cat "$C/qf.cp")" QueueFlood "$@" > "$O/qf-$L.out" 2>&1
  local rc=$?; echo "QFRUN $L rc=$rc args=[$*]" | tee -a "$O/marks.txt"
  grep -E '^QF (SENT|FINAL|firstTooBig|firstOther|location)' "$O/qf-$L.out" | cut -c1-300
  return $rc
}
flood_bg() { local L=$1; shift; ( exec java -Xmx4g -XX:MaxDirectMemorySize=4g -cp "$(cat "$C/qf.cp")" QueueFlood "$@" ) > "$O/qf-$L.out" 2>&1 & echo $!; }
qfline() { grep -E '^QF (HOLD|SENT|BURST2)' "$O/qf-$1.out" | tail -1; }
sleep_until() { local w; w=$(python3 -c "import time;print(max(0.0,$1-time.time()))"); sleep "$w"; }
wait_flood() {   # $1 pid, $2 label
  for i in $(seq 1 900); do kill -0 "$1" 2>/dev/null || break; sleep 1; done
  kill -0 "$1" 2>/dev/null && { say "flood $2 still alive after 900 s -> kill"; kill "$1"; }
  wait "$1" 2>/dev/null; mark "FLOOD_EXIT_$2"
  grep -E '^QF (BURST2|FINAL|firstTooBig|firstOther)' "$O/qf-$2.out" | cut -c1-300
}
wait_queue_empty() {
  local t0=$(date +%s) n a
  while :; do
    n=$(jmx | sed -n 's/.* numCallsInGeneralQueue=\([0-9]*\).*/\1/p'); a=$(jmx | sed -n 's/.* numActiveGeneralHandler=\([0-9]*\).*/\1/p')
    [ "$n" = 0 ] && [ "$a" = 0 ] && { say "general queue empty, no active handler"; break; }
    [ $(( $(date +%s)-t0 )) -gt 300 ] && { say "general queue NOT empty after 300 s: $n active $a"; break; }
    sleep 2
  done
  sleep 3
}

validity() {   # $1 = expected maxQueueLength in the Instantiated line
  local rp; rp=$(pidof_daemon regionserver)
  tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|UseG1|UseConc|NativeMemory' | tr '\n' ' ' | tee "$O/rs-cmdline.txt"; echo
  grep -h 'Instantiated default.FPBQ' "$(rslog)" | tee "$O/rs-instantiated.txt"
  grep -hE 'Using .* for buffer allocation' "$(rslog)" | head -2 | tee "$O/rs-allocator.txt"
  curl -s http://localhost:16030/conf > "$O/rs-conf.xml"
  for k in hbase.ipc.server.max.callqueue.length hbase.ipc.server.callqueue.type hbase.regionserver.handler.count \
           hbase.ipc.server.callqueue.handler.factor hbase.ipc.server.max.callqueue.size hbase.netty.rpcserver.allocator \
           hbase.ipc.server.callqueue.balancer.class; do
    grep -oE "<name>$k</name><value>[^<]*</value>" "$O/rs-conf.xml" | head -1 || echo "$k: (not in /conf)"
  done | tee "$O/rs-conf-keys.txt"
  grep -q "default.FPBQ.Fifo with queueClass=class java.util.concurrent.LinkedBlockingQueue; numCallQueues=1, maxQueueLength=$1, handlerCount=10" "$O/rs-instantiated.txt" \
    && say "VALID config maxQueueLength=$1" || say "INVALID config (expected maxQueueLength=$1)"
}

boot() {   # $1 = boot label, $2 = L or unset, $3 = expected maxQueueLength, $4 = max.callqueue.size (default 1 GiB)
  export HBASE_LOG_DIR=$OUTB/$1; O=$HBASE_LOG_DIR
  rm -rf "$O"; mkdir -p "$O"
  write_conf "$2" "${4:-$GIB}"
  cp "$CM/hbase-site.xml" "$O/conf-master-hbase-site.xml"; cp "$CR/hbase-site.xml" "$O/conf-rs-hbase-site.xml"; cp "$CR/hbase-env.sh" "$O/conf-rs-hbase-env.sh"
  start_all || return 1
  wait_regions 3 || return 1
  validity "$3"
  SN=$(curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' | python3 -c 'import json,sys;print(json.load(sys.stdin)["beans"][0]["tag.serverName"])')
  say "servername $SN"
  # sequential warm-up with no hold: 20 x 1 KiB and 4 x 128 KiB puts must all succeed (discarded)
  flood warm1 20 1 1024 "W$1a-" -1; flood warm2 20 1 "$VB" "W$1b-" -1
  grep -q 'FINAL.*done_ok=20 ' "$O/qf-warm1.out" && grep -q 'FINAL.*done_ok=20 ' "$O/qf-warm2.out" && say "warm-up OK" || say "WARM-UP FAILED"
  sleep 15
  start_sampler
  return 0
}

update() {   # $1 = phase label of the next phase, $2 = new value. Sent with no hold and the general queue empty.
  local before after wb wa
  before=$(grep -c 'Reloading the configuration from disk' "$(rslog)"); wb=$(grep -c 'Requested soft limit' "$(rslog)")
  set_L "$2"; mark "UPDATE_$1_to_$2"; shell "update_config '$SN'" > "$O/shell-update-$1.out"; mark "UPDATE_DONE_$1"
  grep -E 'ERROR|Exception|Took' "$O/shell-update-$1.out" | head -3
  sleep 5
  after=$(grep -c 'Reloading the configuration from disk' "$(rslog)"); wa=$(grep -c 'Requested soft limit' "$(rslog)")
  echo "UPDATE $1 value=$2 reloadLinesBefore=$before reloadLinesAfter=$after warnLinesBefore=$wb warnLinesAfter=$wa" | tee -a "$O/updates.txt"
  grep -h 'Requested soft limit' "$(rslog)" | tail -n +$((wb+1)) | sed "s/^/WARNLINE $1 /" | cut -c1-400 | tee -a "$O/updates.txt"
}

phase() {   # $1 = phase label, $2 = W puts per burst, $3 = second burst at +B2AT s (1) or not (0).
           # Hold HOLD s; MEM at B0 (before the hold) and at P (t0+40).
  local S=$1 n=$2 b=$3 t0 fp
  say "----- phase $S: $n puts x $VB B (second burst: $b), 1 connection, hold $HOLD s"
  mem "$S.B0"
  hold_on "$S"
  t0=$(date +%s.%3N); fp=$(flood_bg "$S" "$n" 1 "$VB" "$S-" "$HOLD" 0 "$([ "$b" = 1 ] && echo $B2AT || echo 0)"); mark "FLOOD_START_$S"; say "flood pid $fp"
  sleep_until "$t0 + 40"; mark "P_$S"; mem "$S.P"; say "t+40: $(qfline "$S")"
  sleep_until "$t0 + $HOLD"; say "t+$HOLD: $(qfline "$S")"; hold_off "$S"
  wait_flood "$fp" "$S"
  wait_queue_empty
}

finish() {
  stop_sampler
  grep -c 'Requested soft limit' "$(rslog)" | sed 's/^/softLimitWarnLines=/' | tee -a "$O/marks.txt"
  cp "$(rslog)" "$O/rs.log.copy" 2>/dev/null
  stop_all
}

bootrun() {   # $1 = boot name (A6)
  case $1 in
    K0) boot K0 unset 100 || { stop_all; return 1; }
        phase Munset 200 1; finish ;;
    K1) boot K1 50 50 || { stop_all; return 1; }
        phase M50 200 1; phase O1 500 1; update O2 200; phase O2 500 1; update O3 400; phase O3 500 1; finish ;;
    K2) boot K2 250 250 || { stop_all; return 1; }
        phase M250 400 1; finish ;;
    K3) boot K3 1000 1000 || { stop_all; return 1; }
        phase M1000 1600 1; phase C2 300 0; finish ;;
    K4) boot K4 1000 1000 134217728 || { stop_all; return 1; }
        phase C1 1600 1; finish ;;
    *) echo "unknown boot $1"; return 2 ;;
  esac
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  mkdir -p "$C/cp/cls" "$C/cp/hold"
  write_conf unset
  local HCP; HCP=$("$H/bin/hbase" --config "$CM" --internal-classpath classpath)
  run javac -source 8 -target 8 -cp "$HCP" -d "$C/cp/hold" "$HN/cq/QueueHoldObserver.java"
  run jar cf "$C/cp/qhold.jar" -C "$C/cp/hold" QueueHoldObserver.class
  jar tf "$C/cp/qhold.jar"
  run javac -source 8 -target 8 -cp "$HCP" -d "$C/cp/cls" "$HN/cq/QueueFlood.java"
  echo "$(ls "$H"/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')$C/cp/cls:$HCP" > "$C/qf.cp"
  java -cp "$(cat "$C/qf.cp")" QueueFlood --selftest | tee "$C/qf-selftest.txt"
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -h /mydata | tail -1
}

setup() {
  export HBASE_LOG_DIR=$OUTB/setup; O=$HBASE_LOG_DIR
  rm -rf "$D" "$O"; mkdir -p "$D" "$O"
  write_conf unset
  start_all || { stop_all; return 1; }
  wait_regions 2 || { stop_all; return 1; }
  shell "create 'cq', {NAME => 'f'}, {METADATA => {'SPLIT_POLICY' => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}}
disable 'cq'
alter 'cq', METHOD => 'table_att', 'coprocessor' => '|QueueHoldObserver|1001|qhold.flag.path=$FLAG'
enable 'cq'
describe 'cq'
put 'cq', 'warm', 'f:q', 'x'
get 'cq', 'warm'
list" | tee "$O/shell-create.out"
  sleep 5; jmx
  stop_all
}

instcheck() {   # pre-freeze instrument check with the real hold and the real 512 KiB puts: L = 50, byte cap 64 MiB.
                # ic1: count cap binds (plateau 50, 340 count refusals incl. the second burst); update to 200
                # (accepted, no WARN); ic2: byte cap binds first (plateau 117, byte refusals); update to 400 (refused, WARN).
  boot IC 50 50 67108864 || { stop_all; return 1; }
  phase ic1 200 1; update ic2 200; phase ic2 500 1; update ic3 400
  finish
}

case $MODE in
  precheck) precheck ;;
  setup) setup ;;
  instcheck) instcheck ;;
  boot) bootrun "${2:?boot name}" ;;
  all) for a in K0 K1 K2 K3 K4; do "$0" boot "$a"; done ;;
esac
say "final java:"; javas
echo "=== cluster-run.sh $MODE ${2:-} end $(ts)"
