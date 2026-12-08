#!/usr/bin/env bash
# Cluster tier (B3, as amended A4, A5) for hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2--autonomous,
# order 38 (adapted from the order-37 harness). Runs ON the node (pc75). Pseudo-distributed HBase 2.6.7 on the local FS
# (HBase-managed ZooKeeper, HMaster and HRegionServer in separate JVMs, started with hbase-daemon.sh because ssh to
# localhost fails on these nodes). RegionServer -Xms4g -Xmx4g G1 + Byteman agent (stall.btm -> o38.Hold, A4: replaces the
# filed jdb suspension), BucketCache ioengine file: (4096 MB, in the run folder), writer threads 3,
# hbase.server.allocator.pool.enabled=false, hfile.block.cache.size=0.2 (B3a as filed).
# Usage: cluster-run.sh precheck | instcheck | load | arms | all
#   precheck:  distribution copy, Hold jar, Byteman jar, stall.btm, conf; starts nothing.
#   instcheck: instrument check before the freeze (no claim reading): empty instance, Q=64, tiny table T0 (one row),
#              Byteman rule active (Hold first-call), flag -> HOLD begin, RAMQueueEntry count in a histogram, flag removed
#              -> HOLD end; stop; data removed.
#   load:      B3c (A5): PE sequentialWrite --rows=500000 --presplit=6 --valueSize=1000 4 clients (as filed), plus
#              DisabledRegionSplitPolicy; flush, major_compact until compaction_state NONE and 6 store files; HFile trailers;
#              stop.
#   arms:      Q16, Q64, Q1024, Q4096 (stalled) and CTL4096 (no stall), each a full restart (A5):
#              regions online; validity (cmdline, writerQLen line, /conf); warm-up read (discarded, flag absent);
#              idle 20 s; B0 (JMX) + H0 (histogram); [touch flag]; PE randomRead 16 x 100000 (as filed); histogram every
#              30 s while it runs (mid, as filed); idle 20 s; S_end + H_end (two histograms); [rm flag; 60 s; S_drain +
#              H_drain]; stop. JMX sampled every 1 s throughout.
set -uo pipefail
MODE=${1:?precheck|instcheck|load|arms|all}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS HBASE_CLASSPATH
R=/mydata/jingsong-s4-hbase/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2-run1
HN=$R/harness
C=$R/cluster; H=$C/hbase; CONF=$C/conf; D=$C/data; OUTB=$C/out
FLAG=$C/stall.flag
mkdir -p "$C" "$OUTB"
export HBASE_CONF_DIR=$CONF HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
JCMD=$JAVA_HOME/bin/jcmd
RQE='org.apache.hadoop.hbase.io.hfile.bucket.BucketCache$RAMQueueEntry'
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE start $(ts) host $(hostname -s)"
grep -q ' o38 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o38: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-200; }
ports_busy() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; }
pidof_daemon() { cat "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid" 2>/dev/null; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
rsout() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.out 2>/dev/null | head -1; }
jmx() { python3 "$HN/jmxread.py" "$1"; }
shell() { echo "$1" | "$H/bin/hbase" shell -n 2>&1; }

write_conf() {   # $1 = Q (hbase.bucketcache.writer.queuelength), $2 = compaction enabled (true|false)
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
  <property><name>hbase.bucketcache.ioengine</name><value>file:$D/bc/bucketcache.data</value></property>
  <property><name>hbase.bucketcache.size</name><value>4096</value></property>
  <property><name>hbase.bucketcache.writer.threads</name><value>3</value></property>
  <property><name>hbase.bucketcache.writer.queuelength</name><value>$1</value></property>
  <property><name>hbase.server.allocator.pool.enabled</name><value>false</value></property>
  <property><name>hfile.block.cache.size</name><value>0.2</value></property>
  <property><name>hbase.regionserver.region.split.policy</name><value>org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy</value></property>
  <property><name>hbase.regionserver.compaction.enabled</name><value>$2</value></property>
</configuration>
XML
  cat > "$CONF/hbase-env.sh" <<ENV
# stage-4 o38 (B3a as amended A4). HBASE_LOG_DIR and HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_HEAPSIZE=1G
export HBASE_MANAGES_ZK=true
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_CLASSPATH=$C/o38-hold.jar
export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:+UseG1GC -javaagent:$C/byteman/byteman.jar=script:$C/stall.btm -Xloggc:\${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
ENV
  say "conf: hbase.bucketcache.writer.queuelength=$1 compaction.enabled=$2"
}

start_all() {
  mkdir -p "$HBASE_LOG_DIR" "$HBASE_PID_DIR" "$D/bc"; rm -f "$D/bc/bucketcache.data"
  for d in zookeeper master regionserver; do run "$H/bin/hbase-daemon.sh" start $d; sleep 2; done
  local t0=$(date +%s)
  while :; do
    if grep -q 'Master has completed initialization' "$HBASE_LOG_DIR"/hbase-*-master-*.log 2>/dev/null \
       && [ "$(jmx probe | grep -c 'l2CacheCount=NA')" = 0 ]; then say "ready ($(( $(date +%s)-t0 )) s)"; break; fi
    [ $(( $(date +%s)-t0 )) -gt 300 ] && { say "NOT READY after 300 s"; return 1; }
    sleep 3
  done
  return 0
}

wait_regions() {   # $1 = minimum region count on the RS
  local t0=$(date +%s) n
  while :; do
    n=$(jmx regions | sed -n 's/.* regionCount=\([0-9]*\).*/\1/p')
    [ -n "$n" ] && [ "$n" -ge "$1" ] && { say "regions online: $n ($(( $(date +%s)-t0 )) s)"; break; }
    [ $(( $(date +%s)-t0 )) -gt 300 ] && { say "regions NOT online after 300 s: $n"; return 1; }
    sleep 3
  done
  sleep 10
}

stop_all() {
  local mp rp zp
  rm -f "$FLAG"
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

hist() {   # $1 = RS pid, $2 = label; GC.run twice, then GC.class_histogram (live, full GC)
  local rp=$1 L=$2 Q=$O/hist-$2
  mkdir -p "$Q"
  $JCMD "$rp" GC.run > /dev/null; sleep 1; $JCMD "$rp" GC.run > /dev/null; sleep 1
  $JCMD "$rp" GC.class_histogram > "$Q/histogram-full.txt" 2>&1
  grep -E 'bucket.BucketCache\$RAMQueueEntry$|io.hfile.HFileBlock$|io.hfile.ExclusiveMemHFileBlock$|io.hfile.SharedMemHFileBlock$|io.hfile.BlockCacheKey$|bucket.BucketEntry$| \[B$|^Total' \
    "$Q/histogram-full.txt" > "$Q/histogram-excerpt.txt"
  gzip -f "$Q/histogram-full.txt"
  local tot b r
  tot=$(awk '/^Total/{print $3}' "$Q/histogram-excerpt.txt")
  b=$(awk '$4=="[B"{print $3}' "$Q/histogram-excerpt.txt" | head -1)
  r=$(awk -v c="$RQE" '$4==c{print $2}' "$Q/histogram-excerpt.txt" | head -1)
  echo "HEAP $L epoch=$(date +%s.%3N) histTotal=$tot bytesB=$b rqe=${r:-0}" | tee -a "$O/heap.txt"
}

start_sampler() { ( exec python3 "$HN/jmxread.py" --loop 1 ) > "$1/samples.txt" 2>&1 & SAMPLER=$!; say "sampler pid $SAMPLER"; }
stop_sampler() { kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; say "sampler stopped"; }
mark() { echo "MARK $1 epoch=$(date +%s.%3N)" | tee -a "$O/marks.txt"; }

pe() {   # $1 = label, rest = PE args (foreground)
  local L=$1; shift
  local t0=$(date +%s.%3N)
  run "$H/bin/hbase" pe --nomapred "$@" > "$O/pe-$L.out" 2>&1
  local rc=$? t1=$(date +%s.%3N)
  echo "PE $L rc=$rc args=[$*] start=$t0 end=$t1" | tee -a "$O/marks.txt"
  grep -hE 'Finished class|Exception' "$O/pe-$L.out" | grep -v DEBUG | tail -10
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  ls "$H/lib" | grep -c . ; ls "$H/lib" | grep -E 'hbase-mapreduce-2.6.7-tests.jar'
  mkdir -p "$C/byteman" "$C/hold-classes"
  cp ~/.m2/repository/org/jboss/byteman/byteman/4.0.20/byteman-4.0.20.jar "$C/byteman/byteman.jar"
  md5sum ~/.m2/repository/org/jboss/byteman/byteman/4.0.20/byteman-4.0.20.jar "$C/byteman/byteman.jar"
  run "$JAVA_HOME/bin/javac" -source 8 -target 8 -d "$C/hold-classes" "$HN/Hold.java"
  run "$JAVA_HOME/bin/jar" cf "$C/o38-hold.jar" -C "$C/hold-classes" .
  "$JAVA_HOME/bin/jar" tf "$C/o38-hold.jar"
  sed "s#RUNDIR#$C#" "$HN/stall.btm.in" > "$C/stall.btm"; cat "$C/stall.btm"
  rm -f "$FLAG"
  write_conf 64 true
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -h /mydata | tail -1
}

storefiles() { find "$D/root/data/default/$1" -path '*/info0/*' -type f 2>/dev/null | xargs -r ls -la | awk '{s+=$5; n++; print $5, $9} END {print "TOTAL", n, s}'; }

trailers() {   # $1 = table; HFile trailer lines per store file
  local f
  for f in $(find "$D/root/data/default/$1" -path '*/info0/*' -type f); do
    "$H/bin/hbase" hfile -m -f "file://$f" 2>/dev/null | grep -E 'dataIndexCount|numDataIndexLevels|entryCount|totalUncom|uncompressedDataIndexSize|loadOnOpenDataOffset|compressionCodec' \
      | tr '\n' ' ' | sed "s#^#$(basename "$f") #"; echo
  done
}

instcheck() {   # instrument check before the freeze: no claim reading
  export HBASE_LOG_DIR=$OUTB/instcheck; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  rm -rf "$D" "$O"; mkdir -p "$D" "$O"; rm -f "$FLAG"
  write_conf 64 true
  start_all || { stop_all; return 1; }
  wait_regions 2 || { stop_all; return 1; }
  local rp; rp=$(pidof_daemon regionserver)
  tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|UseG1|UseConc|javaagent' | tr '\n' ' ' | tee "$O/rs-cmdline.txt"; echo
  grep -hE 'writerQLen=|Allocating BlockCache|BucketCache' "$(rslog)" | grep -E 'writerQLen|Allocating' | head -3 | tee "$O/rs-bucketcache-lines.txt"
  curl -s http://localhost:16030/conf | grep -oE '<name>hbase.bucketcache.writer.queuelength</name><value>[^<]*</value>' | tee "$O/rs-conf-knob.txt"
  shell "create 'T0', 'info0'
put 'T0', 'r1', 'info0:q', 'v1'
flush 'T0'" > "$O/shell-create.out"; sleep 5
  jmx I0 | tee "$O/reading-I0.txt"
  hist "$rp" I0
  touch "$FLAG"; say "flag present"
  shell "get 'T0', 'r1'" > "$O/shell-get.out"; grep -E 'value=v1' "$O/shell-get.out"
  sleep 15
  jmx I1 | tee "$O/reading-I1.txt"
  hist "$rp" I1
  rm -f "$FLAG"; say "flag removed"; sleep 15
  jmx I2 | tee "$O/reading-I2.txt"
  hist "$rp" I2
  grep -E '^O38 ' "$(rsout)" | tee "$O/rs-hold-lines.txt"
  stop_all
  rm -rf "$D"
}

load() {
  export HBASE_LOG_DIR=$OUTB/load; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  rm -rf "$D" "$O"; mkdir -p "$D" "$O"; rm -f "$FLAG"
  write_conf 64 true; cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
  start_all || { stop_all; return 1; }
  wait_regions 2 || { stop_all; return 1; }
  mark load-start
  pe load --rows=500000 --presplit=6 --valueSize=1000 --compress=NONE --blockEncoding=NONE \
     --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy sequentialWrite 4
  mark load-end
  shell "flush 'TestTable'" > "$O/flush.out"; sleep 15
  say "store files after flush:"; storefiles TestTable | tail -1
  shell "major_compact 'TestTable'" > "$O/major-compact.out"
  local t0=$(date +%s)
  while :; do
    sleep 20
    local st n; st=$(shell "compaction_state 'TestTable'" | grep -oE '^(NONE|MINOR|MAJOR|MAJOR_AND_MINOR)' | tail -1)
    n=$(storefiles TestTable | awk '/^TOTAL/{print $2}')
    say "compaction_state=$st files=$n ($(( $(date +%s)-t0 )) s)"
    [ "$st" = NONE ] && [ "$n" = 6 ] && break
    [ $(( $(date +%s)-t0 )) -gt 1500 ] && { say "compaction not done after 1500 s"; break; }
  done
  mark compact-end
  storefiles TestTable | tee "$O/store-files.txt"
  shell "describe 'TestTable'" > "$O/describe.out"; grep -E "BLOCKSIZE|SPLIT_POLICY|NAME =>" "$O/describe.out" | head -6
  jmx after-load | tee "$O/reading-after-load.txt"
  stop_all
  trailers TestTable | tee "$O/trailers.txt"
  storefiles TestTable | tail -1 | sed 's/^/after-stop /' | tee -a "$O/store-files.txt"
}

arm() {   # $1 = label, $2 = Q, $3 = stall (yes|no)
  local L=$1 Q=$2 S=$3
  export HBASE_LOG_DIR=$OUTB/$L; O=$HBASE_LOG_DIR
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  [ -d "$D/root/data/default/TestTable" ] || { say "no loaded table"; return 1; }
  rm -rf "$O"; mkdir -p "$O"; rm -f "$FLAG"
  say "##### ARM $L Q=$Q stall=$S"
  write_conf "$Q" false; cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
  storefiles TestTable | tail -1 | sed 's/^/before-start /' | tee "$O/store-files.txt"
  start_all || { stop_all; return 1; }
  wait_regions 8 || { stop_all; return 1; }
  local rp; rp=$(pidof_daemon regionserver)
  say "rs pid $rp cmdline:"; tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|UseG1|UseConc|javaagent' | tr '\n' ' ' | tee "$O/rs-cmdline.txt"; echo
  grep -hE 'writerQLen=|Allocating BlockCache' "$(rslog)" | head -3 | tee "$O/rs-bucketcache-lines.txt"
  curl -s http://localhost:16030/conf | grep -oE '<name>hbase.bucketcache.writer.queuelength</name><value>[^<]*</value>' > "$O/rs-conf-knob.txt"
  echo "knob in /conf: [$(cat "$O/rs-conf-knob.txt")]"
  jmx start | tee "$O/reading-start.txt"
  start_sampler "$O"
  mark warmup-start
  pe warmup --rows=2000 randomRead 1
  mark warmup-end; say "idle 20 s"; sleep 20
  jmx B0 | tee "$O/reading-B0.txt"
  hist "$rp" H0
  [ "$S" = yes ] && { touch "$FLAG"; mark flag-touched; }
  mark read-start
  local t0; t0=$(date +%s.%3N)
  ( exec "$H/bin/hbase" pe --nomapred --rows=100000 randomRead 16 ) > "$O/pe-read.out" 2>&1 &
  local PP=$!
  local k=0
  while kill -0 "$PP" 2>/dev/null; do
    sleep 30
    kill -0 "$PP" 2>/dev/null || break
    k=$((k+1)); hist "$rp" "mid$k"
  done
  wait "$PP"; local rc=$?
  local t1; t1=$(date +%s.%3N)
  echo "PE read rc=$rc args=[--rows=100000 randomRead 16] start=$t0 end=$t1" | tee -a "$O/marks.txt"
  grep -hE 'Finished class|Exception' "$O/pe-read.out" | grep -v DEBUG | tail -10
  mark read-end; say "idle 20 s"; sleep 20
  jmx S_end | tee "$O/reading-S_end.txt"
  hist "$rp" Hend1; sleep 5; hist "$rp" Hend2
  jmx S_end2 | tee "$O/reading-S_end2.txt"
  if [ "$S" = yes ]; then
    rm -f "$FLAG"; mark flag-removed; say "drain wait 60 s"; sleep 60
    jmx S_drain | tee "$O/reading-S_drain.txt"
    hist "$rp" Hdrain
  fi
  stop_sampler
  grep -E '^O38 ' "$(rsout)" > "$O/rs-hold-lines.txt"; wc -l < "$O/rs-hold-lines.txt"; head -8 "$O/rs-hold-lines.txt"
  { echo "errorLines=$(grep -cE ' ERROR ' "$(rslog)")"; echo "failedInsertDebug=$(grep -c 'Failed to insert block' "$(rslog)")"; } | tee "$O/rs-total-counts.txt"
  grep -E ' ERROR ' "$(rslog)" | head -5 | cut -c1-300 > "$O/rs-error-lines.txt"
  stop_all
  storefiles TestTable | tail -1 | sed 's/^/after-stop /' | tee -a "$O/store-files.txt"
}

arms() {
  arm Q16 16 yes &&
  arm Q64 64 yes &&
  arm Q1024 1024 yes &&
  arm Q4096 4096 yes &&
  arm CTL4096 4096 no
}

case $MODE in
  precheck) precheck ;;
  instcheck) instcheck ;;
  load) load ;;
  arms) arms ;;
  all) load && arms ;;
  *) echo "unknown mode"; exit 2 ;;
esac
rm -f "$FLAG"
say "final java check:"; javas; ports_busy
echo "=== cluster-run.sh $MODE end $(ts)"
