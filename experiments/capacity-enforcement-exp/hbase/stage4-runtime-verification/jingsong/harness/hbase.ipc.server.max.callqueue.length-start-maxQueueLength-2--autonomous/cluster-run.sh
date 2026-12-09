#!/usr/bin/env bash
# Cluster tier (B3 as amended A4-A8), order 46, hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous.
# Adapted from order 44's cluster-run.sh. Runs ON the node (pc72). Pseudo-distributed HBase 2.6.7 on the local FS:
# HBase-managed ZooKeeper, HMaster and one HRegionServer in separate JVMs started with hbase-daemon.sh --config (ssh to
# localhost fails on these nodes). Two conf dirs (B3a): conf-master (ZK + master: MasterFifoRpcSchedulerFactory,
# handler.count 2, report handler 1 -> callHandlerCount 1, heap Netty allocator, HoldCreateObserver, release file, L,
# byte cap; -Xms3g -Xmx3g G1 (HBASE_OPTS=-XX:+UseG1GC, A4), NMT summary, GC log) and conf-rs (shipped defaults, heap 1g).
# Every arm is a full restart on the same data dir. A9 (2026-12-08, after cluster attempt 1): conf-rs pushes the
# RegionServer's BootstrapNodeManager poll of the master (getLiveRegionServers, every 30-36 s on a 1-RS cluster) to 3600 s.
# A10 (2026-12-08, after cluster attempt 2): conf-rs pushes the CompactedHFilesCleaner (hbase.hfile.compaction.discharger.interval,
# 120 s; after a hbase:meta compaction at RS start it archives files and calls the master's ReportFileArchival) to 3600 s,
# and the validity check reads the RegionServer /conf from a saved file (D2: curl | grep -q returned 23 under pipefail).
# Usage: cluster-run.sh precheck | instcheck | arm <NAME> | arms | diag
#   precheck:  distribution copy, coprocessor jar, QueueFill classes + classpath, QueueFill --selftest; starts nothing.
#   instcheck: instrument check before the freeze (below the limit, no claim reading): L=5, warm-up, B0, hold on,
#              QueueFill 3 x 8 MiB (3 < L), JMX samples, P, release, DRAIN, stop.
#   arm NAME:  A (L=5) D (key unset: 1 x 10 = 10) B (L=20) C (L=60) C1 (L=200) C2 (L=200, max.callqueue.size 200 MiB).
#   arms:      all six in that order.
set -uo pipefail
MODE=${1:?precheck|instcheck|arm NAME|arms}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS HBASE_CLASSPATH HBASE_CONF_DIR
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2-run1
HN=$R/harness
C=$R/cluster; H=$C/hbase; CM=$C/conf-master; CR=$C/conf-rs; D=$C/data; OUTB=$C/out
REL=$C/release
N=80; S=8388608; HOLD=90
mkdir -p "$C" "$OUTB"
export HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-${MODE}${2:+-$2}.log
exec > >(tee -a "$LOG") 2>&1
JCMD=$JAVA_HOME/bin/jcmd; JSTAT=$JAVA_HOME/bin/jstat
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE ${2:-} start $(ts) host $(hostname -s)"
grep -q ' o46 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o46: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-220; }
ports_busy() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; }
pidof_daemon() { cat "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid" 2>/dev/null; }
mlog() { ls "$HBASE_LOG_DIR"/hbase-*-master-*.log 2>/dev/null | head -1; }
jmx() { python3 "$HN/jmxread.py" snap; }
rsregions() { python3 -c "
import json,urllib.request
try:
  b=json.load(urllib.request.urlopen('http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server',timeout=5))['beans'];print(b[0].get('regionCount','NA') if b else 'NA')
except Exception: print('NA')"; }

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

write_conf() {   # $1 = L ("unset" = key omitted), $2 = hbase.ipc.server.max.callqueue.size ("default" = key omitted)
  rm -rf "$CM" "$CR"; mkdir -p "$CM" "$CR"
  cp -r "$H"/conf/* "$CM/"; cp -r "$H"/conf/* "$CR/"
  { echo '<?xml version="1.0"?>'; echo '<configuration>'; site_common; cat <<XML
  <property><name>hbase.master.rpc.scheduler.factory.class</name><value>org.apache.hadoop.hbase.regionserver.MasterFifoRpcSchedulerFactory</value></property>
  <property><name>hbase.regionserver.handler.count</name><value>2</value></property>
  <property><name>hbase.master.server.report.handler.count</name><value>1</value></property>
  <property><name>hbase.netty.rpcserver.allocator</name><value>heap</value></property>
  <property><name>hbase.coprocessor.master.classes</name><value>qtest.HoldCreateObserver</value></property>
  <property><name>harness.release.file</name><value>$REL</value></property>
  <property><name>hbase.catalogjanitor.interval</name><value>3600000</value></property>
  <property><name>hbase.balancer.period</name><value>3600000</value></property>
XML
    [ "$1" = unset ] || echo "  <property><name>hbase.ipc.server.max.callqueue.length</name><value>$1</value></property>"
    [ "$2" = default ] || echo "  <property><name>hbase.ipc.server.max.callqueue.size</name><value>$2</value></property>"
    echo '</configuration>'; } > "$CM/hbase-site.xml"
  # diagnostic only (mode diag, D2 investigation, not a measured arm): log every request header the master receives
  if [ "${DIAG_TRACE:-0}" = 1 ]; then printf '\nlogger.o46diag.name = org.apache.hadoop.hbase.ipc.RpcServer\nlogger.o46diag.level = TRACE\n' >> "$CM/log4j2.properties"; fi
  { echo '<?xml version="1.0"?>'; echo '<configuration>'; site_common; cat <<XML
  <property><name>hbase.server.bootstrap.request_master_min_interval.secs</name><value>3600</value></property>
  <property><name>hbase.server.bootstrap.request_master_interval.secs</name><value>3600</value></property>
  <property><name>hbase.hfile.compaction.discharger.interval</name><value>3600000</value></property>
XML
    echo '</configuration>'; } > "$CR/hbase-site.xml"   # A9: no BootstrapNodeManager poll of the master in the window
  cat > "$CM/hbase-env.sh" <<ENV
# stage-4 o46 conf-master (B3a as amended A4). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=1g
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_MASTER_OPTS="-Xms3g -Xmx3g -XX:+UseG1GC -XX:NativeMemoryTracking=summary -Xloggc:\${HBASE_LOG_DIR}/gc-master.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
ENV
  cat > "$CR/hbase-env.sh" <<ENV
# stage-4 o46 conf-rs (B3a). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=1g
export HBASE_REGIONSERVER_OPTS="-Xmx1g"
ENV
  say "conf: L=$1 max.callqueue.size=$2"
}

start_all() {
  mkdir -p "$HBASE_LOG_DIR" "$HBASE_PID_DIR"; touch "$REL"
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; ports_busy; return 1; }
  run "$H/bin/hbase-daemon.sh" --config "$CM" start zookeeper; sleep 3
  run "$H/bin/hbase-daemon.sh" --config "$CM" start master; sleep 3
  run "$H/bin/hbase-daemon.sh" --config "$CR" start regionserver
  local t0=$(date +%s) n
  while :; do
    if grep -q 'Master has completed initialization' "$(mlog)" 2>/dev/null; then say "master initialized ($(( $(date +%s)-t0 )) s)"; break; fi
    [ $(( $(date +%s)-t0 )) -gt 300 ] && { say "NOT READY after 300 s"; return 1; }
    sleep 3
  done
  while :; do
    n=$(rsregions)
    [ "$n" != NA ] && [ "$n" -ge 2 ] && { say "regions online on the RS: $n ($(( $(date +%s)-t0 )) s)"; break; }
    [ $(( $(date +%s)-t0 )) -gt 300 ] && { say "regions NOT online after 300 s: $n"; return 1; }
    sleep 3
  done
  sleep 5
  return 0
}

waitpid_gone() { local p=$1 s=$2; for i in $(seq 1 "$s"); do kill -0 "$p" 2>/dev/null || return 0; sleep 1; done; return 1; }

stop_all() {
  local mp rp zp
  touch "$REL"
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

mem() {   # $1 = label. GC.run x2, live histogram (full GC), NMT summary, jstat -gc, VmRSS of the master.
  local mp L=$1 Q tot b nmt nmtt rss ou
  mp=$(pidof_daemon master); Q=$O/mem-$L; mkdir -p "$Q"
  $JCMD "$mp" GC.run > /dev/null; sleep 1; $JCMD "$mp" GC.run > /dev/null; sleep 1
  $JCMD "$mp" GC.class_histogram > "$Q/histogram-full.txt" 2>&1
  $JCMD "$mp" VM.native_memory summary > "$Q/nmt.txt" 2>&1
  $JSTAT -gc "$mp" > "$Q/jstat-gc.txt" 2>&1
  rss=$(awk '/VmRSS/{print $2}' /proc/$mp/status)
  awk 'NR<=3 || $4=="[B" || $4=="[C" || /ServerCall|CallRunner|FifoRpcScheduler|CreateTableRequest|TableSchema|ByteBuf|PoolChunk|ModifyableTableDescriptor/ || /^Total/' "$Q/histogram-full.txt" > "$Q/histogram-excerpt.txt"
  gzip -f "$Q/histogram-full.txt"
  tot=$(awk '/^Total/{print $3}' "$Q/histogram-excerpt.txt")
  b=$(awk '$4=="[B"{print $3}' "$Q/histogram-excerpt.txt" | head -1)
  nmt=$(sed -n 's/.*- *Internal (reserved=[0-9]*KB, committed=\([0-9]*\)KB).*/\1/p' "$Q/nmt.txt" | head -1)
  nmtt=$(sed -n 's/^Total: reserved=[0-9]*KB, committed=\([0-9]*\)KB.*/\1/p' "$Q/nmt.txt" | head -1)
  ou=$(awk 'NR==2{for(i=1;i<=NF;i++) if(h[i]=="OU") print $i} NR==1{for(i=1;i<=NF;i++) h[i]=$i}' "$Q/jstat-gc.txt")
  echo "MEM $L epoch=$(date +%s.%3N) histTotal=$tot bytesB=$b nmtInternalKB=$nmt nmtTotalKB=$nmtt vmrssKB=$rss jstatOU_KB=$ou" | tee -a "$O/mem.txt"
  echo "$(jmx) label=$L" | tee -a "$O/jmx-points.txt"
}

start_sampler() { ( exec python3 "$HN/jmxread.py" --loop 1 ) > "$O/samples.txt" 2>&1 & SAMPLER=$!; say "sampler pid $SAMPLER"; }
stop_sampler() { kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; say "sampler stopped"; }
mark() { echo "MARK $1 epoch=$(date +%s.%3N)" | tee -a "$O/marks.txt"; }

qfill() {   # $1 = label, then N S tag hold; foreground
  local L=$1; shift
  java -Xmx4g -XX:MaxDirectMemorySize=4g -cp "$(cat "$C/qfill.cp")" qtest.QueueFill "$@" > "$O/qfill-$L.out" 2>&1
  local rc=$?; echo "QFILLRUN $L rc=$rc args=[$*]" | tee -a "$O/marks.txt"
  grep -E '^(QFILL (SENT|FINAL|firstTooBig|firstOther)|SUMMARY)' "$O/qfill-$L.out" | cut -c1-300
  return $rc
}
qfill_bg() { local L=$1; shift; ( exec java -Xmx4g -XX:MaxDirectMemorySize=4g -cp "$(cat "$C/qfill.cp")" qtest.QueueFill "$@" ) > "$O/qfill-$L.out" 2>&1 & echo $!; }
qline() { grep -E '^QFILL (HOLD|SENT)' "$O/qfill-$1.out" | tail -1; }
sleep_until() { local w; w=$(python3 -c "import time;print(max(0.0,$1-time.time()))"); sleep "$w"; }

validity() {   # $1 = expected effective L, $2 = expected max.callqueue.size
  local mp; mp=$(pidof_daemon master)
  tr '\0' '\n' < /proc/$mp/cmdline | grep -E '^-X|UseParallel|UseG1|UseConc|NativeMemory' | tr '\n' ' ' | tee "$O/master-cmdline.txt"; echo
  grep -h 'Using MasterFifoRpcScheduler as call queue' "$(mlog)" | tee "$O/master-scheduler.txt"
  grep -hE 'for buffer allocation|Creating org.apache.hadoop.hbase.ipc.[A-Za-z]*RpcServer|Loaded coprocessor|HoldCreateObserver' "$(mlog)" | cut -c1-250 | sort -u | tee "$O/master-rpcserver.txt"
  curl -s http://localhost:16010/conf > "$O/master-conf.xml"
  curl -s http://localhost:16030/conf > "$O/rs-conf.xml"   # D2: saved to a file, then grepped (curl | grep -q under pipefail returned 23 on a match)
  for k in hbase.ipc.server.max.callqueue.length hbase.master.rpc.scheduler.factory.class hbase.regionserver.handler.count \
           hbase.master.server.report.handler.count hbase.ipc.server.max.callqueue.size hbase.netty.rpcserver.allocator \
           hbase.coprocessor.master.classes harness.release.file hbase.rpc.server.impl; do
    grep -oE "<name>$k</name><value>[^<]*</value>" "$O/master-conf.xml" | head -1 || echo "$k ABSENT"
  done | tee "$O/master-conf-keys.txt"
  if grep -q "Using MasterFifoRpcScheduler as call queue; handlerCount=1; maxQueueLength=$1;" "$O/master-scheduler.txt" \
     && grep -q 'HeapByteBufAllocator for buffer allocation' "$O/master-rpcserver.txt" \
     && { [ "$2" = default ] && ! grep -q "<name>hbase.ipc.server.max.callqueue.size</name>" "$O/master-conf.xml" \
          || grep -q "<name>hbase.ipc.server.max.callqueue.size</name><value>$2</value>" "$O/master-conf.xml"; } \
     && grep -q -- '-Xmx3g' "$O/master-cmdline.txt" \
     && grep -q '<name>hbase.server.bootstrap.request_master_min_interval.secs</name><value>3600</value>' "$O/rs-conf.xml" \
     && grep -q '<name>hbase.hfile.compaction.discharger.interval</name><value>3600000</value>' "$O/rs-conf.xml"; then
    say "VALID config L=$1 size=$2"; echo "VALID L=$1 size=$2" > "$O/validity.txt"
  else
    say "INVALID config (expected L=$1 size=$2)"; echo "INVALID expected L=$1 size=$2" > "$O/validity.txt"
  fi
}

boot_arm() {   # $1 = arm label, $2 = L (or unset), $3 = max.callqueue.size (or default), $4 = expected effective L, $5 = expected size
  export HBASE_LOG_DIR=$OUTB/$1; O=$HBASE_LOG_DIR
  rm -rf "$O"; mkdir -p "$O"
  write_conf "$2" "$3"
  cp "$CM/hbase-site.xml" "$O/conf-master-hbase-site.xml"; cp "$CM/hbase-env.sh" "$O/conf-master-hbase-env.sh"; cp "$CR/hbase-site.xml" "$O/conf-rs-hbase-site.xml"
  start_all || return 1
  validity "$4" "$5"
  # discarded warm-up (release file present: every call is refused at once), sequential: 10 x 1 KiB and 3 x 8 MiB
  touch "$REL"
  qfill warm1 10 1024 "W$1a" -1; qfill warm2 3 $S "W$1b" -1
  grep -q '^SUMMARY N=10 .* held=10 ' "$O/qfill-warm1.out" && grep -q '^SUMMARY N=3 .* held=3 ' "$O/qfill-warm2.out" && { say "warm-up OK"; echo "WARMUP OK" > "$O/warmup.txt"; } || { say "WARM-UP FAILED"; echo "WARMUP FAILED" > "$O/warmup.txt"; }
  sleep 15
  return 0
}

arm_std() {   # $1 label, $2 L (or unset), $3 size (or default), $4 expected effective L, $5 expected size
  local A=$1 t0 qp
  say "##### ARM $A L=$2 (effective $4) size=$3 S=$S N=$N hold=$HOLD"
  boot_arm "$A" "$2" "$3" "$4" "$5" || { stop_all; return 1; }
  start_sampler
  mem B0; mark B0
  rm -f "$REL"; mark HOLD_ON
  t0=$(date +%s.%3N); qp=$(qfill_bg main "$N" "$S" "$A" "$HOLD"); mark QFILL_START; say "qfill pid $qp"
  sleep_until "$t0 + 20"; mark WIN_BEGIN; say "t+20: $(qline main)"
  sleep_until "$t0 + 40"; mem P; say "t+40: $(qline main)"
  sleep_until "$t0 + 70"; mem P2; say "t+70: $(qline main)"
  sleep_until "$t0 + 90"; say "t+90: $(qline main)"; mark WIN_END; touch "$REL"; mark RELEASE
  for i in $(seq 1 600); do kill -0 "$qp" 2>/dev/null || break; sleep 1; done
  kill -0 "$qp" 2>/dev/null && { say "qfill still alive after 600 s -> kill"; kill "$qp"; }
  wait "$qp" 2>/dev/null; mark QFILL_EXIT
  grep -E '^(QFILL (FINAL|firstTooBig|firstOther)|SUMMARY)' "$O/qfill-main.out" | cut -c1-300
  sleep 30; mem DRAIN
  stop_sampler
  cp "$(mlog)" "$O/master.log.copy" 2>/dev/null
  grep -h 'failed to get live region servers from master' "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | cut -c1-200 > "$O/rs-bootstrap-warn.txt"
  grep -hE 'Completed compaction region|CompactedHFilesCleaner|Failed to report archival' "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | cut -c1-220 > "$O/rs-compaction-archival.txt"   # A10
  stop_all
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  mkdir -p "$C/cp/cls"
  write_conf 5 default
  local HCP; HCP=$("$H/bin/hbase" --config "$CM" --internal-classpath classpath)
  run javac -source 8 -target 8 -cp "$HCP" -d "$C/cp/cls" "$HN/qtest/HoldCreateObserver.java" "$HN/qtest/QueueFill.java"
  run jar cf "$H/lib/qtest-hold.jar" -C "$C/cp/cls" qtest/HoldCreateObserver.class
  jar tf "$H/lib/qtest-hold.jar"
  echo "$(ls "$H"/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')$C/cp/cls:$HCP" > "$C/qfill.cp"
  java -cp "$(cat "$C/qfill.cp")" qtest.QueueFill --selftest | tee "$C/qfill-selftest.txt"
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -h /mydata | tail -1
}

instcheck() {
  local t0 qp
  rm -rf "$D"; mkdir -p "$D"
  boot_arm instcheck 5 default 5 default || { stop_all; return 1; }
  start_sampler
  mem B0; mark B0
  rm -f "$REL"; mark HOLD_ON
  t0=$(date +%s.%3N); qp=$(qfill_bg main 3 $S IC 30); mark QFILL_START
  sleep_until "$t0 + 20"; mark WIN_BEGIN; mem P; say "t+20: $(qline main)"
  sleep_until "$t0 + 30"; mark WIN_END; touch "$REL"; mark RELEASE
  for i in $(seq 1 120); do kill -0 "$qp" 2>/dev/null || break; sleep 1; done; wait "$qp" 2>/dev/null; mark QFILL_EXIT
  grep -E '^(QFILL (FINAL|firstOther)|SUMMARY)' "$O/qfill-main.out"
  sleep 15; mem DRAIN
  stop_sampler
  tail -3 "$O/samples.txt"
  cp "$(mlog)" "$O/master.log.copy" 2>/dev/null
  stop_all
}

case $MODE in
  precheck) precheck ;;
  instcheck) instcheck ;;
  arm)
    case ${2:?arm name} in
      A) arm_std A 5 default 5 default ;;
      D) arm_std D unset default 10 default ;;
      B) arm_std B 20 default 20 default ;;
      C) arm_std C 60 default 60 default ;;
      C1) arm_std C1 200 default 200 default ;;
      C2) arm_std C2 200 209715200 200 209715200 ;;
      *) echo "unknown arm $2"; exit 2 ;;
    esac ;;
  diag)   # D2 investigation after attempt 2: arm A's timeline with every master request header logged (TRACE); not a measured arm
    DIAG_TRACE=1 arm_std diagA 5 default 5 default ;;
  arms)
    for a in A D B C C1 C2; do "$0" arm "$a"; done ;;
esac
say "final java:"; javas
echo "=== cluster-run.sh $MODE ${2:-} end $(ts)"
