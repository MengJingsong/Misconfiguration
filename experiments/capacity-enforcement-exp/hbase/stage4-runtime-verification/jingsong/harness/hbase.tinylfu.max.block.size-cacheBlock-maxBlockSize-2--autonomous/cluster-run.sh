#!/usr/bin/env bash
# Cluster tier (B3, as amended A1, A4, A5) for hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous,
# order 34. Runs ON the node (pc75). Pseudo-distributed HBase 2.6.7 on the local FS (HBase-managed ZooKeeper, HMaster
# and HRegionServer in separate JVMs, started with hbase-daemon.sh because ssh to localhost fails on these nodes).
# RegionServer -Xms4g -Xmx4g G1 (B3a), hfile.block.cache.policy=TinyLFU, hfile.block.cache.size=0.4, no L2, tuner off.
# Usage: cluster-run.sh precheck | instcheck | load | arms | all
#   instcheck: instrument check before the freeze: empty instance, knob 524288; /conf, rs-status, JMX, two histograms.
#   precheck: distribution copy, conf, port/JVM checks, hbase version; starts nothing.
#   load:     B3c/B3e steps 3+5 (A5): PE sequentialWrite 10,000 rows x 100,000 B into TLFU (BLOCKSIZE 1 MiB),
#             TLFU16 (16 MiB) and TLFU64 (64 KiB, B3h control 3), DisabledRegionSplitPolicy, flush, major_compact to
#             one HFile per table, HFile trailers, stop.
#   arms:     A B C D (table TLFU, knob 524288 / 1048576 / 4194304 / unset), E (TLFU16, unset), SB (TLFU64, 524288).
#             Each arm: restart all daemons; regions online; cache class, knob (/conf), Allocating line; reading start;
#             1-s sampler; control scan cacheBlocks=false (B3h control 2, also the warm-up); idle 30 s; S0 + heap L0;
#             scan 1; idle 30 s; S1 + heap L1 (two histograms); scan 2; idle 30 s; S2 + heap L2; log greps; stop.
#   all:      load then arms.
set -uo pipefail
MODE=${1:?precheck|load|arms|all}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS
R=/mydata/jingsong-s4-hbase/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2-run1
HN=$R/harness
C=$R/cluster; H=$C/hbase; CONF=$C/conf; D=$C/data; OUTB=$C/out
mkdir -p "$C" "$OUTB"
export HBASE_CONF_DIR=$CONF HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
JCMD=$JAVA_HOME/bin/jcmd
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE start $(ts) host $(hostname -s)"
grep -q ' o34 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o34: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-200; }
ports_busy() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; }
pidof_daemon() { cat "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid" 2>/dev/null; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
jmx() { python3 "$HN/jmxread.py" "$1"; }
shell() { echo "$1" | "$H/bin/hbase" shell -n 2>&1; }

write_conf() {   # $1 = hbase.tinylfu.max.block.size or "unset", $2 = compaction enabled (true|false)
  mkdir -p "$CONF"
  cp -r "$H"/conf/* "$CONF/"
  local knob=""
  [ "$1" != unset ] && knob="  <property><name>hbase.tinylfu.max.block.size</name><value>$1</value></property>"
  cat > "$CONF/hbase-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/root</value></property>
  <property><name>hbase.wal.dir</name><value>file://$D/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$D/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$D/zk</value></property>
  <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.wal.provider</name><value>filesystem</value></property>
  <property><name>hfile.block.cache.policy</name><value>TinyLFU</value></property>
  <property><name>hfile.block.cache.size</name><value>0.4</value></property>
  <property><name>hbase.regionserver.region.split.policy</name><value>org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy</value></property>
  <property><name>hbase.regionserver.compaction.enabled</name><value>$2</value></property>
$knob
</configuration>
XML
  cat > "$CONF/hbase-env.sh" <<ENV
# stage-4 o34 (B3a as amended A1/A5). HBASE_LOG_DIR and HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_HEAPSIZE=1G
export HBASE_MANAGES_ZK=true
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:+UseG1GC -Xloggc:\${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
ENV
  say "conf: hbase.tinylfu.max.block.size=$1 compaction.enabled=$2"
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

hist() {   # $1 = RS pid, $2 = dir; GC.run twice, then GC.class_histogram (live, full GC); prints Total and [B
  local rp=$1 Q=$2
  mkdir -p "$Q"
  $JCMD "$rp" GC.run > /dev/null; sleep 1; $JCMD "$rp" GC.run > /dev/null; sleep 2
  $JCMD "$rp" GC.class_histogram > "$Q/histogram-full.txt" 2>&1
  grep -E 'TinyLfuBlockCache$|io.hfile.LruBlockCache$|CombinedBlockCache$|bucket.BucketCache$|io.hfile.HFileBlock$|io.hfile.SharedMemHFileBlock$|io.hfile.ExclusiveMemHFileBlock$|BlockCacheKey$|benmanes\.caffeine\.cache\.[A-Za-z]+$| \[B$|^Total' \
    "$Q/histogram-full.txt" > "$Q/histogram-excerpt.txt"
  gzip -f "$Q/histogram-full.txt"
  echo "$(awk '/^Total/{print $3}' "$Q/histogram-excerpt.txt") $(awk '$4=="[B"{print $3}' "$Q/histogram-excerpt.txt" | head -1)"
}

heap_reading() {   # $1 = RS pid, $2 = label, $3 = number of histograms (min Total is the reading, B3h control 5)
  local rp=$1 L=$2 n=${3:-1} best="" bestB="" all=""
  for k in $(seq 1 "$n"); do
    local r; r=$(hist "$rp" "$O/heap-$L-$k"); all="$all [$r]"
    local t=${r%% *} b=${r##* }
    if [ -z "$best" ] || [ "$t" -lt "$best" ]; then best=$t; bestB=$b; fi
    [ "$k" -lt "$n" ] && sleep 5
  done
  echo "HEAP $L epoch=$(date +%s.%3N) histTotal=$best bytesB=$bestB readings=$all" | tee -a "$O/heap.txt"
}

start_sampler() { ( exec python3 "$HN/jmxread.py" --loop 1 ) > "$1/samples.txt" 2>&1 & SAMPLER=$!; say "sampler pid $SAMPLER"; }
stop_sampler() { kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; say "sampler stopped"; }
mark() { echo "MARK $1 epoch=$(date +%s.%3N)" | tee -a "$O/marks.txt"; }

pe() {   # $1 = label, rest = PE args
  local L=$1; shift
  local t0=$(date +%s.%3N)
  run "$H/bin/hbase" pe --nomapred "$@" > "$O/pe-$L.out" 2>&1
  local rc=$? t1=$(date +%s.%3N)
  echo "PE $L rc=$rc args=[$*] start=$t0 end=$t1" | tee -a "$O/marks.txt"
  grep -hE 'Finished class|Exception' "$O/pe-$L.out" | grep -v DEBUG | tail -6
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  ls "$H/lib" | grep -c . ; ls "$H/lib" | grep -E 'hbase-mapreduce-2.6.7-tests.jar|caffeine'
  write_conf unset true
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -h /mydata | tail -1
}

storefiles() { find "$D/root/data/default/$1" -path '*/info0/*' -type f 2>/dev/null | xargs -r ls -la | awk '{s+=$5; n++; print $5, $9} END {print "TOTAL", n, s}'; }

trailer() {   # $1 = table; prints the HFile trailer lines (dataIndexCount, numDataIndexLevels, entryCount, sizes)
  local f; f=$(find "$D/root/data/default/$1" -path '*/info0/*' -type f | head -1)
  "$H/bin/hbase" hfile -m -f "file://$f" 2>/dev/null | grep -E 'dataIndexCount|numDataIndexLevels|entryCount|totalUncom|uncompressedDataIndexSize|loadOnOpenDataOffset|fileinfoOffset|compressionCodec' \
    | sed "s#^#$1 #"
}

load_table() {   # $1 = table, $2 = BLOCKSIZE
  local T=$1 t0
  mark "load-$T-start"; t0=$(date +%s)
  pe "load-$T" --table="$T" --rows=10000 --valueSize=100000 --blockSize="$2" --compress=NONE --blockEncoding=NONE \
     --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy sequentialWrite 1
  say "load $T took $(( $(date +%s)-t0 )) s"
  shell "flush '$T'" > "$O/flush-$T.out"; sleep 10
  say "store files $T after flush:"; storefiles "$T" | tail -1
  shell "major_compact '$T'" > "$O/major-compact-$T.out"
  t0=$(date +%s)
  while :; do
    sleep 15
    local st n; st=$(shell "compaction_state '$T'" | grep -oE '^(NONE|MINOR|MAJOR|MAJOR_AND_MINOR)' | tail -1)
    n=$(storefiles "$T" | awk '/^TOTAL/{print $2}')
    say "$T compaction_state=$st files=$n ($(( $(date +%s)-t0 )) s)"
    [ "$st" = NONE ] && [ "$n" = 1 ] && break
    [ $(( $(date +%s)-t0 )) -gt 1200 ] && { say "compaction not done after 1200 s"; break; }
  done
  mark "load-$T-end"
}

load() {
  export HBASE_LOG_DIR=$OUTB/load; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  rm -rf "$D" "$O"; mkdir -p "$D" "$O"
  write_conf unset true; cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
  start_all || { stop_all; return 1; }
  wait_regions 1 || { stop_all; return 1; }
  load_table TLFU 1048576
  load_table TLFU16 16777216
  load_table TLFU64 65536
  sleep 10
  for T in TLFU TLFU16 TLFU64; do storefiles "$T" | sed "s/^/$T /"; done | tee "$O/store-files.txt"
  shell "describe 'TLFU'
describe 'TLFU16'
describe 'TLFU64'" > "$O/describe.out"
  grep -E "BLOCKSIZE|SPLIT_POLICY|NAME =>" "$O/describe.out" | head -20
  jmx after-load | tee "$O/reading-after-load.txt"
  stop_all
  for T in TLFU TLFU16 TLFU64; do trailer "$T"; done | tee "$O/trailers.txt"
  for T in TLFU TLFU16 TLFU64; do storefiles "$T" | tail -1 | sed "s/^/after-stop $T /"; done | tee -a "$O/store-files.txt"
}

arm() {   # $1 = label, $2 = knob (bytes or unset), $3 = table
  local L=$1 K=$2 T=$3
  export HBASE_LOG_DIR=$OUTB/$L; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  [ -d "$D/root/data/default/$T" ] || { say "no loaded table $T"; return 1; }
  rm -rf "$O"; mkdir -p "$O"
  say "##### ARM $L knob=$K table=$T"
  write_conf "$K" false; cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
  storefiles "$T" | tail -1 | sed 's/^/before-start /' | tee "$O/store-files.txt"
  start_all || { stop_all; return 1; }
  wait_regions 5 || { stop_all; return 1; }
  local rp; rp=$(pidof_daemon regionserver)
  say "rs pid $rp cmdline:"; tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|UseG1|UseConc' | tr '\n' ' ' | tee "$O/rs-cmdline.txt"; echo
  grep -hE 'Allocating BlockCache' "$(rslog)" | head -2 | tee "$O/allocating.txt"
  curl -sL http://localhost:16030/rs-status | grep -oE 'TinyLfuBlockCache|LruBlockCache|LruAdaptiveBlockCache|CombinedBlockCache|BucketCache' | sort | uniq -c | tee "$O/rs-status-cache-class.txt"
  curl -s http://localhost:16030/conf | grep -oE '<name>hbase.tinylfu.max.block.size</name><value>[^<]*</value>' > "$O/rs-conf-knob.txt"
  echo "knob in /conf: [$(cat "$O/rs-conf-knob.txt")]"
  jmx start | tee "$O/reading-start.txt"
  start_sampler "$O"
  mark control-start
  pe ctl --table="$T" --rows=10000 --caching=10 --cacheBlocks=false scan 1
  mark control-end; say "idle 30 s"; sleep 30
  jmx S0 | tee "$O/reading-S0.txt"
  heap_reading "$rp" L0 1
  mark scan1-start
  pe scan1 --table="$T" --rows=10000 --caching=10 scan 1
  mark scan1-end; say "idle 30 s"; sleep 30
  jmx S1 | tee "$O/reading-S1.txt"
  heap_reading "$rp" L1 2
  mark scan2-start
  pe scan2 --table="$T" --rows=10000 --caching=10 scan 1
  mark scan2-end; say "idle 30 s"; sleep 30
  jmx S2 | tee "$O/reading-S2.txt"
  heap_reading "$rp" L2 1
  stop_sampler
  grep -hE 'Trying to cache too large a block' "$(rslog)" > "$O/rs-toolarge-lines.txt"
  { echo "tooLargeWarn=$(wc -l < "$O/rs-toolarge-lines.txt")"; echo "errorLines=$(grep -cE ' ERROR ' "$(rslog)")"; } | tee "$O/rs-total-counts.txt"
  head -3 "$O/rs-toolarge-lines.txt"
  stop_all
  storefiles "$T" | tail -1 | sed 's/^/after-stop /' | tee -a "$O/store-files.txt"
}

instcheck() {   # instrument check before the freeze (no table, no claim reading): knob 524288 on an empty instance
  export HBASE_LOG_DIR=$OUTB/instcheck; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  rm -rf "$D" "$O"; mkdir -p "$D" "$O"
  write_conf 524288 false
  start_all || { stop_all; return 1; }
  wait_regions 2 || { stop_all; return 1; }
  local rp; rp=$(pidof_daemon regionserver)
  tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|UseG1|UseConc' | tr '\n' ' ' | tee "$O/rs-cmdline.txt"; echo
  grep -hE 'Allocating BlockCache' "$(rslog)" | head -2 | tee "$O/allocating.txt"
  curl -sL http://localhost:16030/rs-status | grep -oE 'TinyLfuBlockCache|LruBlockCache|LruAdaptiveBlockCache|CombinedBlockCache|BucketCache' | sort | uniq -c | tee "$O/rs-status-cache-class.txt"
  curl -s http://localhost:16030/conf | grep -oE '<name>hbase.tinylfu.max.block.size</name><value>[^<]*</value>' | tee "$O/rs-conf-knob.txt"
  curl -s http://localhost:16030/conf | grep -oE '<property><name>hbase.tinylfu.max.block.size</name>.{0,200}' | head -2
  jmx I0 | tee "$O/reading-I0.txt"
  heap_reading "$rp" I0 2
  stop_all
  rm -rf "$D"
}

arms() {
  arm A 524288 TLFU &&
  arm B 1048576 TLFU &&
  arm C 4194304 TLFU &&
  arm D unset TLFU &&
  arm E unset TLFU16 &&
  arm SB 524288 TLFU64
}

case $MODE in
  precheck) precheck ;;
  instcheck) instcheck ;;
  load) load ;;
  arms) arms ;;
  all) load && arms ;;
  *) echo "unknown mode"; exit 2 ;;
esac
say "final java check:"; javas; ports_busy
echo "=== cluster-run.sh $MODE end $(ts)"
