#!/usr/bin/env bash
# Cluster tier (B3 as amended A6-A9, 2026-12-09), order 82,
# hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous. Runs ON the node (pc99).
# Usage: cluster-run.sh precheck|instcheck|run|stop
#   precheck : distribution copy, Byteman jar, Hold jar, hold.btm, probe compile, rule parse check. Starts nothing.
#   instcheck: pre-freeze, small (40 rows; arms 2 GiB and 4 MiB), every observable once -> cluster/instcheck/
#   run      : as frozen (600 rows; arms 2 GiB, 100 MiB, 64 MiB, 16 MiB; W; online check) -> cluster/run/
# Pseudo-distributed on local FS; ZK, master, RS started with hbase-daemon.sh; RS -Xms4g -Xmx4g G1 (HBASE_OPTS set,
# so bin/hbase adds no CMS), NMT summary, GC log, Byteman agent hold.btm -> o82.Hold (A7).
set -uo pipefail
MODE=${1:?precheck|instcheck|run|stop}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS HBASE_CLASSPATH HBASE_CONF_DIR
R=/mydata/jingsong-s4-hbase/hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize-run1
HN=$R/harness; H=$R/hbase; C=$R/cluster
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
JCMD=$JAVA_HOME/bin/jcmd
case $MODE in
  instcheck) NBIG=40; NSMALL=20; REPS=2; ARMS="2147483648 4194304"; CONC_L=4194304; WIDE_L=4194304; ONLINE_L=4194304 ;;
  run)       NBIG=600; NSMALL=200; REPS=5; ARMS="2147483648 104857600 67108864 16777216"; CONC_L=16777216; WIDE_L=16777216; ONLINE_L=16777216 ;;
  *) NBIG=0 ;;
esac
B=$C/$MODE; CF=$B/conf; D=$B/data; O=$B/out
export HBASE_LOG_DIR=$B/logs HBASE_PID_DIR=$B/pids HBASE_CONF_DIR=$CF
mkdir -p "$C" "$B" "$O" "$HBASE_LOG_DIR" "$HBASE_PID_DIR"
LOG=$B/cluster-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
say() { echo "[$(date '+%F %T %Z') epoch $(date +%s)] $*"; }
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
say "=== cluster-run.sh $MODE start host $(hostname -s)"
grep -q ' o82 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o82: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-220; }
ports_busy() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030) ' || true; }
rspid() { cat "$HBASE_PID_DIR"/hbase-*-regionserver.pid 2>/dev/null; }

write_conf() {   # $1 = L
  mkdir -p "$CF"
  cp "$H/conf/log4j2.properties" "$CF/" 2>/dev/null
  { cat <<XML
<?xml version="1.0"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/root</value></property>
  <property><name>hbase.wal.dir</name><value>file://$D/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$D/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$D/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.wal.provider</name><value>filesystem</value></property>
  <property><name>hfile.block.cache.size</name><value>0.3</value></property>
  <property><name>hbase.server.allocator.pool.enabled</name><value>false</value></property>
  <property><name>hbase.regionserver.slowlog.buffer.enabled</name><value>true</value></property>
  <property><name>hbase.regionserver.slowlog.ringbuffer.size</name><value>4096</value></property>
  <property><name>hbase.ipc.warn.response.size</name><value>1048576</value></property>
  <property><name>hbase.quota.enabled</name><value>false</value></property>
  <property><name>hbase.server.scanner.max.result.size</name><value>$1</value></property>
</configuration>
XML
  } > "$CF/hbase-site.xml"
  cat > "$CF/hbase-env.sh" <<ENV
# stage-4 o82 conf (B3a as amended A6/A7). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_CLASSPATH=$C/o82-hold.jar
export HBASE_MASTER_OPTS="-Xms1g -Xmx1g -XX:+UseG1GC"
export HBASE_ZOOKEEPER_OPTS="-Xmx512m"
export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -Xmn256m -XX:+UseG1GC -XX:G1HeapRegionSize=32m -XX:NativeMemoryTracking=summary -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:\${HBASE_LOG_DIR}/rs-gc-\${O82_ARM:-x}.log -javaagent:$C/byteman/byteman.jar=script:$C/hold.btm"
ENV
  say "conf: L=$1"
}

probe() { java -Xmx6g -cp "$(cat "$C/probe.cp")" o82.MultiGetProbe "$@"; }

counter() {   # $1 = label; waits 12 s (metrics2 JMX cache 10 s)
  sleep 12
  curl -s "http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC" > "$O/jmx-ipc-$1.json"
  python3 -c "import json,sys;b=json.load(open(sys.argv[1]))['beans'][0];print('COUNTER $1', b.get('exceptions.multiResponseTooLarge'), b.get('exceptions'))" "$O/jmx-ipc-$1.json"
}

start_rs() {   # $1 = arm label
  export O82_ARM=$1
  run "$H/bin/hbase-daemon.sh" --config "$CF" start regionserver
  sleep 5
  probe ping 2>&1 | grep -v DEBUG | tee "$O/ping-$1.txt" | grep -E 'PING|Exception' | head -5
  local p; p=$(rspid)
  say "RS pid $p cmdline:"; tr '\0' '\n' < /proc/$p/cmdline | grep -E '^-X|UseG1|UseConc|javaagent|NativeMemory' | tr '\n' ' '; echo
  curl -s "http://localhost:16030/conf" | grep -o '<name>hbase.server.scanner.max.result.size</name><value>[0-9]*</value>' | tee "$O/rs-conf-$1.txt"
  curl -s "http://localhost:16030/conf" | grep -o '<name>hbase.server.allocator.pool.enabled</name><value>[a-z]*</value>' | tee -a "$O/rs-conf-$1.txt"
  grep -h 'O82 ' "$HBASE_LOG_DIR"/hbase-*-regionserver-*.out | tail -2
}

stop_rs() {
  local p; p=$(rspid)
  run "$H/bin/hbase-daemon.sh" --config "$CF" stop regionserver
  [ -n "$p" ] && python3 "$LIB/jvm.py" wait-exit "$p" --timeout 180
}

start_all() {   # $1 = L
  write_conf "$1"
  export O82_ARM=start
  run "$H/bin/hbase-daemon.sh" --config "$CF" start zookeeper
  sleep 3
  run "$H/bin/hbase-daemon.sh" --config "$CF" start master
  sleep 5
  start_rs "start-$1"
}

stop_all() {
  [ -d "$CF" ] || { say "no conf"; return; }
  local pids; pids=$(cat "$HBASE_PID_DIR"/*.pid 2>/dev/null)
  run timeout 120 "$H/bin/hbase" --config "$CF" master stop --shutDownCluster
  sleep 5
  run "$H/bin/hbase-daemon.sh" --config "$CF" stop zookeeper
  for p in $pids; do python3 "$LIB/jvm.py" wait-exit "$p" --timeout 180; done
  for p in $pids; do kill -0 "$p" 2>/dev/null && { say "kill $p"; kill "$p"; sleep 5; kill -9 "$p" 2>/dev/null; }; done
  say "java:"; javas; say "ports:"; ports_busy
}

recorded() {   # $1 = label: VmHWM, NMT summary (recorded only)
  local p; p=$(rspid)
  grep -E 'VmHWM|VmRSS' /proc/$p/status | tr '\n' ' ' | sed "s/^/PROC $1 /"; echo
  $JCMD "$p" VM.native_memory summary > "$O/nmt-$1.txt" 2>&1
  grep -E '^Total|Internal' "$O/nmt-$1.txt" | head -3
}

hold_run() {   # $1 = arm label, $2 = N
  local p; p=$(rspid)
  local OUTF; OUTF=$(ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.out)
  local n0; n0=$(grep -c 'HOLD begin' "$OUTF")
  python3 "$LIB/jvm.py" live-heap "$p" --classes '[B' > "$O/heap-base-$1.json"; say "baseline: $(cat "$O/heap-base-$1.json" | head -c 400)"
  python3 "$LIB/jvm.py" direct "$p" > "$O/direct-base-$1.json"
  touch "$C/hold.flag"
  probe get "$2" 1 1 "hold-$1" > "$O/probe-hold-$1.txt" 2>&1 &
  local pp=$!
  local i=0
  while [ "$(grep -c 'HOLD begin' "$OUTF")" -le "$n0" ] && [ $i -lt 600 ]; do sleep 0.1; i=$((i+1)); done
  say "hold begin seen after $i x 0.1 s: $(grep 'HOLD begin' "$OUTF" | tail -1)"
  python3 "$LIB/jvm.py" live-heap "$p" --classes '[B' > "$O/heap-held-$1.json"; say "held: $(cat "$O/heap-held-$1.json" | head -c 400)"
  python3 "$LIB/jvm.py" direct "$p" > "$O/direct-held-$1.json"
  rm -f "$C/hold.flag"
  wait $pp
  grep 'HOLD end' "$OUTF" | tail -1
  grep -E 'GET |LLSUM|GETERR' "$O/probe-hold-$1.txt"
}

arm() {   # $1 = L
  local L=$1 lab="L$1"
  if [ "$L" != "$FIRST_L" ]; then
    stop_rs; write_conf "$L"; start_rs "$lab"
  fi
  probe get "$NBIG" 1 1 "warm-$lab" > "$O/probe-warm-$lab.txt" 2>&1; grep -E 'GET |LLSUM' "$O/probe-warm-$lab.txt"
  python3 "$LIB/jvm.py" direct "$(rspid)" > /dev/null   # starts the local JMX agent before any baseline
  recorded "before-$lab"
  counter "c0-$lab"
  hold_run "$lab" "$NBIG"
  for spec in "$NBIG 1 $REPS g$NBIG" "$NSMALL 1 $REPS g$NSMALL"; do
    set -- $spec
    probe get "$1" "$2" "$3" "$4-$lab" > "$O/probe-$4-$lab.txt" 2>&1; grep -E 'GET |LLSUM|GETERR' "$O/probe-$4-$lab.txt"
  done
  if [ "$L" = "$CONC_L" ]; then
    probe get "$NBIG" 4 "$REPS" "g${NBIG}c4-$lab" > "$O/probe-g${NBIG}c4-$lab.txt" 2>&1; grep -E 'GET |LLSUM|GETERR' "$O/probe-g${NBIG}c4-$lab.txt"
  fi
  counter "c1-$lab"
  recorded "after-$lab"
  if [ "$L" = "$WIDE_L" ]; then
    probe wide "wide-$lab" > "$O/probe-wide-$lab.txt" 2>&1; grep -E 'GET |LLSUM|WIDE|LL ' "$O/probe-wide-$lab.txt"
  fi
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  mkdir -p "$C/byteman" "$C/hold-classes" "$C/probe-classes"
  cp ~/.m2/repository/org/jboss/byteman/byteman/4.0.20/byteman-4.0.20.jar "$C/byteman/byteman.jar"
  md5sum "$C/byteman/byteman.jar"
  run javac -source 8 -target 8 -d "$C/hold-classes" "$HN/Hold.java"
  run jar cf "$C/o82-hold.jar" -C "$C/hold-classes" .
  sed "s#RUNDIR#$C#" "$HN/hold.btm.in" > "$C/hold.btm"; cat "$C/hold.btm"
  B=$C/precheck; CF=$B/conf; D=$B/data; write_conf 2147483648
  local HCP; HCP=$("$H/bin/hbase" --config "$CF" classpath)
  run javac -source 8 -target 8 -cp "$HCP" -d "$C/probe-classes" "$HN/MultiGetProbe.java"
  echo "$(ls "$H"/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')$C/probe-classes:$HCP" > "$C/probe.cp"
  local ICP; ICP=$("$H/bin/hbase" --config "$CF" --internal-classpath classpath)
  run java -cp "$C/byteman/byteman.jar:$C/o82-hold.jar:$ICP" org.jboss.byteman.check.TestScript "$C/hold.btm" 2>&1 | tail -6
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -h /mydata | tail -1
}

case $MODE in
  precheck) precheck ;;
  stop) stop_all ;;
  instcheck|run)
    [ -f "$C/hold.flag" ] && rm -f "$C/hold.flag"
    if [ -n "$(ports_busy)" ]; then say "ports busy"; ports_busy; exit 5; fi
    rm -rf "$D"; mkdir -p "$D"
    FIRST_L=2147483648
    start_all "$FIRST_L"
    probe load "$NBIG" 2>&1 | grep -E 'LOADED|COMPACTED|Exception' | tee "$O/load.txt"
    for L in $ARMS; do say "=== arm L=$L"; arm "$L"; done
    say "=== online check: restart at 2 GiB, then update_config to $ONLINE_L"
    stop_rs; write_conf 2147483648; start_rs "online-pre"
    probe get "$NBIG" 1 1 "online-pre" > "$O/probe-online-pre.txt" 2>&1; grep -E 'GET |LLSUM' "$O/probe-online-pre.txt"
    write_conf "$ONLINE_L"
    SN=$(grep -o 'servers=\[[^]]*\]' "$O/ping-online-pre.txt" | sed 's/servers=\[//; s/\]//')
    say "update_config '$SN'"
    echo "update_config '$SN'" | "$H/bin/hbase" --config "$CF" shell -n > "$O/update-config.txt" 2>&1; echo "shell rc=$?"; tail -3 "$O/update-config.txt"
    curl -s "http://localhost:16030/conf" | grep -o '<name>hbase.server.scanner.max.result.size</name><value>[0-9]*</value>' | tee "$O/rs-conf-online-post.txt"
    probe get "$NBIG" 1 1 "online-post" > "$O/probe-online-post.txt" 2>&1; grep -E 'GET |LLSUM' "$O/probe-online-post.txt"
    stop_all
    cp "$HBASE_LOG_DIR"/hbase-*-regionserver-*.out* "$O/" 2>/dev/null
    grep -h 'O82 ' "$HBASE_LOG_DIR"/hbase-*-regionserver-*.out* > "$O/hold-lines.txt"
    grep -h 'responseTooLarge' "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log | cut -c1-600 > "$O/rs-warn-responseTooLarge.txt"
    wc -l "$O/rs-warn-responseTooLarge.txt"
    ;;
esac
say "=== cluster-run.sh $MODE end"
