#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A9), order 47, hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous.
# Adapted from orders 38/44's cluster-run.sh. Runs ON the node (pc75). Pseudo-distributed HBase 2.6.7 on the local FS:
# HBase-managed ZooKeeper, HMaster and one HRegionServer in separate JVMs started with hbase-daemon.sh --config (ssh to
# localhost fails on these nodes). One conf dir, rewritten per arm (B3a as amended A5): MasterFifoRpcSchedulerFactory,
# hbase.regionserver.handler.count=4, hbase.master.server.report.handler.count=1 (H_rs=1, H_call=3), allocator=heap,
# msginterval=150000 (A9); master -Xms2g -Xmx2g G1 (HBASE_OPTS set, A5) + Byteman agent hold.btm -> o47.Hold (A6: holds the
# RSReport handler in MasterRpcServices.regionServerReport while $FLAG exists). Every arm is a full restart on fresh data.
# Usage: cluster-run.sh precheck | instcheck | arm <NAME> | arms | stop
#   precheck:  distribution copy, Byteman jar, Hold jar, flood classes + classpath, flood --selftest; starts nothing.
#   instcheck: three small pre-freeze arms (no claim reading): I1 key=3 N=6; I2 key unset N=14; I3 key=1000, size cap 3 MiB, N=6.
#   arm NAME:  C0 (unset) C1 (20) C2 (80) C3 (160) P1 (1000) P2 (1000, max.callqueue.size=64 MiB); N=300, S=1 MiB.
#   arms:      all six in the order C0 C1 C2 C3 P1 P2.
set -uo pipefail
MODE=${1:?precheck|instcheck|arm NAME|arms}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS HBASE_CLASSPATH HBASE_CONF_DIR
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength-run1
HN=$R/harness
C=$R/cluster; H=$C/hbase; CF=$C/conf; D=$C/data; OUTB=$C/out
FLAG=$C/hold.flag
S=1048576; TMO=300000
mkdir -p "$C" "$OUTB"
export HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-${MODE}${2:+-$2}.log
exec > >(tee -a "$LOG") 2>&1
JCMD=$JAVA_HOME/bin/jcmd
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE ${2:-} start $(ts) host $(hostname -s)"
grep -q ' o47 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o47: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-220; }
ports_busy() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; }
pidof_daemon() { cat "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid" 2>/dev/null; }
mlog() { ls "$HBASE_LOG_DIR"/hbase-*-master-*.log 2>/dev/null | head -1; }
mout() { ls "$HBASE_LOG_DIR"/hbase-*-master-*.out 2>/dev/null | head -1; }

write_conf() {   # $1 = L ("unset" = key omitted), $2 = hbase.ipc.server.max.callqueue.size ("default" = omitted)
  rm -rf "$CF"; mkdir -p "$CF"; cp -r "$H"/conf/* "$CF/"
  { echo '<?xml version="1.0"?>'; echo '<configuration>'; cat <<XML
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/root</value></property>
  <property><name>hbase.wal.dir</name><value>file://$D/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$D/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$D/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
  <property><name>hbase.master.rpc.scheduler.factory.class</name><value>org.apache.hadoop.hbase.regionserver.MasterFifoRpcSchedulerFactory</value></property>
  <property><name>hbase.regionserver.handler.count</name><value>4</value></property>
  <property><name>hbase.master.server.report.handler.count</name><value>1</value></property>
  <property><name>hbase.netty.rpcserver.allocator</name><value>heap</value></property>
  <property><name>hbase.regionserver.msginterval</name><value>150000</value></property>
XML
    [ "$1" = unset ] || echo "  <property><name>hbase.ipc.server.max.callqueue.length</name><value>$1</value></property>"
    [ "$2" = default ] || echo "  <property><name>hbase.ipc.server.max.callqueue.size</name><value>$2</value></property>"
    echo '</configuration>'; } > "$CF/hbase-site.xml"
  cat > "$CF/hbase-env.sh" <<ENV
# stage-4 o47 conf (B3a as amended A5/A6). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_CLASSPATH=$C/o47-hold.jar
export HBASE_MASTER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC -javaagent:$C/byteman/byteman.jar=script:$C/hold.btm -Xloggc:\${HBASE_LOG_DIR}/gc-master.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
export HBASE_REGIONSERVER_OPTS="-Xms1g -Xmx1g"
export HBASE_ZOOKEEPER_OPTS="-Xmx512m"
ENV
  say "conf: L=$1 max.callqueue.size=$2"
}

start_all() {
  mkdir -p "$HBASE_LOG_DIR" "$HBASE_PID_DIR"; rm -f "$FLAG"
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
  sleep 5
  return 0
}

waitpid_gone() { local p=$1 s=$2; for i in $(seq 1 "$s"); do kill -0 "$p" 2>/dev/null || return 0; sleep 1; done; return 1; }

stop_all() {
  local mp rp zp
  rm -f "$FLAG"
  mp=$(pidof_daemon master); rp=$(pidof_daemon regionserver); zp=$(pidof_daemon zookeeper)
  say "stopping: master=$mp rs=$rp zk=$zp"
  run timeout 180 "$H/bin/hbase" --config "$CF" master stop --shutDownCluster
  [ -n "$mp" ] && { waitpid_gone "$mp" 120 || { say "master $mp still alive -> TERM"; kill "$mp"; sleep 10; kill -9 "$mp" 2>/dev/null; }; }
  # the RS notices the cluster shutdown only once per msginterval (150 s): stop it directly (SIGTERM -> shutdown hook)
  if [ -n "$rp" ] && kill -0 "$rp" 2>/dev/null; then run timeout 150 "$H/bin/hbase-daemon.sh" --config "$CF" stop regionserver; fi
  [ -n "$rp" ] && { waitpid_gone "$rp" 60 || { say "rs $rp still alive -> KILL"; kill -9 "$rp" 2>/dev/null; }; }
  run "$H/bin/hbase-daemon.sh" --config "$CF" stop zookeeper
  [ -n "$zp" ] && { waitpid_gone "$zp" 60 || { say "zk $zp still alive -> KILL"; kill -9 "$zp"; }; }
  sleep 2
  say "java after stop:"; javas
  say "ports after stop:"; ports_busy
  return 0
}

mem() {   # $1 = label. GC.run x2, live histogram (full GC) of the master: [B bytes and Total.
  local mp L=$1 Q tot b
  mp=$(pidof_daemon master); Q=$O/mem-$L; mkdir -p "$Q"
  $JCMD "$mp" GC.run > /dev/null; sleep 1; $JCMD "$mp" GC.run > /dev/null; sleep 1
  $JCMD "$mp" GC.class_histogram > "$Q/histogram-full.txt" 2>&1
  awk 'NR<=3 || $4=="[B" || /ServerCall|CallRunner|FifoRpcScheduler|RegionServerReport|ByteBuf|PoolChunk|Coprocessor/ || /^Total/' "$Q/histogram-full.txt" > "$Q/histogram-excerpt.txt"
  gzip -f "$Q/histogram-full.txt"
  tot=$(awk '/^Total/{print $3}' "$Q/histogram-excerpt.txt")
  b=$(awk '$4=="[B"{print $3}' "$Q/histogram-excerpt.txt" | head -1)
  echo "MEM $L epoch=$(date +%s.%3N) histTotal=${tot:-NA} bytesB=${b:-NA}" | tee -a "$O/mem.txt"
}

start_sampler() { ( exec python3 "$HN/jmxread.py" --loop 1 ) > "$O/samples.txt" 2>&1 & SAMPLER=$!; say "sampler pid $SAMPLER"; }
stop_sampler() { kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; say "sampler stopped"; }
mark() { echo "MARK $1 epoch=$(date +%s.%3N)" | tee -a "$O/marks.txt"; }

flood() {   # $1 = label, then N S timeoutMs; foreground
  local L=$1; shift
  java -Xmx2g -XX:MaxDirectMemorySize=2g -cp "$(cat "$C/flood.cp")" o47.RsReportFlood "$@" > "$O/flood-$L.out" 2>&1
  local rc=$?; echo "FLOODRUN $L rc=$rc args=[$*]" | tee -a "$O/marks.txt"
  grep -E '^FLOOD (setup|request|FINAL|first)' "$O/flood-$L.out" | cut -c1-400
  return $rc
}
flood_bg() { local L=$1; shift; ( exec java -Xmx2g -XX:MaxDirectMemorySize=2g -cp "$(cat "$C/flood.cp")" o47.RsReportFlood "$@" ) > "$O/flood-$L.out" 2>&1 & echo $!; }
fline() { grep -E '^FLOOD t=' "$O/flood-$1.out" | tail -1; }

validity() {   # $1 = expected maxQueueLength, $2 = expected rsReportMaxQueueLength
  local mp; mp=$(pidof_daemon master)
  tr '\0' '\n' < /proc/$mp/cmdline | grep -E '^-X|UseG1|UseConc|UseParallel|javaagent' | tr '\n' ' ' | tee "$O/master-cmdline.txt"; echo
  grep -h 'Using MasterFifoRpcScheduler as call queue' "$(mlog)" | tee "$O/master-scheduler.txt"
  grep -hE 'for buffer allocation' "$(mlog)" | cut -c1-200 | tee "$O/master-allocator.txt"
  curl -s http://localhost:16010/conf > "$O/master-conf.xml"
  for k in hbase.ipc.server.max.callqueue.length hbase.master.rpc.scheduler.factory.class hbase.regionserver.handler.count \
           hbase.master.server.report.handler.count hbase.ipc.server.max.callqueue.size hbase.netty.rpcserver.allocator hbase.regionserver.msginterval; do
    grep -oE "<name>$k</name><value>[^<]*</value>" "$O/master-conf.xml" | head -1 || echo "$k ABSENT"
  done | tee "$O/master-conf-keys.txt"
  if grep -q "handlerCount=3; maxQueueLength=$1; rsReportHandlerCount=1; rsReportMaxQueueLength=$2\$" "$O/master-scheduler.txt" \
     && grep -q 'HeapByteBufAllocator' "$O/master-allocator.txt" && grep -q 'javaagent' "$O/master-cmdline.txt"; then
    say "VALID config maxQueueLength=$1 rsReportMaxQueueLength=$2"; echo "VALID maxQueueLength=$1 rsReportMaxQueueLength=$2" >> "$O/marks.txt"
  else
    say "INVALID config (expected $1/$2)"; echo "INVALID expected $1/$2" >> "$O/marks.txt"
  fi
}

arm_run() {   # $1 label, $2 L (or unset), $3 size (or default), $4 expected maxQueueLength, $5 expected rsReportMaxQueueLength, $6 N
  local A=$1 N=$6 t0 fp last cur same i
  export HBASE_LOG_DIR=$OUTB/$A; O=$HBASE_LOG_DIR
  say "##### ARM $A L=$2 size=$3 expect max=$4 rs=$5 N=$N S=$S"
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  rm -rf "$O" "$D"; mkdir -p "$O" "$D"
  write_conf "$2" "$3"
  cp "$CF/hbase-site.xml" "$O/conf-hbase-site.xml"; cp "$CF/hbase-env.sh" "$O/conf-hbase-env.sh"
  start_all || { stop_all; return 1; }
  validity "$4" "$5"
  # discarded warm-up (flag absent): 3 sequentialised-by-handler 1 MiB reports must all be answered (YouAreDead)
  flood warm 3 $S 60000
  grep -q 'FINAL .*answered=3 ' "$O/flood-warm.out" && say "warm-up OK" || say "WARM-UP FAILED"
  sleep 10
  start_sampler
  mem B1; mem B2; mem B3; mark BASE_DONE
  touch "$FLAG"; mark FLAG_ON
  fp=$(flood_bg main "$N" $S $TMO); mark FLOOD_START; say "flood pid $fp"
  # plateau: all N started and pending unchanged for 10 s (max 150 s)
  t0=$(date +%s); last=""; same=0
  while :; do
    sleep 1
    cur=$(fline main | sed -n 's/.* started=\([0-9]*\) .* pending=\([0-9]*\).*/\1:\2/p')
    if [ -n "$cur" ] && [ "${cur%%:*}" = "$N" ] && [ "$cur" = "$last" ]; then same=$((same+1)); else same=0; fi
    last=$cur
    [ $same -ge 10 ] && { say "plateau reached: $(fline main)"; break; }
    [ $(( $(date +%s)-t0 )) -gt 150 ] && { say "NO PLATEAU after 150 s: $(fline main)"; break; }
  done
  mark PLATEAU
  mem L1; sleep 5; mem L2; sleep 5; mem L3
  say "loaded: $(fline main)"; echo "LOADEDLINE $(fline main)" >> "$O/marks.txt"
  mark RELEASE; rm -f "$FLAG"
  for i in $(seq 1 400); do kill -0 "$fp" 2>/dev/null || break; sleep 1; done
  kill -0 "$fp" 2>/dev/null && { say "flood still alive after 400 s -> kill"; kill "$fp"; }
  wait "$fp" 2>/dev/null; mark FLOOD_EXIT
  grep -E '^FLOOD (FINAL|first)' "$O/flood-main.out" | cut -c1-400
  sleep 10
  mem A1; sleep 5; mem A2; sleep 5; mem A3
  stop_sampler
  grep -h '^O47 ' "$(mout)" > "$O/hold-lines.txt" 2>/dev/null; wc -l < "$O/hold-lines.txt"
  grep -cE 'YouAreDeadException|another server with the same name and higher startcode' "$(mlog)" > "$O/master-youaredead-count.txt"
  cp "$(mlog)" "$O/master.log.copy" 2>/dev/null
  stop_all
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  mkdir -p "$C/byteman" "$C/hold-classes" "$C/flood-classes"
  cp ~/.m2/repository/org/jboss/byteman/byteman/4.0.20/byteman-4.0.20.jar "$C/byteman/byteman.jar"
  md5sum ~/.m2/repository/org/jboss/byteman/byteman/4.0.20/byteman-4.0.20.jar "$C/byteman/byteman.jar"
  run javac -source 8 -target 8 -d "$C/hold-classes" "$HN/Hold.java"
  run jar cf "$C/o47-hold.jar" -C "$C/hold-classes" .
  jar tf "$C/o47-hold.jar"
  sed "s#RUNDIR#$C#" "$HN/hold.btm.in" > "$C/hold.btm"; cat "$C/hold.btm"
  write_conf 1000 default
  local HCP; HCP=$("$H/bin/hbase" --config "$CF" --internal-classpath classpath)
  run javac -source 8 -target 8 -cp "$HCP" -d "$C/flood-classes" "$HN/RsReportFlood.java"
  echo "$CF:$(ls "$H"/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')$C/flood-classes:$HCP" > "$C/flood.cp"
  java -cp "$(cat "$C/flood.cp")" o47.RsReportFlood --selftest | tee "$C/flood-selftest.txt"
  # Byteman rule parse check against the master classpath
  run java -cp "$C/byteman/byteman.jar:$C/o47-hold.jar:$HCP" org.jboss.byteman.check.TestScript "$C/hold.btm" 2>&1 | tail -5
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -h /mydata | tail -1
}

case $MODE in
  precheck) precheck ;;
  stop) export HBASE_LOG_DIR=$OUTB/stop; mkdir -p "$HBASE_LOG_DIR"; stop_all ;;
  instcheck)
    arm_run I1 3 default 3 3 6
    arm_run I2 unset default 30 10 14
    arm_run I3 1000 3145728 1000 1000 6 ;;
  arm)
    case ${2:?arm name} in
      C0) arm_run C0 unset default 30 10 300 ;;
      C1) arm_run C1 20 default 20 20 300 ;;
      C2) arm_run C2 80 default 80 80 300 ;;
      C3) arm_run C3 160 default 160 160 300 ;;
      P1) arm_run P1 1000 default 1000 1000 300 ;;
      P2) arm_run P2 1000 67108864 1000 1000 300 ;;
      *) echo "unknown arm $2"; exit 2 ;;
    esac ;;
  arms)
    for a in C0 C1 C2 C3 P1 P2; do "$0" arm "$a"; done ;;
esac
say "final java:"; javas
echo "=== cluster-run.sh $MODE ${2:-} end $(ts)"
