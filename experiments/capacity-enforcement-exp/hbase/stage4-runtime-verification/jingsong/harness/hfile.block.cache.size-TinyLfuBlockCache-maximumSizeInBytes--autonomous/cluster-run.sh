#!/usr/bin/env bash
# Cluster tier (B3, as amended A1, A3, A5) for hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous,
# order 32. Runs ON the node (pc99). Pseudo-distributed HBase 2.6.7 on the local FS (HBase-managed ZooKeeper, HMaster
# and HRegionServer in separate JVMs, started with hbase-daemon.sh because ssh to localhost fails on these nodes).
# RegionServer -Xms4g -Xmx4g G1 (B3a), hfile.block.cache.policy=TinyLFU, no L2, heap tuner off.
# Usage: cluster-run.sh precheck | load | arms | all
#   precheck: distribution copy, conf, port/JVM checks, hbase version; starts nothing.
#   load:     B3c steps 1-2 (f=0.40): PE sequentialWrite 4 clients x 1,000,000 rows x 1000 B (--presplit=4),
#             flush, major_compact to one HFile per region (A5), du, stop.
#   arms:     B3e step 4 for f = 0.1, 0.2, 0.4 (in this order). Each arm: restart all daemons (A5), regions online,
#             baseline scan with cacheBlocks=false (PE scan 4 x 1,000,000), idle 30 s, JMX b0 + heap L0, sampler,
#             cached scan (scan 4 x 1,000,000), randomRead 4 x 250,000, idle 30 s, JMX S1 + heap L1, idle 60 s,
#             JMX S2 + heap L2, sampler stop, stop.
#   all:      load then arms.
set -uo pipefail
MODE=${1:?precheck|load|arms|all}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS
R=/mydata/jingsong-s4-hbase/hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes-run1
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
grep -q ' o32 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o32: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-200; }
ports_busy() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; }
pidof_daemon() { cat "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid" 2>/dev/null; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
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
  <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.wal.provider</name><value>filesystem</value></property>
  <property><name>hfile.block.cache.policy</name><value>TinyLFU</value></property>
  <property><name>hfile.block.cache.size</name><value>$1</value></property>
  <property><name>hbase.regionserver.region.split.policy</name><value>org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy</value></property>
  <property><name>hbase.regionserver.compaction.enabled</name><value>$2</value></property>
</configuration>
XML
  cat > "$CONF/hbase-env.sh" <<ENV
# stage-4 o32 (B3a as amended A1/A5). HBASE_LOG_DIR and HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_HEAPSIZE=1G
export HBASE_MANAGES_ZK=true
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:+UseG1GC -Xloggc:\${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
ENV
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

heap_reading() {   # $1 = RS pid, $2 = label; GC twice, jstat (recorded), class histogram Total and [B row (A3)
  local rp=$1 L=$2 Q=$O/heap-$2
  mkdir -p "$Q"
  run $JCMD "$rp" GC.run > /dev/null; sleep 1; run $JCMD "$rp" GC.run > /dev/null; sleep 2
  $JSTAT -gc "$rp" > "$Q/jstat.txt" 2>&1
  local js; js=$(awk 'NR==2{printf "%.0f", ($3+$4+$6+$8)*1024}' "$Q/jstat.txt")
  $JCMD "$rp" GC.class_histogram > "$Q/histogram-full.txt" 2>&1
  local tot bb; tot=$(awk '/^Total/{print $3}' "$Q/histogram-full.txt")
  bb=$(awk '$4=="[B"{print $3}' "$Q/histogram-full.txt" | head -1)
  grep -E 'TinyLfuBlockCache$|io.hfile.LruBlockCache$|io.hfile.LruAdaptiveBlockCache$|CombinedBlockCache$|bucket.BucketCache$|io.hfile.HFileBlock$|io.hfile.SharedMemHFileBlock$|io.hfile.ExclusiveMemHFileBlock$|BlockCacheKey$|benmanes\.caffeine\.cache\.[A-Za-z]+$| \[B$|^Total' \
    "$Q/histogram-full.txt" > "$Q/histogram-excerpt.txt"
  echo "HEAP $L epoch=$(date +%s.%3N) histTotal=$tot bytesB=$bb jstatUsed=$js" | tee -a "$O/heap.txt"
  cat "$Q/histogram-excerpt.txt"
  gzip -f "$Q/histogram-full.txt"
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
  pe load --presplit=4 --rows=1000000 --valueSize=1000 sequentialWrite 4
  say "load took $(( $(date +%s)-t0 )) s"
  shell "flush 'TestTable'" > "$O/flush.out"; sleep 10
  say "store files after flush:"; storefiles | tee "$O/store-files-flush.txt" | tail -1
  shell "major_compact 'TestTable'" > "$O/major-compact.out"
  t0=$(date +%s)
  while :; do
    sleep 15
    local st n; st=$(shell "compaction_state 'TestTable'" | grep -oE '^(NONE|MINOR|MAJOR|MAJOR_AND_MINOR)' | tail -1)
    n=$(storefiles | awk '/^TOTAL/{print $2}')
    say "compaction_state=$st files=$n ($(( $(date +%s)-t0 )) s)"
    [ "$st" = NONE ] && [ "$n" = 4 ] && break
    [ $(( $(date +%s)-t0 )) -gt 1500 ] && { say "compaction not done after 1500 s"; break; }
  done
  sleep 10
  say "store files after major compaction:"; storefiles | tee "$O/store-files.txt" | tail -1
  du -sb "$D/root/data/default/TestTable" | tee "$O/du.txt"
  shell "list_regions 'TestTable'" > "$O/list-regions.out"
  mark load-end
  jmx after-load | tee "$O/reading-after-load.txt"
  stop_all
  say "store files after stop:"; storefiles | tail -1 | tee -a "$O/store-files.txt"
}

arm() {   # $1 = label, $2 = hfile.block.cache.size
  local L=$1
  export HBASE_LOG_DIR=$OUTB/$L; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  [ -d "$D/root/data/default/TestTable" ] || { say "no loaded table"; return 1; }
  rm -rf "$O"; mkdir -p "$O"
  say "##### ARM $L f=$2"
  write_conf "$2" false; cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
  storefiles | tail -1 | sed 's/^/before-start /' | tee "$O/store-files.txt"
  start_all || { stop_all; return 1; }
  wait_regions 6 || { stop_all; return 1; }
  local rp; rp=$(pidof_daemon regionserver)
  say "rs pid $rp cmdline:"; tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|UseG1|UseConc' | tr '\n' ' ' | tee "$O/rs-cmdline.txt"; echo
  grep -hE 'Allocating BlockCache' "$(rslog)" | head -2 | tee "$O/allocating.txt"
  curl -sL http://localhost:16030/rs-status | grep -oE 'TinyLfuBlockCache|LruBlockCache|LruAdaptiveBlockCache|CombinedBlockCache|BucketCache' | sort | uniq -c | tee "$O/rs-status-cache-class.txt"
  jmx start | tee "$O/reading-start.txt"
  start_sampler "$O"
  mark baseline-start
  pe base --rows=1000000 --cacheBlocks=false scan 4
  mark baseline-end; say "idle 30 s"; sleep 30
  jmx b0 | tee "$O/reading-b0.txt"
  heap_reading "$rp" L0
  mark cached-start
  pe scan --rows=1000000 scan 4
  mark scan-end
  jmx after-scan | tee "$O/reading-after-scan.txt"
  pe rr --rows=250000 randomRead 4
  mark cached-end; say "idle 30 s"; sleep 30
  jmx S1 | tee "$O/reading-S1.txt"
  heap_reading "$rp" L1
  say "idle 60 s"; sleep 60
  jmx S2 | tee "$O/reading-S2.txt"
  heap_reading "$rp" L2
  stop_sampler
  grep -hE 'TinyLfuBlockCache' "$(rslog)" | head -5 > "$O/rs-cache-class-lines.txt"
  grep -cE 'Trying to cache too large' "$(rslog)" | sed 's/^/tooLarge=/' > "$O/rs-total-counts.txt"
  grep -cE ' ERROR ' "$(rslog)" | sed 's/^/errorLines=/' >> "$O/rs-total-counts.txt"
  stop_all
  storefiles | tail -1 | sed 's/^/after-stop /' | tee -a "$O/store-files.txt"
}

arms() {
  arm F010 0.1 &&
  arm F020 0.2 &&
  arm F040 0.4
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
