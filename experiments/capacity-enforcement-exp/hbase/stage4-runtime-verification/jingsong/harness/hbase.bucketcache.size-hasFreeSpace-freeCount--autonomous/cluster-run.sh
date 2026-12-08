#!/usr/bin/env bash
# Cluster tier (B3, as amended A1, A4) for hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous, order 35.
# Runs ON the node (pc72). Pseudo-distributed HBase 2.6.7 on the local FS (HBase-managed ZooKeeper, HMaster and
# HRegionServer in separate JVMs, started with hbase-daemon.sh because ssh to localhost fails on these nodes).
# Ports per B3a: ZK 2191, master 16101/16111, RS 16121/16131. Every arm is a full restart of all three daemons.
# Usage: cluster-run.sh precheck | load | arms | all
#   precheck: distribution copy and conf; starts nothing.
#   load:     B3e steps 1-2: start (file engine, K=64), PE sequentialWrite 500,000 rows x 1000 B, --blockSize=61440,
#             flush, major_compact, wait for compaction_state NONE, record store files, stop.
#   arms:     B3e steps 3-7 in this fixed order: F64, F128, F256, F1024 (file engine; F1024 = positive control),
#             BASE (ioengine unset, HBASE_OFFHEAPSIZE=1G), O64, O128, O256 (offheap engine, HBASE_OFFHEAPSIZE=1G).
#             Each arm: start, region check (one-row shell scan), time-0 reading, 5-s sampler, three PE scan passes,
#             30 s idle, end reading, wait for the next BucketCache logStats line (bucket arms, <= 330 s), stop.
set -uo pipefail
MODE=${1:?precheck|load|arms|all}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS HBASE_OFFHEAPSIZE
R=/mydata/jingsong-s4-hbase/hbase.bucketcache.size-hasFreeSpace-freeCount-run1
HN=$R/harness
C=$R/cluster; H=$C/hbase; CONF=$C/conf; D=$C/data; BC=$C/bc; CF=$BC/bucketcache.data; OUTB=$C/out
mkdir -p "$C" "$OUTB"
export HBASE_CONF_DIR=$CONF HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
ROWS=500000
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE start $(ts) host $(hostname -s)"
grep -q ' o35 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o35: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-200; }
ports_busy() { ss -ltn | grep -E ':(2191|16101|16111|16121|16131)\b'; }
pidfile() { echo "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid"; }
pidof_daemon() { cat "$(pidfile "$1")" 2>/dev/null; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
rslines() { local f; f=$(rslog); [ -n "$f" ] && wc -l < "$f" || echo 0; }
reading() { python3 -I "$HN/sample.py" once "$1" "$2" "$(pidfile regionserver)"; }

write_conf() {   # $1 = file|offheap|none, $2 = K (MiB) or -
  mkdir -p "$CONF"
  cp -r "$H"/conf/* "$CONF/"
  local eng=""
  [ "$1" = file ] && eng="  <property><name>hbase.bucketcache.ioengine</name><value>file:$CF</value></property>
  <property><name>hbase.bucketcache.size</name><value>$2</value></property>"
  [ "$1" = offheap ] && eng="  <property><name>hbase.bucketcache.ioengine</name><value>offheap</value></property>
  <property><name>hbase.bucketcache.size</name><value>$2</value></property>"
  cat > "$CONF/hbase-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/hbase</value></property>
  <property><name>hbase.wal.dir</name><value>file://$D/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$C/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$C/zk</value></property>
  <property><name>hbase.zookeeper.property.clientPort</name><value>2191</value></property>
  <property><name>hbase.master.port</name><value>16101</value></property>
  <property><name>hbase.master.info.port</name><value>16111</value></property>
  <property><name>hbase.regionserver.port</name><value>16121</value></property>
  <property><name>hbase.regionserver.info.port</name><value>16131</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.wal.provider</name><value>filesystem</value></property>
  <property><name>hbase.regionserver.region.split.policy</name><value>org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy</value></property>
$eng
</configuration>
XML
  local off=""
  [ "$1" != file ] && off="export HBASE_OFFHEAPSIZE=1G"
  cat > "$CONF/hbase-env.sh" <<ENV
# stage-4 o35 (B3a as amended A1/A4). HBASE_LOG_DIR and HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_HEAPSIZE=2G
export HBASE_MANAGES_ZK=true
$off
ENV
  cat >> "$CONF/log4j2.properties" <<'L4J'

# stage-4 o35 (B3a, A4): per-class allocator statistics at logStats, and BucketCache freeSpace DEBUG lines
logger.o35.name = org.apache.hadoop.hbase.io.hfile.bucket.BucketAllocator
logger.o35.level = DEBUG
logger.o35b.name = org.apache.hadoop.hbase.io.hfile.bucket.BucketCache
logger.o35b.level = DEBUG
L4J
  say "conf: engine=$1 K=$2"
}

start_all() {
  mkdir -p "$HBASE_LOG_DIR" "$HBASE_PID_DIR"
  for d in zookeeper master regionserver; do run "$H/bin/hbase-daemon.sh" start $d; sleep 2; done
  local t0=$(date +%s)
  while :; do
    if grep -q 'Master has completed initialization' "$HBASE_LOG_DIR"/hbase-*-master-*.log 2>/dev/null \
       && reading probe - | grep -qv 'regionCount=NA'; then say "ready ($(( $(date +%s)-t0 )) s)"; break; fi
    [ $(( $(date +%s)-t0 )) -gt 300 ] && { say "NOT READY after 300 s"; return 1; }
    sleep 3
  done
  return 0
}

wait_regions() {   # $1 = minimum region count on the RS
  local t0=$(date +%s) n
  while :; do
    n=$(reading regions - | sed -n 's/.* regionCount=\([0-9]*\).*/\1/p')
    [ -n "$n" ] && [ "$n" -ge "$1" ] && { say "regions online: $n ($(( $(date +%s)-t0 )) s)"; break; }
    [ $(( $(date +%s)-t0 )) -gt 300 ] && { say "regions NOT online after 300 s: $n"; return 1; }
    sleep 3
  done
  sleep 5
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

mark() { echo "MARK $1 epoch=$(date +%s.%3N) rsline=$(rslines)" | tee -a "$O/marks.txt"; }

scan() {   # $1 = label
  local t0=$(date +%s.%3N)
  run "$H/bin/hbase" pe --nomapred --rows=$ROWS scan 1 > "$O/pe-$1.out" 2>&1
  local t1=$(date +%s.%3N)
  echo "SCAN $1 start=$t0 end=$t1" | tee -a "$O/marks.txt"
  grep -hE 'Finished class|Finished .* in [0-9]+ms|Exception' "$O/pe-$1.out" | grep -v DEBUG | tail -3
}

rs_extract() {   # $1 = from-line, $2 = to-line, $3 = output prefix
  local a=$1 b=$2 f; f=$(rslog)
  sed -n "$((a+1)),$((b))p" "$f" > "$3.tmp"
  echo "lines=$((b-a)) freeStartedFull=$(grep -c 'Free started because "Full!"' "$3.tmp") freeStartedUsed=$(grep -c 'Free started because "Used=' "$3.tmp") freeCompleted=$(grep -c 'Bucket cache free space completed; freed=' "$3.tmp") caching=$(grep -c 'Caching key=' "$3.tmp") queueFull=$(grep -c 'into the cache writers queue' "$3.tmp") logStats=$(grep -c 'failedBlockAdditions=' "$3.tmp")" > "$3-counts.txt"
  { grep 'Free started because' "$3.tmp" | head -2; echo '...'; grep 'Free started because' "$3.tmp" | tail -2; } > "$3-free-sample.txt"
  grep -E 'failedBlockAdditions=|Bucket allocator statistics|Free bytes=|Object size ' "$3.tmp" > "$3-logstats.txt"
  rm -f -- "$3.tmp"
  cat "$3-counts.txt"
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  ls "$H/lib" | grep -c . ; ls "$H/lib" | grep 'hbase-mapreduce-2.6.7-tests.jar'
  write_conf file 64
  cat "$CONF/hbase-site.xml" "$CONF/hbase-env.sh"; tail -7 "$CONF/log4j2.properties"
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -hT /mydata | tail -1
}

load() {
  export HBASE_LOG_DIR=$OUTB/load; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  rm -rf -- "${R:?}/cluster/data" "${R:?}/cluster/out/load" "${R:?}/cluster/zk" "${R:?}/cluster/tmp" "${R:?}/cluster/bc"
  mkdir -p "$D" "$O" "$BC"
  write_conf file 64; cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
  start_all || { stop_all; return 1; }
  wait_regions 2 || { stop_all; return 1; }
  mark load-start
  local t0=$(date +%s)
  run "$H/bin/hbase" pe --nomapred --rows=$ROWS --valueSize=1000 --blockSize=61440 sequentialWrite 1 > "$O/pe-load.out" 2>&1
  say "load took $(( $(date +%s)-t0 )) s"; grep -hE 'Finished|Exception' "$O/pe-load.out" | grep -v DEBUG | tail -3
  echo "flush 'TestTable'" | run "$H/bin/hbase" shell -n > "$O/flush.out" 2>&1
  sleep 10
  echo "major_compact 'TestTable'" | run "$H/bin/hbase" shell -n > "$O/major.out" 2>&1
  local t1=$(date +%s) st
  while :; do
    sleep 15
    st=$(echo "compaction_state 'TestTable'" | "$H/bin/hbase" shell -n 2>/dev/null | grep -E '^(NONE|MINOR|MAJOR|MAJOR_AND_MINOR)$' | tail -1)
    say "compaction_state=$st"
    [ "$st" = NONE ] && break
    [ $(( $(date +%s)-t1 )) -gt 900 ] && { say "compaction not done after 900 s"; break; }
  done
  sleep 15
  say "store files:"; find "$D/hbase/data/default/TestTable" -path '*/info0/*' -type f | xargs -r ls -la | awk '{s+=$5; n++; print $5, $9} END {print "TOTAL", n, s}' | tee "$O/store-files.txt" | tail -3
  du -sb "$D/hbase/data/default/TestTable" | tee "$O/table-du.txt"
  mark load-end
  reading after-load "$CF" | tee "$O/reading-after-load.txt"
  stop_all
}

arm() {   # $1 = label, $2 = file|offheap|none, $3 = K (MiB) or -
  local L=$1
  export HBASE_LOG_DIR=$OUTB/$L; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  [ -d "$D/hbase/data/default/TestTable" ] || { say "no loaded table"; return 1; }
  rm -rf -- "${R:?}/cluster/out/${L:?}" "${R:?}/cluster/bc"
  mkdir -p "$O" "$BC"
  say "##### ARM $L engine=$2 K=$3"
  write_conf "$2" "$3"; cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
  local cf="$CF"; [ "$2" = file ] || cf=-
  start_all || { stop_all; return 1; }
  wait_regions 3 || { stop_all; return 1; }
  local rp; rp=$(pidof_daemon regionserver)
  say "rs pid $rp cmdline:"; tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|MaxDirect|UseG1|UseConc' | tr '\n' ' '; echo
  echo "scan 'TestTable', {LIMIT=>1}" | run "$H/bin/hbase" shell -n > "$O/shell-scan1.out" 2>&1
  grep -E 'row\(s\)|ERROR' "$O/shell-scan1.out" | tail -2
  sleep 3
  grep -hE 'Cache totalSize=|Allocating cache|Allocating buffers|Started bucket cache|Instantiating BucketCache' "$(rslog)" | tee "$O/cache-init-lines.txt"
  [ "$cf" != - ] && stat -c 'STAT %b %B %s %n' "$CF" | tee "$O/stat-t0.txt"
  reading t0 "$cf" | tee "$O/reading-t0.txt"
  ( exec python3 -I "$HN/sample.py" loop 5 "$cf" "$(pidfile regionserver)" ) > "$O/samples.tsv" 2>&1 &
  local SAMPLER=$!; say "sampler pid $SAMPLER"
  local m0; m0=$(rslines); mark p1-start
  scan p1; mark p1-end; local m1; m1=$(rslines); rs_extract "$m0" "$m1" "$O/rs-p1"
  scan p2; mark p2-end; local m2; m2=$(rslines); rs_extract "$m1" "$m2" "$O/rs-p2"
  scan p3; mark p3-end; local m3; m3=$(rslines); rs_extract "$m2" "$m3" "$O/rs-p3"
  say "idle 30 s"; sleep 30
  [ "$cf" != - ] && stat -c 'STAT %b %B %s %n' "$CF" | tee "$O/stat-end.txt"
  reading end "$cf" | tee "$O/reading-end.txt"
  if [ "$2" != none ]; then
    local t0=$(date +%s)
    while ! tail -n +"$((m3+1))" "$(rslog)" | grep -q 'failedBlockAdditions='; do
      [ $(( $(date +%s)-t0 )) -gt 330 ] && { say "no logStats line within 330 s"; break; }
      sleep 5
    done
    sleep 3
    say "logStats wait $(( $(date +%s)-t0 )) s"
  fi
  mark logstats; local m4; m4=$(rslines); rs_extract "$m3" "$m4" "$O/rs-post"
  rs_extract 0 "$m4" "$O/rs-all"
  [ "$cf" != - ] && stat -c 'STAT %b %B %s %n' "$CF" | tee "$O/stat-final.txt"
  reading final "$cf" | tee "$O/reading-final.txt"
  kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; say "sampler stopped"
  stop_all
}

arms() {
  arm F64 file 64 &&
  arm F128 file 128 &&
  arm F256 file 256 &&
  arm F1024 file 1024 &&
  arm BASE none - &&
  arm O64 offheap 64 &&
  arm O128 offheap 128 &&
  arm O256 offheap 256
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
