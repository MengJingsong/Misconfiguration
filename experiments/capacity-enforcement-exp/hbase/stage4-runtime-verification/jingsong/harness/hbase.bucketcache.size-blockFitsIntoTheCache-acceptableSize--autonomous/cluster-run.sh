#!/usr/bin/env bash
# Cluster tier (B3, as amended A4-A5) for hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous, order 40.
# Runs ON the node (pc99). Pseudo-distributed HBase 2.6.7 on the local FS (HBase-managed ZooKeeper, HMaster and
# HRegionServer in separate JVMs, started with hbase-daemon.sh: ssh to localhost fails on these nodes).
# Ports: ZK 2191, master 16101/16111, RS 16121/16131. Every arm is a full restart of all three daemons (cold cache:
# the non-persistent FileIOEngine deletes and recreates the cache file at RS start).
# Usage: cluster-run.sh precheck | load | arms | all
#   precheck: distribution copy, conf, sparse-file check; starts nothing.
#   load:     B3c steps 1-3: PE sequentialWrite 1,500,000 x 1000 B, flush, major_compact, wait for NONE and one HFile,
#             count DATA blocks with `hbase hfile -h`, alter PREFETCH_BLOCKS_ON_OPEN => true, stop.
#   arms:     R1, R2, R3, C1, then (at the end of C1) alter IN_MEMORY => true, then C2. Each arm: start, 1-s sampler
#             from RS start, wait for the stop condition (WARN + 60 s, or inserted stable 60 s; max 20 min),
#             final readings, stop.
set -uo pipefail
MODE=${1:?precheck|load|arms|all}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS HBASE_OFFHEAPSIZE
R=/mydata/jingsong-s4-hbase/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize-run1
HN=$R/harness
C=$R/cluster; H=$C/hbase; CONF=$C/conf; D=$C/data; BC=$C/bc; CF=$BC/bucket.cache; OUTB=$C/out
mkdir -p "$C" "$OUTB"
export HBASE_CONF_DIR=$CONF HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
ROWS=1500000
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE start $(ts) host $(hostname -s)"
grep -q ' o40 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o40: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-200; }
ports_busy() { ss -ltn | grep -E ':(2191|16101|16111|16121|16131)\b'; }
pidfile() { echo "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid"; }
pidof_daemon() { cat "$(pidfile "$1")" 2>/dev/null; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
reading() { python3 -I "$HN/sample.py" once "$1" "$2" "$(pidfile regionserver)"; }
jget() { reading probe - | tr ' ' '\n' | sed -n "s/^$1=//p"; }

write_conf() {   # $1 = K (MiB), $2 = acceptfactor, $3 = minfactor
  mkdir -p "$CONF"
  cp -r "$H"/conf/* "$CONF/"
  cat > "$CONF/hbase-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/hbase</value></property>
  <property><name>hbase.wal.dir</name><value>file://$D/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$C/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$C/zk</value></property>
  <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
  <property><name>hbase.zookeeper.property.clientPort</name><value>2191</value></property>
  <property><name>hbase.master.port</name><value>16101</value></property>
  <property><name>hbase.master.info.port</name><value>16111</value></property>
  <property><name>hbase.regionserver.port</name><value>16121</value></property>
  <property><name>hbase.regionserver.info.port</name><value>16131</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.wal.provider</name><value>filesystem</value></property>
  <property><name>hbase.regionserver.region.split.policy</name><value>org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy</value></property>
  <property><name>hbase.bucketcache.ioengine</name><value>file:$CF</value></property>
  <property><name>hbase.bucketcache.bucket.sizes</name><value>73728</value></property>
  <property><name>hbase.bucketcache.queue.addition.waittime</name><value>5000</value></property>
  <property><name>hbase.bucketcache.size</name><value>$1</value></property>
  <property><name>hbase.bucketcache.acceptfactor</name><value>$2</value></property>
  <property><name>hbase.bucketcache.minfactor</name><value>$3</value></property>
</configuration>
XML
  cat > "$CONF/hbase-env.sh" <<ENV
# stage-4 o40 (B3a as amended A4). HBASE_LOG_DIR and HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_HEAPSIZE=2G
export HBASE_MANAGES_ZK=true
ENV
  say "conf: K=$1 acceptfactor=$2 minfactor=$3"
}

start_all() {
  mkdir -p "$HBASE_LOG_DIR" "$HBASE_PID_DIR"
  for d in zookeeper master regionserver; do run "$H/bin/hbase-daemon.sh" start $d; sleep 2; done
}

wait_ready() {   # $1 = minimum region count on the RS
  local t0=$(date +%s) n
  while :; do
    if grep -q 'Master has completed initialization' "$HBASE_LOG_DIR"/hbase-*-master-*.log 2>/dev/null; then
      n=$(jget regionCount)
      [ -n "$n" ] && [ "$n" != NA ] && [ "$n" -ge "$1" ] && { say "ready, regions online: $n ($(( $(date +%s)-t0 )) s)"; return 0; }
    fi
    [ $(( $(date +%s)-t0 )) -gt 300 ] && { say "NOT READY after 300 s (regions=$n)"; return 1; }
    sleep 2
  done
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

shell() { echo "$1" | "$H/bin/hbase" shell -n 2>&1; }

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  ls "$H/lib" | grep -c . ; ls "$H/lib" | grep 'hbase-mapreduce-2.6.7-tests.jar'
  write_conf 512 0.95 0.85
  cat "$CONF/hbase-site.xml" "$CONF/hbase-env.sh"
  say "sparse check (B3a):"; mkdir -p "$C/sparse"; truncate -s 1G "$C/sparse/t"; du -B1 "$C/sparse/t"; stat -c 'STAT %b %B %s' "$C/sparse/t"; rm -rf -- "$C/sparse"
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -hT /mydata | tail -1
}

load() {
  export HBASE_LOG_DIR=$OUTB/load; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  rm -rf -- "${R:?}/cluster/data" "${R:?}/cluster/out/load" "${R:?}/cluster/zk" "${R:?}/cluster/tmp" "${R:?}/cluster/bc"
  mkdir -p "$D" "$O" "$BC"
  write_conf 512 0.95 0.85; cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
  start_all; wait_ready 2 || { stop_all; return 1; }
  local t0=$(date +%s)
  run "$H/bin/hbase" pe --nomapred --rows=$ROWS --valueSize=1000 sequentialWrite 1 > "$O/pe-load.out" 2>&1
  say "load took $(( $(date +%s)-t0 )) s"; grep -hE 'Finished|Exception' "$O/pe-load.out" | grep -v DEBUG | tail -3
  shell "describe 'TestTable'" > "$O/describe-before.out"; grep -E "NAME =>" "$O/describe-before.out" | head -3
  shell "flush 'TestTable'" > "$O/flush.out"; sleep 10
  shell "major_compact 'TestTable'" > "$O/major.out"
  local t1=$(date +%s) st n
  while :; do
    sleep 15
    st=$(shell "compaction_state 'TestTable'" | grep -E '^(NONE|MINOR|MAJOR|MAJOR_AND_MINOR)$' | tail -1)
    say "compaction_state=$st"
    [ "$st" = NONE ] && break
    [ $(( $(date +%s)-t1 )) -gt 1200 ] && { say "compaction not done after 1200 s"; break; }
  done
  t1=$(date +%s)
  while :; do   # the discharger chore removes the compacted-away files after ~2 min
    n=$(find "$D/hbase/data/default/TestTable" -path '*/info0/*' -type f | wc -l)
    say "info0 store files: $n"
    [ "$n" -eq 1 ] && break
    [ $(( $(date +%s)-t1 )) -gt 600 ] && { say "store files still $n after 600 s"; break; }
    sleep 15
  done
  find "$D/hbase/data/default/TestTable" -path '*/info0/*' -type f | xargs -r ls -la | awk '{s+=$5; n++; print $5, $9} END {print "TOTAL", n, s}' | tee "$O/store-files.txt"
  find "$D/hbase/data/default/TestTable" -maxdepth 1 -mindepth 1 -type d | grep -v '\.tabledesc\|\.tmp' | tee "$O/regions.txt"
  local HF; HF=$(find "$D/hbase/data/default/TestTable" -path '*/info0/*' -type f | head -1)
  run "$H/bin/hbase" hfile -m -f "file://$HF" > "$O/hfile-meta.out" 2>&1
  run "$H/bin/hbase" hfile -h -f "file://$HF" > "$O/hfile-headers.out" 2>&1
  grep -o 'blockType=[A-Z_]*, fileOffset=[0-9]*, headerSize=[0-9]*, onDiskSizeWithoutHeader=[0-9]*' "$O/hfile-headers.out" \
    | sed 's/blockType=//; s/ fileOffset=//; s/ headerSize=//; s/ onDiskSizeWithoutHeader=//' | tr ',' '\t' > "$O/hfile-blocks.tsv"
  awk -F'\t' '{n[$1]++} END {for (t in n) print "BLOCKS", t, n[t]}' "$O/hfile-blocks.tsv" | tee "$O/hfile-block-counts.txt"
  gzip -f "$O/hfile-headers.out"
  shell "alter 'TestTable', {NAME => 'info0', PREFETCH_BLOCKS_ON_OPEN => 'true'}" > "$O/alter-prefetch.out"
  shell "describe 'TestTable'" > "$O/describe-after.out"; grep -E "NAME =>" "$O/describe-after.out" | head -3
  sleep 20
  stop_all
}

arm() {   # $1 = label, $2 = K, $3 = acceptfactor, $4 = minfactor
  local L=$1
  export HBASE_LOG_DIR=$OUTB/$L; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  [ -d "$D/hbase/data/default/TestTable" ] || { say "no loaded table"; return 1; }
  rm -rf -- "${R:?}/cluster/out/${L:?}" "${R:?}/cluster/bc"
  mkdir -p "$O" "$BC"
  say "##### ARM $L K=$2 acceptfactor=$3 minfactor=$4"
  write_conf "$2" "$3" "$4"; cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
  start_all
  ( exec python3 -I "$HN/sample.py" loop 1 "$CF" "$(pidfile regionserver)" ) > "$O/samples.tsv" 2>&1 &
  local SAMPLER=$!; say "sampler pid $SAMPLER"
  wait_ready 3 || { kill "$SAMPLER"; wait "$SAMPLER" 2>/dev/null; stop_all; return 1; }
  local rp; rp=$(pidof_daemon regionserver)
  say "rs pid $rp flags:"; tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|UseG1|UseConc|UseParallel' | tr '\n' ' '; echo
  # stop condition (B3d as amended): WARN seen and 60 s since, or inserted (l2CacheCount + l2CacheEvictionCount)
  # unchanged for 60 s with at least 100 blocks inserted; at most 20 min after the RS was ready
  local t0=$(date +%s) tw=0 last=-1 since=$(date +%s) c e ins w
  while :; do
    sleep 5
    w=$(grep -c 'Interrupting prefetch for file' "$(rslog)" 2>/dev/null)
    [ "$w" -gt 0 ] && [ "$tw" -eq 0 ] && { tw=$(date +%s); say "WARN seen ($w)"; }
    c=$(jget l2CacheCount); e=$(jget l2CacheEvictionCount)
    if [ -n "$c" ] && [ "$c" != NA ] && [ -n "$e" ] && [ "$e" != NA ]; then ins=$((c+e)); else ins=-1; fi
    [ "$ins" != "$last" ] && { last=$ins; since=$(date +%s); say "inserted=$ins (count=$c evicted=$e) warn=$w"; }
    [ "$tw" -gt 0 ] && [ $(( $(date +%s)-tw )) -ge 60 ] && { say "stop: 60 s after WARN"; break; }
    [ "$ins" -ge 100 ] && [ $(( $(date +%s)-since )) -ge 60 ] && { say "stop: inserted stable 60 s"; break; }
    [ $(( $(date +%s)-t0 )) -gt 1200 ] && { say "stop: 20 min limit"; break; }
  done
  sleep 11   # one more JMX refresh
  stat -c 'STAT %b %B %s %n' "$CF" | tee "$O/stat-final.txt"
  reading final "$CF" | tee "$O/reading-final.txt"
  python3 -I "$HN/sample.py" bean > "$O/rs-server-bean.json"
  local f; f=$(rslog)
  grep -hE 'Cache totalSize=|Allocating cache|Started bucket cache|Instantiating BucketCache|BucketCache\b.*(acceptableFactor|acceptfactor)' "$f" | tee "$O/cache-init-lines.txt"
  grep -h 'Interrupting prefetch for file' "$f" > "$O/warn-interrupting.txt"; say "WARN lines: $(wc -l < "$O/warn-interrupting.txt")"; cut -c1-400 "$O/warn-interrupting.txt"
  grep -hE 'Prefetch |prefetch' "$f" | grep -v 'Interrupting prefetch' | grep -E 'WARN|ERROR' | head -20 > "$O/rs-prefetch-other.txt"
  grep -hE 'failedBlockAdditions=|Failed allocation|Most recent failed allocation|WriterThread encountered error|Failed writing to bucket cache' "$f" > "$O/rs-bucketcache-warn.txt"
  grep -hcE ' ERROR ' "$f" | sed 's/^/RS ERROR lines: /'
  grep -h 'TestTable' "$f" | grep -E 'Opened|Open ' | head -5 > "$O/rs-region-open.txt"
  kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; say "sampler stopped"
  if [ "$L" = C1 ]; then
    shell "alter 'TestTable', {NAME => 'info0', IN_MEMORY => 'true'}" > "$O/alter-inmemory.out"
    shell "describe 'TestTable'" > "$O/describe-after-alter.out"; grep -E "NAME =>" "$O/describe-after-alter.out" | head -3
    sleep 10
  fi
  stop_all
}

arms() {
  arm R1 512 0.95 0.85 &&
  arm R2 1024 0.95 0.85 &&
  arm R3 1024 0.50 0.45 &&
  arm C1 2048 0.95 0.85 &&
  arm C2 512 0.95 0.85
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
