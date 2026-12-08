#!/usr/bin/env bash
# Cluster tier (B3, as amended A1, A3, A5) for hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous,
# order 28. Runs ON the node (pc99). Pseudo-distributed HBase 2.6.7 on the local FS (HBase-managed ZooKeeper, HMaster
# and HRegionServer in separate JVMs, started with hbase-daemon.sh because ssh to localhost fails on these nodes).
# Each value of hfile.block.cache.size is a full restart of all three daemons on the same loaded table (B3b).
# Usage: cluster-run.sh precheck | load | arms | all
#   precheck: distribution copy, conf, port/JVM checks, hbase version; starts nothing.
#   load:     B3e steps 1-2: start (f=0.40), PE sequentialWrite 2,000,000 rows x 1000 B (--presplit=4, A5), flush,
#             major_compact, wait for compaction_state NONE and one HFile per region, du, stop.
#   arms:     B3e steps 3-5 in this fixed order: F010, F020, F040 (cacheBlocks=true, 2,000,000 rows per pass),
#             C1 (f=0.40, cacheBlocks=false), C2 (f=0.40, 300,000 rows). Each arm: start, regions online, baseline
#             (JMX B0/M, heap H0), sampler, scan pass 1, idle 25 s, reading B1 + heap H1, scan pass 2, idle 25 s,
#             reading B2 + heap H2, sampler stop, RS log extract (TRACE eviction lines), stop.
#   all:      load then arms.
set -uo pipefail
MODE=${1:?precheck|load|arms|all}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS
R=/mydata/jingsong-s4-hbase/hfile.block.cache.size-cacheBlock-currentAcceptableSize-run1
HN=$R/harness
C=$R/cluster; H=$C/hbase; CONF=$C/conf; D=$C/data; OUTB=$C/out
mkdir -p "$C" "$OUTB"
export HBASE_CONF_DIR=$CONF HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
JCMD=$JAVA_HOME/bin/jcmd
JSTAT=$JAVA_HOME/bin/jstat
ROWS=2000000
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE start $(ts) host $(hostname -s)"
grep -q ' o28 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o28: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-200; }
ports_busy() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; }
pidof_daemon() { cat "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid" 2>/dev/null; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
rslines() { local f; f=$(rslog); [ -n "$f" ] && wc -l < "$f" || echo 0; }
jmx() { python3 "$HN/jmxread.py" "$1"; }
shell() { echo "$1" | "$H/bin/hbase" shell -n 2>&1; }

write_conf() {   # $1 = hfile.block.cache.size, $2 = compaction enabled (true|false)
  mkdir -p "$CONF"
  cp -r "$H"/conf/* "$CONF/"
  cat > "$CONF/hbase-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/root</value></property>
  <property><name>hbase.wal.dir</name><value>file://$D/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$D/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$D/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.wal.provider</name><value>filesystem</value></property>
  <property><name>hfile.block.cache.policy</name><value>AdaptiveLRU</value></property>
  <property><name>hfile.block.cache.size</name><value>$1</value></property>
  <property><name>hbase.regionserver.global.memstore.size</name><value>0.4</value></property>
  <property><name>hbase.regionserver.region.split.policy</name><value>org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy</value></property>
  <property><name>hbase.regionserver.compaction.enabled</name><value>$2</value></property>
</configuration>
XML
  cat > "$CONF/hbase-env.sh" <<ENV
# stage-4 o28 (B3a as amended A1/A5). HBASE_LOG_DIR and HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_HEAPSIZE=1G
export HBASE_MANAGES_ZK=true
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC -Xloggc:\${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
ENV
  cat >> "$CONF/log4j2.properties" <<'L4J'

# stage-4 o28 (B3d, A3): TRACE lines of LruAdaptiveBlockCache.evict() ("eviction started; Attempting to free X of total=Y")
logger.lruadaptive.name = org.apache.hadoop.hbase.io.hfile.LruAdaptiveBlockCache
logger.lruadaptive.level = TRACE
L4J
  say "conf: hfile.block.cache.size=$1 compaction.enabled=$2"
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
  return 0
}

wait_regions() {   # $1 = minimum region count on the RS
  local t0=$(date +%s) n
  while :; do
    n=$(jmx regions | sed -n 's/.* regions=\([0-9]*\).*/\1/p')
    [ -n "$n" ] && [ "$n" -ge "$1" ] && { say "regions online: $n ($(( $(date +%s)-t0 )) s)"; break; }
    [ $(( $(date +%s)-t0 )) -gt 300 ] && { say "regions NOT online after 300 s: $n"; return 1; }
    sleep 3
  done
  sleep 10
}

stop_all() {
  local mp rp zp
  mp=$(pidof_daemon master); rp=$(pidof_daemon regionserver); zp=$(pidof_daemon zookeeper)
  say "stopping: master=$mp rs=$rp zk=$zp"
  run timeout 180 "$H/bin/hbase" master stop --shutDownCluster
  for p in $rp $mp; do
    for i in $(seq 1 90); do kill -0 "$p" 2>/dev/null || break; sleep 2; done
    kill -0 "$p" 2>/dev/null && { say "pid $p still alive -> TERM"; kill "$p"; sleep 10; kill -9 "$p" 2>/dev/null; }
  done
  run "$H/bin/hbase-daemon.sh" stop zookeeper
  for i in $(seq 1 60); do kill -0 "$zp" 2>/dev/null || break; sleep 1; done
  kill -0 "$zp" 2>/dev/null && { say "zk $zp still alive -> KILL"; kill -9 "$zp"; }
  sleep 2
  say "java after stop:"; javas
  say "ports after stop:"; ports_busy
  return 0
}

heap_reading() {   # $1 = RS pid, $2 = label; GC twice, jstat (filed), class histogram Total (primary, A3)
  local rp=$1 L=$2 Q=$O/heap-$2
  mkdir -p "$Q"
  run $JCMD "$rp" GC.run > /dev/null; sleep 1; run $JCMD "$rp" GC.run > /dev/null; sleep 2
  $JSTAT -gc "$rp" > "$Q/jstat.txt" 2>&1
  local js; js=$(awk 'NR==2{printf "%.0f", ($3+$4+$6+$8)*1024}' "$Q/jstat.txt")
  $JCMD "$rp" GC.class_histogram > "$Q/histogram-full.txt" 2>&1
  local tot; tot=$(awk '/^Total/{print $3}' "$Q/histogram-full.txt")
  grep -E 'LruCachedBlock$|io.hfile.HFileBlock$|io.hfile.SharedMemHFileBlock$|io.hfile.ExclusiveMemHFileBlock$|BlockCacheKey$| \[B$|^Total' \
    "$Q/histogram-full.txt" > "$Q/histogram-excerpt.txt"
  echo "HEAP $L epoch=$(date +%s.%3N) histTotal=$tot jstatUsed=$js" | tee -a "$O/heap.txt"
  cat "$Q/histogram-excerpt.txt"
  gzip -f "$Q/histogram-full.txt"
}

start_sampler() { ( exec python3 "$HN/jmxread.py" --loop 1 ) > "$1/samples.txt" 2>&1 & SAMPLER=$!; say "sampler pid $SAMPLER"; }
stop_sampler() { kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; say "sampler stopped"; }

mark() { echo "MARK $1 epoch=$(date +%s.%3N) rsline=$(rslines)" | tee -a "$O/marks.txt"; }

scan() {   # $1 = label, $2 = cacheBlocks (true|false), $3 = rows
  local t0=$(date +%s.%3N)
  run "$H/bin/hbase" pe --nomapred --rows=$3 --cacheBlocks=$2 scan 1 > "$O/pe-$1.out" 2>&1
  local t1=$(date +%s.%3N)
  echo "SCAN $1 cacheBlocks=$2 rows=$3 start=$t0 end=$t1" | tee -a "$O/marks.txt"
  grep -hE 'Finished class|Finished .* in [0-9]+ms|Exception' "$O/pe-$1.out" | grep -v DEBUG | tail -4
}

rs_extract() {   # $1 = from-line mark, $2 = to-line mark, $3 = output prefix
  local a=$1 b=$2 f; f=$(rslog)
  sed -n "$((a+1)),$((b))p" "$f" > "$3.tmp"
  echo "lines=$((b-a)) evictStart=$(grep -c 'eviction started' "$3.tmp") evictCompleted=$(grep -c 'eviction completed' "$3.tmp") rejectTrace=$(grep -c 'failed to put cacheKey' "$3.tmp") evictedMBLines=$(grep -c 'BlockCache evicted (MB)' "$3.tmp") tooLarge=$(grep -c 'Trying to cache too large' "$3.tmp")" > "$3-counts.txt"
  # every eviction run's starting total (bytes, from the TRACE line) and the size it left (completed total)
  grep 'eviction started' "$3.tmp" | grep -oE 'Attempting to free -?[0-9.]+ [KMG]?B of total=[0-9.]+ [KMG]?B' > "$3-evict-started.txt"
  grep 'eviction completed' "$3.tmp" | grep -oE 'freed=[0-9.]+ [KMG]?B, total=[0-9.]+ [KMG]?B' > "$3-evict-completed.txt"
  { head -3 "$3-evict-started.txt"; echo ...; tail -3 "$3-evict-started.txt"; } > "$3-evict-started-sample.txt"
  { grep 'failed to put cacheKey' "$3.tmp" | head -3; echo '...'; grep 'failed to put cacheKey' "$3.tmp" | tail -3; } > "$3-reject-sample.txt"
  grep -E 'BlockCache evicted \(MB\)' "$3.tmp" > "$3-evicted-mb-lines.txt"
  rm -f "$3.tmp"
  cat "$3-counts.txt"
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  ls "$H/lib" | grep -c . ; ls "$H/lib" | grep 'hbase-mapreduce-2.6.7-tests.jar'
  write_conf 0.4 true
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -h /mydata | tail -1
}

storefiles() { find "$D/root/data/default/TestTable" -path '*/info0/*' -type f | xargs -r ls -la | awk '{s+=$5; n++; print $5, $9} END {print "TOTAL", n, s}'; }

load() {
  export HBASE_LOG_DIR=$OUTB/load; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  rm -rf "$D" "$O"; mkdir -p "$D" "$O"
  write_conf 0.4 true; cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
  start_all || { stop_all; return 1; }
  wait_regions 1 || { stop_all; return 1; }
  mark load-start
  local t0=$(date +%s)
  run "$H/bin/hbase" pe --nomapred --rows=$ROWS --valueSize=1000 --presplit=4 sequentialWrite 1 > "$O/pe-load.out" 2>&1
  say "load took $(( $(date +%s)-t0 )) s"; grep -hE 'Finished|Exception' "$O/pe-load.out" | grep -v DEBUG | tail -3
  shell "flush 'TestTable'" > "$O/flush.out"; sleep 10
  say "store files after flush:"; storefiles | tee "$O/store-files-flush.txt" | tail -1
  shell "major_compact 'TestTable'" > "$O/major-compact.out"
  t0=$(date +%s)
  while :; do
    sleep 10
    local st n; st=$(shell "compaction_state 'TestTable'" | grep -oE '^(NONE|MINOR|MAJOR|MAJOR_AND_MINOR)' | tail -1)
    n=$(storefiles | awk '/^TOTAL/{print $2}')
    say "compaction_state=$st files=$n ($(( $(date +%s)-t0 )) s)"
    [ "$st" = NONE ] && [ "$n" = 4 ] && break
    [ $(( $(date +%s)-t0 )) -gt 1200 ] && { say "compaction not done after 1200 s"; break; }
  done
  sleep 10
  say "store files after major compaction:"; storefiles | tee "$O/store-files.txt" | tail -1
  du -sb "$D/root/data/default/TestTable" | tee "$O/du.txt"
  mark load-end
  jmx after-load | tee "$O/reading-after-load.txt"
  stop_all
  say "store files after stop:"; storefiles | tail -1 | tee -a "$O/store-files.txt"
}

arm() {   # $1 = label, $2 = hfile.block.cache.size, $3 = cacheBlocks, $4 = rows per pass
  local L=$1
  export HBASE_LOG_DIR=$OUTB/$L; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  [ -d "$D/root/data/default/TestTable" ] || { say "no loaded table"; return 1; }
  rm -rf "$O"; mkdir -p "$O"
  say "##### ARM $L f=$2 cacheBlocks=$3 rows=$4"
  write_conf "$2" false; cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
  storefiles | tail -1 | sed 's/^/before-start /' | tee "$O/store-files.txt"
  start_all || { stop_all; return 1; }
  wait_regions 4 || { stop_all; return 1; }
  local rp; rp=$(pidof_daemon regionserver)
  say "rs pid $rp cmdline:"; tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|UseG1|UseConc' | tr '\n' ' ' | tee "$O/rs-cmdline.txt"; echo
  grep -hE 'Allocating BlockCache' "$(rslog)" | head -2 | tee "$O/allocating.txt"
  jmx B0 | tee "$O/reading-B0.txt"
  heap_reading "$rp" H0
  jmx B0-after-heap | tee "$O/reading-B0-after-heap.txt"
  start_sampler "$O"
  mark s1-start; local m1; m1=$(rslines)
  scan s1 "$3" "$4"
  mark s1-end; say "idle 25 s"; sleep 25
  jmx B1 | tee "$O/reading-B1.txt"
  local m2; m2=$(rslines); rs_extract "$m1" "$m2" "$O/rs-s1"
  heap_reading "$rp" H1
  mark s2-start; m2=$(rslines)
  scan s2 "$3" "$4"
  mark s2-end; say "idle 25 s"; sleep 25
  jmx B2 | tee "$O/reading-B2.txt"
  local m3; m3=$(rslines); rs_extract "$m2" "$m3" "$O/rs-s2"
  heap_reading "$rp" H2
  stop_sampler
  grep -hE 'LruAdaptiveBlockCache|LruBlockCache' "$(rslog)" | grep -vE 'eviction (started|completed)|freeing ' | head -5 > "$O/rs-cache-class-lines.txt"
  grep -c 'eviction started' "$(rslog)" | sed 's/^/evictStartTotal=/' > "$O/rs-total-counts.txt"
  grep -c 'failed to put cacheKey' "$(rslog)" | sed 's/^/rejectTotal=/' >> "$O/rs-total-counts.txt"
  stop_all
  storefiles | tail -1 | sed 's/^/after-stop /' | tee -a "$O/store-files.txt"
}

arms() {
  arm F010 0.1 true $ROWS &&
  arm F020 0.2 true $ROWS &&
  arm F040 0.4 true $ROWS &&
  arm C1 0.4 false $ROWS &&
  arm C2 0.4 true 300000
}

case $MODE in
  precheck) precheck ;;
  load) load ;;
  arms) arms ;;
  all) load && arms ;;
  *) echo "unknown mode"; exit 2 ;;
esac
say "final java check:"; javas; ports_busy
echo "=== cluster-run.sh $MODE end $(ts)"
