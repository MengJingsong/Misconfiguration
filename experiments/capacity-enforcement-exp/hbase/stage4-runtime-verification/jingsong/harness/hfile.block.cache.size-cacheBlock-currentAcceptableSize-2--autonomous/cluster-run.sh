#!/usr/bin/env bash
# Cluster tier (B3, as amended A1, A3, A5) for hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous,
# order 31. Runs ON the node (pc75). Pseudo-distributed HBase 2.6.7 on the local FS (HBase-managed ZooKeeper, HMaster
# and HRegionServer in separate JVMs, started with hbase-daemon.sh because ssh to localhost fails on these nodes).
# Each knob row is a full restart of all three daemons on the same loaded table (B3e step 3.1 as amended A5).
# Usage: cluster-run.sh precheck | load | arms | all
#   precheck: distribution copy, conf, port/JVM checks, hbase version; starts nothing.
#   load:     B3c step 1 / B3e steps 1-2: start (f=0.1), PE sequentialWrite 3 x 1,000,000 rows x 1000 B --presplit=8,
#             flush, major_compact, wait for compaction_state NONE and one HFile per region, du, stop.
#   arms:     B3e step 3 in this fixed order: C1 (f=0.1), C2 (0.2), C3ctl (0.4, the below-cap control scan of
#             500,000 rows, its own fresh start, A5), C3 (0.4), C4 (0.4 + acceptable 0.5 / min 0.45). Each main arm:
#             start, 10 regions online, baseline B0 (JMX) + H0 (heap), samplers (JMX 1 s, jstat 5 s), scan pass (a)
#             3,000,000 rows, reading Ba + heap H1, random-read pass (b) 8 x 375,000 gets, idle 60 s, reading B2 +
#             heap H2 (+ histogram), samplers stop, RS log extract (TRACE eviction lines), stop.
#   all:      load then arms.
set -uo pipefail
MODE=${1:?precheck|load|arms|all}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS
R=/mydata/jingsong-s4-hbase/hfile.block.cache.size-cacheBlock-currentAcceptableSize-2-run1
HN=$R/harness
C=$R/cluster; H=$C/hbase; CONF=$C/conf; D=$C/data; OUTB=$C/out
mkdir -p "$C" "$OUTB"
export HBASE_CONF_DIR=$CONF HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
JCMD=$JAVA_HOME/bin/jcmd
JSTAT=$JAVA_HOME/bin/jstat
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE start $(ts) host $(hostname -s)"
grep -q ' o31 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o31: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-200; }
ports_busy() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; }
pidof_daemon() { cat "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid" 2>/dev/null; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
rslines() { local f; f=$(rslog); [ -n "$f" ] && wc -l < "$f" || echo 0; }
jmx() { python3 "$HN/jmxread.py" "$1"; }
shell() { echo "$1" | "$H/bin/hbase" shell -n 2>&1; }

write_conf() {   # $1 = hfile.block.cache.size, $2 = compaction enabled (true|false), $3 = extra properties (xml)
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
  <property><name>hfile.block.cache.size</name><value>$1</value></property>
  <property><name>hbase.rs.cacheblocksonwrite</name><value>false</value></property>
  <property><name>hbase.rs.prefetchblocksonopen</name><value>false</value></property>
  <property><name>hbase.regionserver.global.memstore.size</name><value>0.4</value></property>
  <property><name>hbase.regionserver.region.split.policy</name><value>org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy</value></property>
  <property><name>hbase.regionserver.compaction.enabled</name><value>$2</value></property>
$3
</configuration>
XML
  cat > "$CONF/hbase-env.sh" <<ENV
# stage-4 o31 (B3a as amended A1/A5). HBASE_LOG_DIR and HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_HEAPSIZE=1G
export HBASE_MANAGES_ZK=true
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC -Xloggc:\${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
ENV
  cat >> "$CONF/log4j2.properties" <<'L4J'

# stage-4 o31 (B3d, A3): TRACE lines of LruBlockCache.evict() ("eviction started; Attempting to free X of total=Y")
# and of the hard-limit reject at :415 ("failed to put cacheKey")
logger.lrublockcache.name = org.apache.hadoop.hbase.io.hfile.LruBlockCache
logger.lrublockcache.level = TRACE
L4J
  say "conf: hfile.block.cache.size=$1 compaction.enabled=$2 extra=[$(echo "$3" | tr -d '\n')]"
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
  sleep 15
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

heap_reading() {   # $1 = RS pid, $2 = label; GC twice, jstat (filed, recorded), class histogram Total (banded, A3)
  local rp=$1 L=$2 Q=$O/heap-$2
  mkdir -p "$Q"
  run $JCMD "$rp" GC.run > /dev/null; sleep 1; run $JCMD "$rp" GC.run > /dev/null; sleep 3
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

start_samplers() {
  ( exec python3 "$HN/jmxread.py" --loop 1 ) > "$O/samples.txt" 2>&1 & SAMPLER=$!
  ( exec $JSTAT -gc -t "$1" 5000 ) > "$O/jstat-5s.txt" 2>&1 & JSTATP=$!
  say "sampler pid $SAMPLER jstat pid $JSTATP"
}
stop_samplers() { kill "$SAMPLER" "$JSTATP" 2>/dev/null; wait "$SAMPLER" "$JSTATP" 2>/dev/null; say "samplers stopped"; }

mark() { echo "MARK $1 epoch=$(date +%s.%3N) rsline=$(rslines)" | tee -a "$O/marks.txt"; }

pe_run() {   # $1 = label, rest = pe args
  local L=$1; shift
  local t0=$(date +%s.%3N)
  run "$H/bin/hbase" pe --nomapred "$@" > "$O/pe-$L.out" 2>&1
  local rc=$?
  local t1=$(date +%s.%3N)
  echo "PE $L rc=$rc args=[$*] start=$t0 end=$t1" | tee -a "$O/marks.txt"
  grep -hE 'Finished class|Exception|ERROR' "$O/pe-$L.out" | grep -v DEBUG | tail -10
}

rs_extract() {   # $1 = from-line mark, $2 = to-line mark, $3 = output prefix
  local a=$1 b=$2 f; f=$(rslog)
  sed -n "$((a+1)),$((b))p" "$f" > "$3.tmp"
  echo "lines=$((b-a)) evictStart=$(grep -c 'eviction started' "$3.tmp") evictCompleted=$(grep -c 'eviction completed' "$3.tmp") rejectTrace=$(grep -c 'failed to put cacheKey' "$3.tmp") tooLarge=$(grep -c 'Trying to cache too large' "$3.tmp") oom=$(grep -c 'OutOfMemoryError' "$3.tmp")" > "$3-counts.txt"
  # every eviction run's starting total (TRACE line) and the size it left (completed total), with timestamps
  grep 'eviction started' "$3.tmp" | sed -E 's/^([0-9-]+T?[ 0-9:,.]+).*(Attempting to free -?[0-9.]+ [KMGT]?B of total=[0-9.]+ [KMGT]?B).*/\1 | \2/' > "$3-evict-started.txt"
  grep 'eviction completed' "$3.tmp" | sed -E 's/^([0-9-]+T?[ 0-9:,.]+).*(freed=[0-9.]+ [KMGT]?B, total=[0-9.]+ [KMGT]?B).*/\1 | \2/' > "$3-evict-completed.txt"
  { head -3 "$3-evict-started.txt"; echo ...; tail -3 "$3-evict-started.txt"; } > "$3-evict-started-sample.txt"
  { grep 'failed to put cacheKey' "$3.tmp" | head -3; echo '...'; grep 'failed to put cacheKey' "$3.tmp" | tail -3; } > "$3-reject-sample.txt"
  grep 'failed to put cacheKey' "$3.tmp" | sed -E 's/^([0-9-]+T?[ 0-9:,.]+).*current size ([0-9.]+ [KMGT]?B).*hard limit size is ([0-9.]+ [KMGT]?B).*/\1 | \2 | \3/' > "$3-rejects.txt"
  rm -f "$3.tmp"
  cat "$3-counts.txt"
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  ls "$H/lib" | grep -c . ; ls "$H/lib" | grep 'hbase-mapreduce-2.6.7-tests.jar'
  write_conf 0.1 true ""
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -h /mydata | tail -1
}

storefiles() { find "$D/root/data/default/TestTable" -path '*/info0/*' -type f | xargs -r ls -la | awk '{s+=$5; n++; print $5, $9} END {print "TOTAL", n, s}'; }

load() {
  export HBASE_LOG_DIR=$OUTB/load; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  rm -rf "$D" "$O"; mkdir -p "$D" "$O"
  write_conf 0.1 true ""; cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
  start_all || { stop_all; return 1; }
  wait_regions 1 || { stop_all; return 1; }
  mark load-start
  local t0=$(date +%s)
  pe_run load --presplit=8 --rows=1000000 --valueSize=1000 sequentialWrite 3
  say "load took $(( $(date +%s)-t0 )) s"
  shell "flush 'TestTable'" > "$O/flush.out"; sleep 10
  say "store files after flush:"; storefiles | tee "$O/store-files-flush.txt" | tail -1
  shell "major_compact 'TestTable'" > "$O/major-compact.out"
  t0=$(date +%s)
  while :; do
    sleep 10
    local st n; st=$(shell "compaction_state 'TestTable'" | grep -oE '^(NONE|MINOR|MAJOR|MAJOR_AND_MINOR)' | tail -1)
    n=$(storefiles | awk '/^TOTAL/{print $2}')
    say "compaction_state=$st files=$n ($(( $(date +%s)-t0 )) s)"
    [ "$st" = NONE ] && [ "$n" = 8 ] && break
    [ $(( $(date +%s)-t0 )) -gt 1500 ] && { say "compaction not done after 1500 s"; break; }
  done
  sleep 10
  say "store files after major compaction:"; storefiles | tee "$O/store-files.txt" | tail -1
  du -sb "$D/root/data/default/TestTable" "$D/root" "$D/wal" | tee "$O/du.txt"
  mark load-end
  jmx after-load | tee "$O/reading-after-load.txt"
  stop_all
  say "store files after stop:"; storefiles | tail -1 | tee -a "$O/store-files.txt"
}

arm_start() {   # $1 = label, $2 = f, $3 = extra xml
  local L=$1
  export HBASE_LOG_DIR=$OUTB/$L; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  [ -d "$D/root/data/default/TestTable" ] || { say "no loaded table"; return 1; }
  rm -rf "$O"; mkdir -p "$O"
  say "##### ARM $L f=$2 extra=[$(echo "$3" | tr -d '\n')]"
  write_conf "$2" false "$3"; cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
  storefiles | tail -1 | sed 's/^/before-start /' | tee "$O/store-files.txt"
  start_all || { stop_all; return 1; }
  wait_regions 10 || { stop_all; return 1; }
  RP=$(pidof_daemon regionserver)
  say "rs pid $RP cmdline:"; tr '\0' '\n' < /proc/$RP/cmdline | grep -E '^-X|UseG1|UseConc' | tr '\n' ' ' | tee "$O/rs-cmdline.txt"; echo
  grep -hE 'Allocating BlockCache' "$(rslog)" | head -2 | tee "$O/allocating.txt"
  jmx B0 | tee "$O/reading-B0.txt"
  heap_reading "$RP" H0
  jmx B0-after-heap | tee "$O/reading-B0-after-heap.txt"
  return 0
}

arm_end() {
  stop_samplers
  grep -c 'eviction started' "$(rslog)" | sed 's/^/evictStartTotal=/' > "$O/rs-total-counts.txt"
  grep -c 'failed to put cacheKey' "$(rslog)" | sed 's/^/rejectTotal=/' >> "$O/rs-total-counts.txt"
  grep -c 'OutOfMemoryError' "$HBASE_LOG_DIR"/hbase-*-regionserver-*.{log,out} | sed 's/^/oom /' >> "$O/rs-total-counts.txt"
  { grep -hE 'hfile\.(LruBlockCache|LruAdaptiveBlockCache|TinyLfuBlockCache|CombinedBlockCache|BucketCache)' "$(rslog)" | head -3
    grep -hE 'hfile\.(LruAdaptiveBlockCache|TinyLfuBlockCache|CombinedBlockCache|BucketCache)' "$(rslog)" | head -3; } > "$O/rs-cache-class-lines.txt"
  grep -h 'totalSize=.*usedSize=' "$(rslog)" > "$O/rs-stats-lines.txt"
  stop_all
  storefiles | tail -1 | sed 's/^/after-stop /' | tee -a "$O/store-files.txt"
}

arm() {   # $1 = label, $2 = f, $3 = extra xml   (B3e step 3.1-3.7)
  arm_start "$1" "$2" "$3" || return 1
  start_samplers "$RP"
  mark a-start; local m1; m1=$(rslines)
  pe_run a --rows=3000000 --cacheBlocks=true scan 1
  mark a-end
  jmx Ba | tee "$O/reading-Ba.txt"
  local m2; m2=$(rslines); rs_extract "$m1" "$m2" "$O/rs-a"
  heap_reading "$RP" H1
  mark b-start; m2=$(rslines)
  pe_run b --rows=375000 --cacheBlocks=true randomRead 8
  mark b-end; say "idle 60 s"; sleep 60
  jmx B2 | tee "$O/reading-B2.txt"
  local m3; m3=$(rslines); rs_extract "$m2" "$m3" "$O/rs-b"
  heap_reading "$RP" H2
  jmx B2-after-heap | tee "$O/reading-B2-after-heap.txt"
  arm_end
}

ctl_arm() {   # C3 below-cap control (B3e step 3.4 as amended A5): fresh start at 0.4, 500,000-row scan, idle 25 s
  arm_start C3ctl 0.4 "" || return 1
  start_samplers "$RP"
  mark ctl-start; local m1; m1=$(rslines)
  pe_run ctl --rows=500000 --cacheBlocks=true scan 1
  mark ctl-end; say "idle 25 s"; sleep 25
  jmx Bc | tee "$O/reading-Bc.txt"
  local m2; m2=$(rslines); rs_extract "$m1" "$m2" "$O/rs-ctl"
  heap_reading "$RP" Hc
  arm_end
}

C4XML='  <property><name>hbase.lru.blockcache.acceptable.factor</name><value>0.5</value></property>
  <property><name>hbase.lru.blockcache.min.factor</name><value>0.45</value></property>'

arms() {
  arm C1 0.1 "" &&
  arm C2 0.2 "" &&
  ctl_arm &&
  arm C3 0.4 "" &&
  arm C4 0.4 "$C4XML"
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
