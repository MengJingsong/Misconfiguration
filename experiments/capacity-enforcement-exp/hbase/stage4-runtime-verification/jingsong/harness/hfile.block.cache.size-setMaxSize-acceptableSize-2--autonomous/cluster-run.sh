#!/usr/bin/env bash
# Cluster tier (B3, as amended A1, A5, A6) for hfile.block.cache.size-setMaxSize-acceptableSize-2--autonomous, order 30.
# Runs ON the node (pc75). Pseudo-distributed HBase 2.6.7 on the local FS (HBase-managed ZooKeeper, HMaster and
# HRegionServer in separate JVMs, started with hbase-daemon.sh because ssh to localhost fails on these nodes).
# Default block-cache policy (LRU -> LruBlockCache, the class under test).
# Usage: cluster-run.sh precheck | main | pc | all
#   precheck: distribution copy, conf, tuner jar, port/JVM checks, hbase version; starts nothing.
#   main:     B3e steps 1-7 (A5): start (0.4, tuner on), load 3 M rows, flush, warm scan, idle, baseline,
#             Phase A (0.40 control, 0.30, 0.20, 0.10; idle 25 s + heap readings after each), write 0.40,
#             Phase B (scan loop; 0.40, 0.30, 0.20, 0.10, 120 s each), stop.
#   pc:       B3e step 8: restart on the same table with hfile.block.cache.size=0.10 and no tuner/range keys,
#             warm scan, JMX samples for 300 s from the scan start, heap readings, stop.
#   all:      main then pc.
set -uo pipefail
MODE=${1:?precheck|main|pc|all}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS
R=/mydata/jingsong-s4-hbase/hfile.block.cache.size-setMaxSize-acceptableSize-2-run1
HN=$R/harness
C=$R/cluster; H=$C/hbase; CONF=$C/conf; D=$C/data; OUTB=$C/out; TGT=$C/bc-target
mkdir -p "$C" "$OUTB"
export HBASE_CONF_DIR=$CONF HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
JCMD=$JAVA_HOME/bin/jcmd
JSTAT=$JAVA_HOME/bin/jstat
ROWS=3000000
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE start $(ts) host $(hostname -s)"
grep -q 'o30' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o30: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-200; }
ports_busy() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; }
pidof_daemon() { cat "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid" 2>/dev/null; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
rslines() { local f; f=$(rslog); [ -n "$f" ] && wc -l < "$f" || echo 0; }
since() { tail -n +"$(( $1 + 1 ))" "$(rslog)"; }   # RS log lines after mark $1
jmx() { python3 "$HN/jmxread.py" "$1"; }
pe_pids() { ps -u "$(id -un)" -o pid,args | awk '/org.apache.hadoop.hbase.PerformanceEvaluation/ && !/awk/ {print $1}'; }

write_conf() {   # $1 = initial hfile.block.cache.size, $2 = tuner|static
  mkdir -p "$CONF"
  cp -r "$H"/conf/* "$CONF/"
  local TUNER=""
  if [ "$2" = tuner ]; then
    TUNER="  <property><name>hfile.block.cache.size.min.range</name><value>0.05</value></property>
  <property><name>hfile.block.cache.size.max.range</name><value>0.4</value></property>
  <property><name>hbase.regionserver.global.memstore.size.min.range</name><value>0.39</value></property>
  <property><name>hbase.regionserver.global.memstore.size.max.range</name><value>0.4</value></property>
  <property><name>hbase.regionserver.heapmemory.tuner.class</name><value>verify.FileHeapMemoryTuner</value></property>
  <property><name>hbase.regionserver.heapmemory.tuner.period</name><value>5000</value></property>
  <property><name>verify.tuner.file</name><value>$TGT</value></property>
  <property><name>hbase.heap.occupancy.low_water_mark</name><value>1.0</value></property>"
  fi
  cat > "$CONF/hbase-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/hbase</value></property>
  <property><name>hbase.wal.dir</name><value>file://$D/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$D/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$D/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.wal.provider</name><value>filesystem</value></property>
  <property><name>hfile.block.cache.size</name><value>$1</value></property>
  <property><name>hbase.regionserver.global.memstore.size</name><value>0.4</value></property>
$TUNER
  <property><name>hbase.regionserver.region.split.policy</name><value>org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy</value></property>
  <property><name>hbase.regionserver.compaction.enabled</name><value>false</value></property>
  <property><name>hbase.hstore.blockingStoreFiles</name><value>200</value></property>
</configuration>
XML
  cat > "$CONF/hbase-env.sh" <<ENV
# stage-4 o30 (B3a as amended A5). HBASE_LOG_DIR and HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=1g
export HBASE_OPTS="-XX:+UseParallelGC"
export HBASE_MASTER_OPTS="-Xms1g -Xmx1g"
export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:+UseParallelGC -Xloggc:\${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
export HBASE_CLASSPATH=$C/tuner/verify-tuner.jar
ENV
  cat >> "$CONF/log4j2.properties" <<'L4J'

# stage-4 o30 (B3d, A5)
logger.lrubc.name = org.apache.hadoop.hbase.io.hfile.LruBlockCache
logger.lrubc.level = TRACE
logger.hmm.name = org.apache.hadoop.hbase.regionserver.HeapMemoryManager
logger.hmm.level = DEBUG
L4J
  say "conf: hfile.block.cache.size=$1 mode=$2"
}

build_tuner() {
  mkdir -p "$C/tuner/verify"
  cp "$HN/verify/FileHeapMemoryTuner.java" "$C/tuner/verify/"
  (cd "$C/tuner" && run javac -cp "$H/lib/*" verify/FileHeapMemoryTuner.java && run jar cf verify-tuner.jar verify/*.class)
  ls -la "$C/tuner/verify-tuner.jar"
}

start_all() {
  mkdir -p "$HBASE_LOG_DIR" "$HBASE_PID_DIR"
  for d in zookeeper master regionserver; do run "$H/bin/hbase-daemon.sh" start $d; sleep 2; done
  local t0=$(date +%s)
  while :; do
    if grep -q 'Master has completed initialization' "$HBASE_LOG_DIR"/hbase-*-master-*.log 2>/dev/null \
       && [ "$(jmx probe | grep -c 'size=NA')" = 0 ]; then say "ready ($(( $(date +%s)-t0 )) s)"; break; fi
    [ $(( $(date +%s)-t0 )) -gt 300 ] && { say "NOT READY after 300 s"; return 1; }
    sleep 3
  done
  sleep 10
  return 0
}

stop_all() {
  local mp rp zp
  mp=$(pidof_daemon master); rp=$(pidof_daemon regionserver); zp=$(pidof_daemon zookeeper)
  say "stopping: master=$mp rs=$rp zk=$zp"
  run timeout 180 "$H/bin/hbase" master stop --shutDownCluster
  for p in $rp $mp; do
    [ -n "$p" ] || continue
    for i in $(seq 1 90); do kill -0 "$p" 2>/dev/null || break; sleep 2; done
    kill -0 "$p" 2>/dev/null && { say "pid $p still alive -> TERM"; kill "$p"; sleep 10; kill -9 "$p" 2>/dev/null; }
  done
  run "$H/bin/hbase-daemon.sh" stop zookeeper
  if [ -n "$zp" ]; then
    for i in $(seq 1 60); do kill -0 "$zp" 2>/dev/null || break; sleep 1; done
    kill -0 "$zp" 2>/dev/null && { say "zk $zp still alive -> KILL"; kill -9 "$zp"; }
  fi
  sleep 2
  say "java after stop:"; javas
  say "ports after stop:"; ports_busy
  return 0
}

heap_readings() {   # $1 = RS pid, $2 = output dir: GC twice, heap_info, jstat, class histogram (full kept, excerpt with Total)
  local rp=$1 O=$2
  run $JCMD "$rp" GC.run > /dev/null; sleep 1; run $JCMD "$rp" GC.run > /dev/null; sleep 1
  $JCMD "$rp" GC.heap_info > "$O/heap_info.txt" 2>&1
  $JSTAT -gc "$rp" > "$O/jstat.txt" 2>&1
  echo "HIST epoch=$(date +%s.%3N)" > "$O/histogram-full.txt"
  $JCMD "$rp" GC.class_histogram >> "$O/histogram-full.txt" 2>&1
  grep -E 'LruCachedBlock$|io.hfile.HFileBlock$|io.hfile.SharedMemHFileBlock$|io.hfile.ExclusiveMemHFileBlock$|BlockCacheKey$| \[B$|^Total|^HIST' \
    "$O/histogram-full.txt" > "$O/histogram-excerpt.txt"
  say "jstat: $(tail -1 "$O/jstat.txt")"
  cat "$O/histogram-excerpt.txt"
}

start_sampler() { ( exec python3 "$HN/jmxread.py" --loop 1 ) >> "$1/samples.txt" 2>&1 & SAMPLER=$!; say "sampler pid $SAMPLER"; }
stop_sampler() { kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; say "sampler stopped"; }

mark() { echo "MARK $1 epoch=$(date +%s.%3N) rsline=$(rslines)" | tee -a "$O/marks.txt"; }

scan() {   # $1 = label: one warm scan (B3c)
  local t0=$(date +%s.%3N)
  run "$H/bin/hbase" pe --nomapred --rows=$ROWS --caching=500 scan 1 > "$O/pe-$1.out" 2>&1
  local t1=$(date +%s.%3N)
  echo "SCAN $1 start=$t0 end=$t1" | tee -a "$O/marks.txt"
  grep -hE 'Finished class|Finished .* in [0-9]+ms|Exception' "$O/pe-$1.out" | grep -v DEBUG | tail -4
}

wait_resize() {   # $1 = rs log line mark; waits up to 20 s for the resize line after the mark
  local w=0
  while [ "$(since "$1" | grep -c 'Setting block cache heap size')" = 0 ]; do sleep 0.5; w=$((w+1)); [ $w -gt 40 ] && break; done
  say "resize line (~$((w/2)) s): $(since "$1" | grep 'Setting block cache heap size' | head -1)"
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  ls "$H/lib" | grep -c . ; ls "$H/lib" | grep 'hbase-mapreduce-2.6.7-tests.jar'
  write_conf 0.4 tuner
  build_tuner
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -h /mydata | tail -1
}

main() {
  export HBASE_LOG_DIR=$OUTB/main; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  rm -rf "$D" "$O"; mkdir -p "$D" "$O"
  : > "$TGT"                                   # B3e step 1: empty target -> tuner no-op
  write_conf 0.4 tuner; cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
  start_all || { stop_all; return 1; }
  local rp; rp=$(pidof_daemon regionserver)
  say "rs pid $rp cmdline:"; tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|Use.*GC' | tr '\n' ' '; echo
  grep -hE 'Allocating BlockCache|Starting, tuneOn|HeapMemoryTuner|LruBlockCache|AdaptiveLru' "$(rslog)" | head -8
  jmx start | tee "$O/reading-start.txt"
  start_sampler "$O"
  # B3c load (A5: no major compaction; compactions and splits off)
  mark load-start
  local t0=$(date +%s)
  run "$H/bin/hbase" pe --nomapred --rows=$ROWS --valueSize=1000 --presplit=4 sequentialWrite 1 > "$O/pe-load.out" 2>&1
  say "load took $(( $(date +%s)-t0 )) s"; grep -hE 'Finished|Exception' "$O/pe-load.out" | grep -v DEBUG | tail -3
  echo "flush 'TestTable'" | run "$H/bin/hbase" shell -n > "$O/flush.out" 2>&1
  sleep 10
  say "store files:"; find "$D/hbase/data/default/TestTable" -path '*/info0/*' -type f | xargs -r ls -la | awk '{s+=$5; n++; print $5, $9} END {print "TOTAL", n, s}' | tee "$O/store-files.txt" | tail -1
  mark load-end
  # B3c warm scan
  mark warm-start
  scan warm
  mark warm-end
  say "idle 30 s"; sleep 30
  jmx pre | tee "$O/reading-pre.txt"
  mkdir -p "$O/pre"; heap_readings "$rp" "$O/pre"
  # Phase A (B3e step 5): control 0.40, then 0.30 / 0.20 / 0.10
  for t in 0.40 0.30 0.20 0.10; do
    local S=$O/A-$t; mkdir -p "$S"
    jmx "A-$t-before" | tee "$S/reading-before.txt"
    local m; m=$(rslines)
    mark "A-$t-write"
    echo "$t" > "$TGT"
    wait_resize "$m"
    sleep 25
    jmx "A-$t-after" | tee "$S/reading-after.txt"
    heap_readings "$rp" "$S"
    since "$m" > "$S/rslog.txt"
    mark "A-$t-end"
  done
  # B3e step 6: back to 0.40, Phase B under a scan loop, 120 s per step
  mark B-start
  ( while [ ! -f "$O/stop-loop" ]; do
      echo "LOOPSCAN start $(date +%s.%3N)" >> "$O/marks.txt"
      "$H/bin/hbase" pe --nomapred --rows=$ROWS --caching=500 scan 1 >> "$O/pe-loop.out" 2>&1
      echo "LOOPSCAN end $(date +%s.%3N) rc=$?" >> "$O/marks.txt"
    done ) &
  local LOOP=$!
  say "scan loop pid $LOOP"
  for t in 0.40 0.30 0.20 0.10; do
    local m; m=$(rslines)
    mark "B-$t-write"
    echo "$t" > "$TGT"
    wait_resize "$m"
    sleep 120
    mark "B-$t-end"
  done
  touch "$O/stop-loop"
  for p in $(pe_pids); do say "kill PE $p"; kill "$p"; done
  wait "$LOOP"
  for i in $(seq 1 30); do [ -z "$(pe_pids)" ] && break; sleep 1; done
  say "PE left: $(pe_pids)"
  mark B-end
  sleep 15
  jmx B-after | tee "$O/reading-B-after.txt"
  stop_sampler
  grep -hE 'Setting block cache heap size|eviction started|eviction completed|No changes made by HeapMemoryTuner|heap occupancy|Allocating BlockCache|tuneOn|exceeded acceptable size|HeapMemoryTuner' "$(rslog)" > "$O/rslog-cache-lines.txt"
  grep -c 'exceeded acceptable size' "$(rslog)" > "$O/refusal-count.txt"
  stop_all
}

pc() {
  export HBASE_LOG_DIR=$OUTB/pc; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  [ -d "$D/hbase/data/default/TestTable" ] || { say "no loaded table"; return 1; }
  rm -rf "$O"; mkdir -p "$O"
  write_conf 0.10 static; cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
  start_all || { stop_all; return 1; }
  local rp; rp=$(pidof_daemon regionserver)
  say "rs pid $rp cmdline:"; tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|Use.*GC' | tr '\n' ' '; echo
  grep -hE 'Allocating BlockCache|Starting, tuneOn' "$(rslog)" | head -4
  jmx start | tee "$O/reading-start.txt"
  start_sampler "$O"
  mark scan-start
  local t0=$(date +%s)
  scan warm
  mark scan-end
  local left=$(( 300 - ($(date +%s) - t0) )); [ $left -lt 30 ] && left=30
  say "sampling $left s more"; sleep $left
  jmx PC | tee "$O/reading-PC.txt"
  mkdir -p "$O/PC"; heap_readings "$rp" "$O/PC"
  stop_sampler
  grep -hE 'Setting block cache heap size|eviction started|eviction completed|No changes made by HeapMemoryTuner|heap occupancy|Allocating BlockCache|tuneOn|exceeded acceptable size' "$(rslog)" > "$O/rslog-cache-lines.txt"
  grep -c 'exceeded acceptable size' "$(rslog)" > "$O/refusal-count.txt"
  stop_all
}

case $MODE in
  precheck) precheck ;;
  main) main ;;
  pc) pc ;;
  all) main && pc ;;
  *) echo "unknown mode"; exit 2 ;;
esac
for p in $(pe_pids); do say "leftover PE $p -> kill"; kill "$p"; done
say "final java check:"; javas; ports_busy
echo "=== cluster-run.sh $MODE end $(ts)"
