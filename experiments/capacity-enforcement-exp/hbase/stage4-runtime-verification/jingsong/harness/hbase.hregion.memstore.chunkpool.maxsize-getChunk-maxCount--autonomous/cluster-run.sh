#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A9, 2026-12-09), order 66, hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount--autonomous.
# Runs ON the node (pc82). Usage: cluster-run.sh <phase> <arm-label> <P> [rounds]
#   phase = instcheck | main (output under $R/cluster/<phase>/<arm-label>/); rounds default 2
# One boot per P, from empty data dirs: STANDALONE (one HMaster JVM with the in-process RegionServer and ZooKeeper,
# as filed), started with hbase-daemon.sh start master (= start-hbase.sh in standalone mode), local filesystem,
# ports 21891/16100/16110/16120/16130. JVM: HBASE_HEAPSIZE=2g (-Xmx2g), HBASE_OPTS=-XX:+UseParallelGC (set, so
# bin/hbase adds no CMS) + GC log.
# Steps: conf -> start -> wait 'Master has completed initialization' -> pool line -> create t (120 regions) + region
# list -> warm-up (12 puts, flush) -> attach warm-up (jvm.py direct) -> live-heap B -> round r: put.rb (1200 puts)
# -> live-heap L<r> -> flush t -> wait for 120 more 'Finished flush' lines -> live-heap F<r> -> (P>0) wait for the
# next 'data stats' line -> stop -> leftovers -> extract.
# Every step writes 'MARK <name> <epoch> <log line count>' to marks.txt (the analyzer slices the log by it).
set -uo pipefail
PHASE=${1:?phase}; ARM=${2:?arm}; P=${3:?P}; ROUNDS=${4:-2}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount-run1
H=$R/harness; HB=$R/hbase; LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
A=$R/cluster/$PHASE/$ARM
[ -e "$A" ] && { echo "$A exists"; exit 2; }
mkdir -p "$A"/{conf,logs,pids,tmp,zk}
exec > >(tee -a "$A/cluster-run.log") 2>&1
echo "=== cluster-run.sh $PHASE $ARM P=$P rounds=$ROUNDS start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o66 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o66"; exit 3; }
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
J=$(ps -eo user,comm | awk -v u="$USER" '$1==u && $2=="java"'); if [ -n "$J" ]; then echo "java of $USER running before start"; ps -u "$USER" -o pid,cmd; exit 3; fi
[ -x "$HB/bin/hbase" ] || { cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$HB" || exit 3; }
cp "$HB"/conf/* "$A/conf/"
cat > "$A/conf/hbase-site.xml" <<XML
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>false</value></property>
  <property><name>hbase.rootdir</name><value>file://$A/data/hbase</value></property>
  <property><name>hbase.tmp.dir</name><value>$A/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$A/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.zookeeper.property.clientPort</name><value>21891</value></property>
  <property><name>hbase.master.port</name><value>16100</value></property>
  <property><name>hbase.master.info.port</name><value>16110</value></property>
  <property><name>hbase.regionserver.port</name><value>16120</value></property>
  <property><name>hbase.regionserver.info.port</name><value>16130</value></property>
  <!-- as filed (B3a) -->
  <property><name>hbase.regionserver.optionalcacheflushinterval</name><value>0</value></property>
  <property><name>hbase.hregion.memstore.chunkpool.initialsize</name><value>0.0</value></property>
  <!-- the knob -->
  <property><name>hbase.hregion.memstore.chunkpool.maxsize</name><value>$P</value></property>
  <!-- A5: held out of the readings (no minor compaction after a region's third flush) -->
  <property><name>hbase.hstore.compactionThreshold</name><value>100</value></property>
</configuration>
XML
cat >> "$A/conf/log4j2.properties" <<L4J

# order 66 (B3a as filed + A5): pool statistics (DEBUG, every 300 s) and the pool-full branch (TRACE, ChunkCreator.java:194-196)
logger.chunkcreator.name = org.apache.hadoop.hbase.regionserver.ChunkCreator
logger.chunkcreator.level = TRACE
L4J
export HBASE_CONF_DIR=$A/conf HBASE_LOG_DIR=$A/logs HBASE_PID_DIR=$A/pids HBASE_HEAPSIZE=2g
export HBASE_OPTS="-XX:+UseParallelGC -Xloggc:$A/logs/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
echo "HBASE_OPTS=$HBASE_OPTS"; echo "HBASE_HEAPSIZE=$HBASE_HEAPSIZE"
grep -E 'distributed|chunkpool|flushinterval|compactionThreshold' "$A/conf/hbase-site.xml"
ss -ltn | grep -E ':(21891|16100|16110|16120|16130)\b' && { echo "port busy"; exit 3; }
"$HB/bin/hbase-daemon.sh" --config "$A/conf" start master
for i in $(seq 1 60); do ls "$A"/logs/hbase-*-master-*.log >/dev/null 2>&1 && break; sleep 1; done
ML=$(ls "$A"/logs/hbase-*-master-*.log)
mark() { echo "MARK $1 $(date +%s.%N) $(wc -l < "$ML")" | tee -a "$A/marks.txt"; }
python3 "$LIB/jvm.py" wait-log "$ML" 'Master has completed initialization' --timeout 240 || { echo "master not ready"; }
MPID=$(cat "$A"/pids/hbase-*-master.pid)
WPID=$(ps -o ppid= -p "$MPID" | tr -d ' ')
echo "pid master(standalone)=$MPID wrapper(hbase-daemon.sh)=$WPID"
ps -o args= -p "$MPID" | tr ' ' '\n' | grep -E '^-Xm|UseParallel|UseConcMark|UseG1' | sort -u
mark started
grep -E 'Allocating (data|index) MemStoreChunkPool|poolSizePercentage is less than 0' "$ML" | tee "$A/pool-lines.txt"
python3 "$LIB/jvm.py" jmx "$MPID" java.lang:type=Memory HeapMemoryUsage > "$A/heap-mxbean.json" 2>&1; tr -d '\n ' < "$A/heap-mxbean.json"; echo
SH() { "$HB/bin/hbase" --config "$A/conf" shell -n "$1" > "$A/shell-$2.out" 2>&1; local rc=$?; echo "--- shell $2 rc=$rc epoch $(date +%s.%N)"; grep -E 'DONE|COUNT|ERROR' "$A/shell-$2.out" | head -5; }
FLUSH() { local before; before=$(grep -c 'Finished flush of' "$ML"); mark "flushstart-$1"; echo "--- flush $1 start, finished-flush lines $before"
          SH "$H/flush.rb" "flush-$1"
          for i in $(seq 1 180); do [ "$(grep -c 'Finished flush of' "$ML")" -ge $((before + $2)) ] && break; sleep 1; done
          echo "--- flush $1 end epoch $(date +%s.%N) finished-flush lines $(grep -c 'Finished flush of' "$ML") (want >= $((before + $2)))"; }
HEAP() { echo "--- live-heap $1 epoch $(date +%s.%N)"; python3 "$LIB/jvm.py" live-heap "$MPID" --classes org.apache.hadoop.hbase.regionserver.OnheapChunk > "$A/heap-$1.json"; tr -d '\n ' < "$A/heap-$1.json" | cut -c1-400; echo; mark "heap-$1"; }
STATS() { local before; before=$(grep -c 'data stats (chunk size' "$ML"); echo "--- wait data stats line (now $before) epoch $(date +%s.%N)"
          for i in $(seq 1 340); do [ "$(grep -c 'data stats (chunk size' "$ML")" -gt "$before" ] && break; sleep 1; done
          grep 'data stats (chunk size' "$ML" | tail -1; mark "stats-$1"; }
SH "$H/create.rb" create; mark created
grep '^REGION ' "$A/shell-create.out" > "$A/t-regions.txt"; echo "t regions listed: $(wc -l < "$A/t-regions.txt")"
SH "$H/warm.rb" warm; mark warm-put
FLUSH warm 12; mark warm-flush
python3 "$LIB/jvm.py" direct "$MPID" > "$A/attach-warmup.json" 2>&1; echo "attach warm-up rc=$?"
sleep 5
HEAP B
for r in $(seq 1 "$ROUNDS"); do
  SH "$H/put.rb" "put-r$r"; mark "put-r$r"
  HEAP "L$r"
  FLUSH "r$r" 120; mark "flush-r$r"
  sleep 3
  HEAP "F$r"
  if [ "$P" != "0.0" ]; then STATS "r$r"; fi
done
echo "--- stop epoch $(date +%s.%N)"
"$HB/bin/hbase" --config "$A/conf" master stop --shutDownCluster > "$A/stop-master.out" 2>&1; echo "master stop rc=$?"
python3 "$LIB/jvm.py" wait-exit "$MPID" --timeout 180
kill -0 "$MPID" 2>/dev/null && { echo "kill leftover $MPID"; kill "$MPID"; sleep 10; kill -0 "$MPID" 2>/dev/null && kill -9 "$MPID"; }
python3 "$LIB/jvm.py" wait-exit "$WPID" --timeout 60
python3 "$LIB/jvm.py" leftovers --ports 21891,16100,16110,16120,16130 --ignore "cluster-run.sh|chain.sh|tee -a|until grep|sleep 10" > "$A/leftovers.json" 2>&1; echo "leftovers rc=$? (0 = clean apart from this script)"
grep -E 'Allocating (data|index) MemStoreChunkPool|poolSizePercentage is less than 0|stats \(chunk size|max count for chunks' "$ML" > "$A/pool-stats-lines.txt"
grep -E 'Finished flush of|compaction requested=true' "$ML" > "$A/flush-lines.txt"
echo "pool-full TRACE lines: $(grep -c 'The chunk pool is full. Reached maxCount=' "$ML")"
cp "$ML" "$A/master.log.copy"
echo "=== cluster-run.sh $PHASE $ARM end $(date '+%F %T %Z') epoch $(date +%s)"
