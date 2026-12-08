#!/usr/bin/env bash
# Cluster tier (B3, as amended A1, A3, A5) for
# hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize--autonomous, order 27.
# Runs ON the node (pc99). Pseudo-distributed HBase 2.6.7 on the local FS (HBase-managed ZooKeeper, HMaster and
# HRegionServer in separate JVMs, started with hbase-daemon.sh because ssh to localhost fails on these nodes).
# Every arm is a full restart of all three daemons on the same loaded table (A5: replaces "restart regionserver").
# Usage: cluster-run.sh precheck | load | arms | all
#   precheck: distribution copy, conf, port/JVM checks, hbase version; starts nothing.
#   load:     B3e steps 1-3: start (key unset, 400 MiB), PE sequentialWrite 1.5 M rows x 1000 B, flush, stop.
#   arms:     B3e step 4-5 in this fixed order: F03 (f=0.3), F06 (f=0.6), F12u (key unset), F12s (f=1.2 set),
#             PC200 (f=1.2 set, hfile.block.cache.memory.size=200 MiB), BASE (key unset, scans with cacheBlocks=false).
#             Each arm: start, reading-start, scan 1, idle 25 s, reading, scan 2, idle 25 s, reading, heap (GC x2,
#             heap_info, class histogram), clear_block_cache 'TestTable', idle 25 s, reading, heap, stop.
#   all:      load then arms.
set -uo pipefail
MODE=${1:?precheck|load|arms|all}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS
R=/mydata/jingsong-s4-hbase/hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize-run1
HN=$R/harness
C=$R/cluster; H=$C/hbase; CONF=$C/conf; D=$C/data; OUTB=$C/out
mkdir -p "$C" "$OUTB"
export HBASE_CONF_DIR=$CONF HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
JCMD=$JAVA_HOME/bin/jcmd
ROWS=1500000
M400=419430400
M200=209715200
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE start $(ts) host $(hostname -s)"
grep -q ' o27 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o27: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-200; }
ports_busy() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; }
pidof_daemon() { cat "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid" 2>/dev/null; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
rslines() { local f; f=$(rslog); [ -n "$f" ] && wc -l < "$f" || echo 0; }
since() { tail -n +"$(( $1 + 1 ))" "$(rslog)"; }   # RS log lines after mark $1
jmx() { python3 "$HN/jmxread.py" "$1"; }

write_conf() {   # $1 = hard-limit factor or "unset", $2 = hfile.block.cache.memory.size
  mkdir -p "$CONF"
  cp -r "$H"/conf/* "$CONF/"
  local fkey=""
  [ "$1" != unset ] && fkey="  <property><name>hbase.lru.blockcache.hard.capacity.limit.factor</name><value>$1</value></property>"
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
  <property><name>hfile.block.cache.policy</name><value>AdaptiveLRU</value></property>
  <property><name>hfile.block.cache.memory.size</name><value>$2</value></property>
  <property><name>hbase.regionserver.region.split.policy</name><value>org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy</value></property>
  <property><name>hbase.regionserver.compaction.enabled</name><value>false</value></property>
  <property><name>hbase.hstore.blockingStoreFiles</name><value>200</value></property>
$fkey
</configuration>
XML
  cat > "$CONF/hbase-env.sh" <<ENV
# stage-4 o27 (B3a as amended A5). HBASE_LOG_DIR and HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=1g
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC -Xloggc:\${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
ENV
  cat >> "$CONF/log4j2.properties" <<'L4J'

# stage-4 o27 (B3d, A3): the TRACE line of the reject branch (LruAdaptiveBlockCache.java:526-531) and eviction lines
logger.lruadaptive.name = org.apache.hadoop.hbase.io.hfile.LruAdaptiveBlockCache
logger.lruadaptive.level = TRACE
L4J
  say "conf: factor=$1 memory.size=$2"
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

heap_readings() {   # $1 = RS pid, $2 = output dir; GC twice, heap_info, class histogram (full file kept, excerpt with Total)
  local rp=$1 O=$2
  mkdir -p "$O"
  run $JCMD "$rp" GC.run > /dev/null; sleep 1; run $JCMD "$rp" GC.run > /dev/null; sleep 1
  $JCMD "$rp" GC.heap_info > "$O/heap_info.txt" 2>&1
  $JCMD "$rp" GC.class_histogram > "$O/histogram-full.txt" 2>&1
  grep -E 'LruCachedBlock$|io.hfile.HFileBlock$|io.hfile.SharedMemHFileBlock$|io.hfile.ExclusiveMemHFileBlock$|BlockCacheKey$| \[B$|^Total' \
    "$O/histogram-full.txt" > "$O/histogram-excerpt.txt"
  say "heap_info: $(grep -E 'used' "$O/heap_info.txt" | head -1)"
  cat "$O/histogram-excerpt.txt"
}

start_sampler() { ( exec python3 "$HN/jmxread.py" --loop 1 ) > "$1/samples.txt" 2>&1 & SAMPLER=$!; say "sampler pid $SAMPLER"; }
stop_sampler() { kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; say "sampler stopped"; }

mark() { echo "MARK $1 epoch=$(date +%s.%3N) rsline=$(rslines)" | tee -a "$O/marks.txt"; }

scan() {   # $1 = label, $2 = cacheBlocks (true|false)
  local t0=$(date +%s.%3N)
  run "$H/bin/hbase" pe --nomapred --rows=$ROWS --caching=100 --cacheBlocks=$2 scan 1 > "$O/pe-$1.out" 2>&1
  local t1=$(date +%s.%3N)
  echo "SCAN $1 cacheBlocks=$2 start=$t0 end=$t1" | tee -a "$O/marks.txt"
  grep -hE 'Finished class|Finished .* in [0-9]+ms|rows|Exception' "$O/pe-$1.out" | grep -v DEBUG | tail -4
}

rs_extract() {   # $1 = from-line mark, $2 = to-line mark, $3 = output prefix
  local a=$1 b=$2 f; f=$(rslog)
  sed -n "$((a+1)),$((b))p" "$f" > "$3.tmp"
  echo "lines=$((b-a)) rejectTrace=$(grep -c 'failed to put cacheKey' "$3.tmp") evictStart=$(grep -c 'eviction started' "$3.tmp") evictCompleted=$(grep -c 'eviction completed' "$3.tmp") evictedMB=$(grep -c 'BlockCache evicted (MB)' "$3.tmp")" > "$3-counts.txt"
  { grep 'failed to put cacheKey' "$3.tmp" | head -3; echo '...'; grep 'failed to put cacheKey' "$3.tmp" | tail -3; } > "$3-reject-sample.txt"
  grep -oE 'The hard limit size is [0-9.]+ [KMG]?B' "$3.tmp" | sort | uniq -c > "$3-hardlimit-values.txt"
  grep -oE 'current size [0-9.]+ [KMG]?B' "$3.tmp" | sort | uniq -c | sort -rn | head -5 > "$3-reject-sizes.txt"
  grep -E 'eviction started|eviction completed' "$3.tmp" | grep -oE 'total=[0-9.]+ [KMG]?B' | awk '{split($1,a,"="); u=$2; m=(u=="KB")?1024:(u=="MB")?1048576:(u=="GB")?1073741824:1; x=a[2]*m; if(x>mx)mx=x} END{printf "maxTotalBytes=%d n=%d\n", mx, NR}' > "$3-max-evict-total.txt"
  grep -E 'BlockCache evicted \(MB\)' "$3.tmp" > "$3-evicted-mb-lines.txt"
  rm -f "$3.tmp"
  cat "$3-counts.txt"
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  ls "$H/lib" | grep -c . ; ls "$H/lib" | grep 'hbase-mapreduce-2.6.7-tests.jar'
  write_conf unset $M400
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -h /mydata | tail -1
}

load() {
  export HBASE_LOG_DIR=$OUTB/load; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  rm -rf "$D" "$O"; mkdir -p "$D" "$O"
  write_conf unset $M400; cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
  start_all || { stop_all; return 1; }
  wait_regions 1 || { stop_all; return 1; }
  mark load-start
  local t0=$(date +%s)
  run "$H/bin/hbase" pe --nomapred --rows=$ROWS --valueSize=1000 --blockSize=65536 --presplit=4 sequentialWrite 1 > "$O/pe-load.out" 2>&1
  say "load took $(( $(date +%s)-t0 )) s"; grep -hE 'Finished|Exception' "$O/pe-load.out" | grep -v DEBUG | tail -3
  echo "flush 'TestTable'" | run "$H/bin/hbase" shell -n > "$O/flush.out" 2>&1
  sleep 10
  say "store files:"; find "$D/hbase/data/default/TestTable" -path '*/info0/*' -type f | xargs -r ls -la | awk '{s+=$5; n++; print $5, $9} END {print "TOTAL", n, s}' | tee "$O/store-files.txt" | tail -1
  mark load-end
  jmx after-load | tee "$O/reading-after-load.txt"
  stop_all
  say "store files after stop:"; find "$D/hbase/data/default/TestTable" -path '*/info0/*' -type f | xargs -r ls -la | awk '{s+=$5; n++} END {print "TOTAL", n, s}' | tee -a "$O/store-files.txt"
}

arm() {   # $1 = label, $2 = factor|unset, $3 = memory.size, $4 = cacheBlocks
  local L=$1
  export HBASE_LOG_DIR=$OUTB/$L; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  [ -d "$D/hbase/data/default/TestTable" ] || { say "no loaded table"; return 1; }
  rm -rf "$O"; mkdir -p "$O"
  say "##### ARM $L factor=$2 memory.size=$3 cacheBlocks=$4"
  write_conf "$2" "$3"; cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
  start_all || { stop_all; return 1; }
  local nreg; nreg=$(sed -n 's/.* regions=\([0-9]*\).*/\1/p' "$OUTB/load/reading-after-load.txt")
  wait_regions "${nreg:-6}" || { stop_all; return 1; }
  local rp; rp=$(pidof_daemon regionserver)
  say "rs pid $rp cmdline:"; tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|UseG1|UseConc' | tr '\n' ' '; echo
  grep -hE 'Allocating BlockCache' "$(rslog)" | head -2 | tee "$O/allocating.txt"
  jmx start | tee "$O/reading-start.txt"
  start_sampler "$O"
  mark s1-start; local m1; m1=$(rslines)
  scan s1 "$4"
  mark s1-end; say "idle 25 s"; sleep 25
  jmx S1 | tee "$O/reading-S1.txt"
  local m2; m2=$(rslines); rs_extract "$m1" "$m2" "$O/rs-s1"
  mark s2-start
  scan s2 "$4"
  mark s2-end; say "idle 25 s"; sleep 25
  jmx S2 | tee "$O/reading-S2.txt"
  local m3; m3=$(rslines); rs_extract "$m2" "$m3" "$O/rs-s2"
  heap_readings "$rp" "$O/P"
  jmx P-after-heap | tee "$O/reading-P-after-heap.txt"
  mark clear-start
  echo "clear_block_cache 'TestTable'" | run "$H/bin/hbase" shell -n > "$O/clear.out" 2>&1
  grep -vE 'DEBUG|INFO|WARN' "$O/clear.out" | tail -4
  say "idle 25 s"; sleep 25
  jmx CLR | tee "$O/reading-CLR.txt"
  heap_readings "$rp" "$O/CLR"
  mark clear-end
  stop_sampler
  grep -hE 'Allocating BlockCache|LruAdaptiveBlockCache|BlockCache evicted \(MB\)' "$(rslog)" | grep -v 'failed to put cacheKey' | grep -vE 'eviction (started|completed)' | head -20 > "$O/rs-cache-lines-head.txt"
  stop_all
}

arms() {
  arm F03 0.3 $M400 true &&
  arm F06 0.6 $M400 true &&
  arm F12u unset $M400 true &&
  arm F12s 1.2 $M400 true &&
  arm PC200 1.2 $M200 true &&
  arm BASE unset $M400 false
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
