#!/usr/bin/env bash
# Cluster tier (B3 as amended A4-A8, 2026-12-08), order 54,
# hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous. Runs ON the node (pc99).
# Pseudo-distributed HBase 2.6.7 on the local FS: HBase-managed ZooKeeper, HMaster and one HRegionServer as separate
# JVMs started with hbase-daemon.sh --config (ssh to localhost fails on these nodes, A4).
# conf-master: ZK + master (-Xmx1g via HBASE_MASTER_OPTS, as filed). conf-rs: the filed B3a keys + allocator=unpooled (A6),
# RS opts as filed (-Xms2g -Xmx2g -XX:MaxDirectMemorySize=2g -XX:NativeMemoryTracking=summary; HBASE_OPTS unset -> CMS).
# Workload: the filed PE command (300 threads, one connection, 1 MiB values, autoFlush) + --splitPolicy=Disabled (A5);
# PE client heap 16g (A9, runbook defect D1: 3g OOMs at thread start, ~40 MiB of histograms per PE thread).
# Usage: cluster-run.sh precheck | instcheck | phase <D|L10|L50|L200|PC|ON> | all
set -uo pipefail
MODE=${1:?precheck|instcheck|phase NAME|all}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS HBASE_CLASSPATH HBASE_CONF_DIR HBASE_HEAPSIZE
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2-run1
HN=$R/harness
C=$R/cluster; H=$C/hbase; CM=$C/conf-master; CR=$C/conf-rs; D=$C/data; OUTB=$C/out
mkdir -p "$C" "$OUTB"
export HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-${MODE}${2:+-$2}.log
exec > >(tee -a "$LOG") 2>&1
JCMD=$JAVA_HOME/bin/jcmd
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE ${2:-} start $(ts) host $(hostname -s)"
grep -q ' o54 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o54: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-220; }
ports_busy() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; }
pidof_daemon() { cat "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid" 2>/dev/null; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
mlog() { ls "$HBASE_LOG_DIR"/hbase-*-master-*.log 2>/dev/null | head -1; }
jmx() { python3 "$HN/jmxread.py" snap; }
mark() { echo "MARK $1 epoch=$(date +%s.%3N)" | tee -a "$O/marks.txt"; }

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

write_conf() {   # $1 = L ("unset" = key absent), $2 = hbase.ipc.server.max.callqueue.size
  rm -rf "$CM" "$CR"; mkdir -p "$CM" "$CR"
  cp -r "$H"/conf/* "$CM/"; cp -r "$H"/conf/* "$CR/"
  { echo '<?xml version="1.0"?>'; echo '<configuration>'; site_common; echo '</configuration>'; } > "$CM/hbase-site.xml"
  { echo '<?xml version="1.0"?>'; echo '<configuration>'; site_common; cat <<XML
  <property><name>hbase.regionserver.handler.count</name><value>4</value></property>
  <property><name>hbase.ipc.server.callqueue.handler.factor</name><value>0.1</value></property>
  <property><name>hbase.ipc.server.callqueue.type</name><value>fifo</value></property>
  <property><name>hbase.ipc.server.max.callqueue.size</name><value>$2</value></property>
  <property><name>hbase.coprocessor.user.region.classes</name><value>o54.SlowPutObserver</value></property>
  <property><name>o54.sleep.ms</name><value>500</value></property>
  <property><name>hbase.netty.rpcserver.allocator</name><value>unpooled</value></property>
XML
    [ "$1" = unset ] || echo "  <property><name>hbase.ipc.server.max.callqueue.length</name><value>$1</value></property>"
    echo '</configuration>'; } > "$CR/hbase-site.xml"
  cat > "$CM/hbase-env.sh" <<ENV
# stage-4 o54 conf-master (B3a as amended A4). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_MASTER_OPTS="-Xmx1g"
ENV
  cat > "$CR/hbase-env.sh" <<ENV
# stage-4 o54 conf-rs (B3a as filed). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:MaxDirectMemorySize=2g -XX:NativeMemoryTracking=summary"
ENV
  say "conf: L=$1 max.callqueue.size=$2"
}

set_L() {   # online edit of conf-rs (no restart); the key is present in every ON/instcheck conf
  sed -i "s#<name>hbase.ipc.server.max.callqueue.length</name><value>[0-9]*</value>#<name>hbase.ipc.server.max.callqueue.length</name><value>$1</value>#" "$CR/hbase-site.xml"
  grep -o '<name>hbase.ipc.server.max.callqueue.length</name><value>[0-9]*</value>' "$CR/hbase-site.xml"
}

start_all() {
  mkdir -p "$HBASE_LOG_DIR" "$HBASE_PID_DIR"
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
  sleep 3
}

waitpid_gone() { local p=$1 s=$2; for i in $(seq 1 "$s"); do kill -0 "$p" 2>/dev/null || return 0; sleep 1; done; return 1; }

stop_all() {
  local mp rp zp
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

mem() {   # $1 = label. NMT summary first (no GC), then the live histogram (full GC), VmRSS. Internal = the frames (A6).
  local rp L=$1 Q tot nsc cr nmt nmtt rss
  rp=$(pidof_daemon regionserver); Q=$O/mem-$L; mkdir -p "$Q"
  local e=$(date +%s.%3N)
  $JCMD "$rp" VM.native_memory summary > "$Q/nmt.txt" 2>&1
  rss=$(awk '/VmRSS/{print $2}' /proc/$rp/status)
  $JCMD "$rp" GC.class_histogram > "$Q/histogram-full.txt" 2>&1
  awk 'NR<=3 || $4=="[B" || /io.netty|ServerCall|CallRunner|LinkedBlockingQueue\$Node/ || /^Total/' "$Q/histogram-full.txt" > "$Q/histogram-excerpt.txt"
  gzip -f "$Q/histogram-full.txt"
  tot=$(awk '/^Total/{print $3}' "$Q/histogram-excerpt.txt")
  nsc=$(awk '$4=="org.apache.hadoop.hbase.ipc.NettyServerCall"{print $2}' "$Q/histogram-excerpt.txt" | head -1)
  cr=$(awk '$4=="org.apache.hadoop.hbase.ipc.CallRunner"{print $2}' "$Q/histogram-excerpt.txt" | head -1)
  nmt=$(sed -n 's/.*- *Internal (reserved=[0-9]*KB, committed=\([0-9]*\)KB).*/\1/p' "$Q/nmt.txt" | head -1)
  nmtt=$(sed -n 's/^Total: reserved=[0-9]*KB, committed=\([0-9]*\)KB.*/\1/p' "$Q/nmt.txt" | head -1)
  echo "MEM $L epoch=$e nmtInternalKB=${nmt:-NA} nmtTotalKB=${nmtt:-NA} histTotal=${tot:-NA} nettyServerCalls=${nsc:-0} callRunners=${cr:-0} vmrssKB=${rss:-NA}" | tee -a "$O/mem.txt"
}

start_sampler() { ( exec python3 "$HN/jmxread.py" --loop 1 ) > "$O/samples.txt" 2>&1 & SAMPLER=$!; say "sampler pid $SAMPLER"; }
stop_sampler() { kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; say "sampler stopped"; }
sleep_until() { local w; w=$(python3 -c "import time;print(max(0.0,$1-time.time()))"); sleep "$w"; }

pe() {   # $1 = label, $2 = timeout s, $3 = threads, $4 = rows. The filed PE command (B3c) + --splitPolicy (A5).
  HBASE_HEAPSIZE=16g timeout -k 20 "$2" "$H/bin/hbase" --config "$CM" pe \
    -Dhbase.client.retries.number=10000 -Dhbase.rpc.timeout=300000 -Dhbase.client.operation.timeout=3600000 \
    --nomapred --oneCon=true --table=o54 --valueSize=1048576 --autoFlush=true --rows="$4" \
    --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy randomWrite "$3" > "$O/pe-$1.out" 2>&1
}

servername() { curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' | python3 -c 'import json,sys;print(json.load(sys.stdin)["beans"][0]["tag.serverName"])'; }

update_L() {   # $1 = new L: edit conf-rs, then the priority-raised updateConfiguration RPC (A5)
  set_L "$1"; mark "UPDATE_$1"
  java -cp "$(cat "$C/tool.cp")" UpdateConf "$SN" > "$O/update-$1.out" 2>&1; local rc=$?
  mark "UPDATE_DONE_$1"; say "update L=$1 rc=$rc: $(grep -E 'UPDATECONF|Exception' "$O/update-$1.out" | head -2 | cut -c1-200)"
}

validity() {   # $1 = expected maxQueueLength in the Instantiated line
  local rp; rp=$(pidof_daemon regionserver)
  tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|UseG1|UseConc|UseParNew|NativeMemory' | tr '\n' ' ' | tee "$O/rs-cmdline.txt"; echo
  grep -h 'Instantiated default.FPBQ' "$(rslog)" | tee "$O/rs-instantiated.txt"
  grep -hE 'Using .* for buffer allocation' "$(rslog)" | head -2 | tee "$O/rs-allocator.txt"
  curl -s http://localhost:16030/conf > "$O/rs-conf.xml"
  for k in hbase.ipc.server.max.callqueue.length hbase.ipc.server.callqueue.type hbase.regionserver.handler.count \
           hbase.ipc.server.callqueue.handler.factor hbase.ipc.server.max.callqueue.size hbase.netty.rpcserver.allocator \
           hbase.coprocessor.user.region.classes o54.sleep.ms; do
    grep -oE "<name>$k</name><value>[^<]*</value>" "$O/rs-conf.xml" | head -1
  done | tee "$O/rs-conf-keys.txt"
  grep -q "default.FPBQ.Fifo with queueClass=class java.util.concurrent.LinkedBlockingQueue; numCallQueues=1, maxQueueLength=$1, handlerCount=4" "$O/rs-instantiated.txt" \
    && say "VALID config maxQueueLength=$1" || say "INVALID config (expected maxQueueLength=$1)"
}

boot() {   # $1 = phase label, $2 = L or unset, $3 = max.callqueue.size, $4 = expected maxQueueLength
  export HBASE_LOG_DIR=$OUTB/$1; O=$HBASE_LOG_DIR
  rm -rf "$O" "$D"; mkdir -p "$O" "$D"
  write_conf "$2" "$3"
  cp "$CM/hbase-site.xml" "$O/conf-master-hbase-site.xml"; cp "$CR/hbase-site.xml" "$O/conf-rs-hbase-site.xml"; cp "$CR/hbase-env.sh" "$O/conf-rs-hbase-env.sh"
  start_all || return 1
  wait_regions 2 || return 1
  validity "$4"
  SN=$(servername); say "servername $SN"
  # sequential warm-up (A7): one PE thread, 5 rows (below every limit); creates table o54 (Disabled split policy)
  mark WARMUP_START; pe warm 240 1 5; say "warm-up PE rc=$?"; mark WARMUP_END
  grep -E 'Finished|Exception' "$O/pe-warm.out" | head -5 | cut -c1-250
  sleep 15
  start_sampler
  sleep 5
  return 0
}

load() {   # $1 = duration s, $2 = threads; then "<offset> mem <label>" / "<offset> update <L>" pairs (sorted)
  local dur=$1 th=$2 t0 pp off act arg; shift 2
  mem B0; mark B0
  t0=$(date +%s.%3N); mark PE_START
  ( pe main "$dur" "$th" 100000; echo "PE exit rc=$?" >> "$O/pe-main.out" ) & pp=$!
  while [ $# -ge 3 ]; do
    off=$1 act=$2 arg=$3; shift 3
    sleep_until "$t0 + $off"
    case $act in
      mem) mem "$arg" ;;
      update) update_L "$arg" ;;
    esac
  done
  wait "$pp"; mark PE_EXIT
  tail -2 "$O/pe-main.out" | cut -c1-200
  sleep 10
}

finish() {
  stop_sampler
  grep -hE 'coprocessor o54.SlowPutObserver loaded' "$(rslog)" | head -2 | tee "$O/rs-cp-loaded.txt"
  grep -h 'Requested soft limit' "$(rslog)" > "$O/warn-lines.txt"; say "WARN lines: $(wc -l < "$O/warn-lines.txt")"
  grep -h 'Reloading the configuration from disk' "$(rslog)" > "$O/reload-lines.txt"; say "reload lines: $(wc -l < "$O/reload-lines.txt")"
  cp "$(rslog)" "$O/rs.log.copy" 2>/dev/null
  stop_all
  rm -rf "${D:?}"; say "data dir removed"
}

phase() {   # $1 = phase name
  case $1 in
    D)    boot D unset 1073741824 40 || { stop_all; return 1; }; load 180 300 120 mem P; finish ;;
    L10)  boot L10 10 1073741824 10 || { stop_all; return 1; }; load 180 300 120 mem P; finish ;;
    L50)  boot L50 50 1073741824 50 || { stop_all; return 1; }; load 180 300 120 mem P; finish ;;
    L200) boot L200 200 1073741824 200 || { stop_all; return 1; }; load 180 300 120 mem P; finish ;;
    PC)   boot PC 200 67108864 200 || { stop_all; return 1; }; load 180 300 120 mem P; finish ;;
    ON)   boot ON 200 1073741824 200 || { stop_all; return 1; }
          load 480 300 85 mem P200 90 update 20 175 mem P20 180 update 400 265 mem P400 270 update 240 460 mem P240; finish ;;
    *) echo "unknown phase $1"; return 2 ;;
  esac
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  mkdir -p "$C/cp/cls" "$C/cp/tool"
  write_conf 10 1073741824
  local HCP; HCP=$("$H/bin/hbase" --config "$CM" --internal-classpath classpath)
  run javac -source 8 -target 8 -cp "$HCP" -d "$C/cp/cls" "$HN/cp/SlowPutObserver.java"
  run jar cf "$H/lib/o54-cp.jar" -C "$C/cp/cls" o54
  jar tf "$H/lib/o54-cp.jar"
  run javac -source 8 -target 8 -cp "$HCP" -d "$C/cp/tool" "$HN/cp/UpdateConf.java"
  echo "$(ls "$H"/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')$C/cp/tool:$HCP" > "$C/tool.cp"
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -h /mydata | tail -1
}

instcheck() {   # pre-freeze instrument check, values outside the design: L=7, 30 PE threads, online 7 -> 3 -> 400
  boot IC 7 1073741824 7 || { stop_all; return 1; }
  load 130 30 50 mem P7 60 update 3 90 update 400 120 mem P3
  finish
}

case $MODE in
  precheck) precheck ;;
  instcheck) instcheck ;;
  phase) phase "${2:?phase name}" ;;
  all) for a in D L10 L50 L200 PC ON; do "$0" phase "$a"; done ;;
esac
say "final java:"; javas
echo "=== cluster-run.sh $MODE ${2:-} end $(ts)"
