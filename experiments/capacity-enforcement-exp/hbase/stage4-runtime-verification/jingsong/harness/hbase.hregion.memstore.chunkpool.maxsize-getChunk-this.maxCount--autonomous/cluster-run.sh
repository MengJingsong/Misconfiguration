#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A9, 2026-12-08), order 65, hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount--autonomous.
# Runs ON the node (pc72). Usage: cluster-run.sh <phase> <arm-label> <P> <rows>
#   phase = instcheck | main (output under $R/cluster/<phase>/<arm-label>/)
# One boot per P, from empty data dirs: pseudo-distributed (ZooKeeper, HMaster, HRegionServer as separate JVMs,
# started with hbase-daemon.sh), local filesystem, ports 21891/16100/16110/16120/16130.
# RS: -Xms4g -Xmx4g, Parallel GC (HBASE_OPTS set, so bin/hbase adds no CMS); master/ZK/PE client 1 GiB.
# Steps: conf -> start -> wait 'Master has completed initialization' -> pool line -> warm-up PE (20000 rows) + flush
# -> attach warm-up (jvm.py direct) -> live-heap B -> round r=1,2: PE (rows) -> live-heap L<r> -> flush -> wait the
# Finished-flush line -> live-heap F<r> -> (P>0) wait for the next 'data stats' line -> stop -> leftovers -> extract.
# Every step writes 'MARK <name> <epoch> <RS-log line count>' to marks.txt (the analyzer slices the RS log by it).
set -uo pipefail
PHASE=${1:?phase}; ARM=${2:?arm}; P=${3:?P}; ROWS=${4:?rows}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount-run1
H=$R/harness; HB=$R/hbase; LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
A=$R/cluster/$PHASE/$ARM
[ -e "$A" ] && { echo "$A exists"; exit 2; }
mkdir -p "$A"/{conf,logs,pids,tmp,zk}
exec > >(tee -a "$A/cluster-run.log") 2>&1
echo "=== cluster-run.sh $PHASE $ARM P=$P rows=$ROWS start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o65 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o65"; exit 3; }
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
J=$(ps -eo user,comm | awk -v u="$USER" '$1==u && $2=="java"'); if [ -n "$J" ]; then echo "java of $USER running before start"; ps -u "$USER" -o pid,cmd; exit 3; fi
[ -x "$HB/bin/hbase" ] || { cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$HB" || exit 3; }
cp "$HB"/conf/* "$A/conf/"
cat > "$A/conf/hbase-site.xml" <<XML
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$A/root</value></property>
  <property><name>hbase.wal.dir</name><value>file://$A/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$A/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$A/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.zookeeper.property.clientPort</name><value>21891</value></property>
  <property><name>hbase.master.port</name><value>16100</value></property>
  <property><name>hbase.master.info.port</name><value>16110</value></property>
  <property><name>hbase.regionserver.port</name><value>16120</value></property>
  <property><name>hbase.regionserver.info.port</name><value>16130</value></property>
  <!-- the knob -->
  <property><name>hbase.hregion.memstore.chunkpool.maxsize</name><value>$P</value></property>
  <!-- held fixed (B3a/B3h) -->
  <property><name>hbase.hregion.memstore.chunkpool.initialsize</name><value>0.0</value></property>
  <property><name>hbase.hregion.memstore.mslab.enabled</name><value>true</value></property>
  <property><name>hbase.hregion.compacting.memstore.type</name><value>NONE</value></property>
  <property><name>hbase.regionserver.global.memstore.size</name><value>0.4</value></property>
  <property><name>hbase.hregion.memstore.flush.size</name><value>4294967296</value></property>
  <property><name>hbase.regionserver.maxlogs</name><value>256</value></property>
  <!-- A5 (from the pre-freeze instcheck): no minor compaction after the third flush inside the readings -->
  <property><name>hbase.hstore.compactionThreshold</name><value>100</value></property>
</configuration>
XML
cat >> "$A/conf/log4j2.properties" <<L4J

# order 65 (A6): pool statistics (DEBUG, every 300 s) and the pool-full branch (TRACE, ChunkCreator.java:194-196)
logger.ChunkCreator.name = org.apache.hadoop.hbase.regionserver.ChunkCreator
logger.ChunkCreator.level = TRACE
L4J
export HBASE_CONF_DIR=$A/conf HBASE_LOG_DIR=$A/logs HBASE_PID_DIR=$A/pids HBASE_HEAPSIZE=1g HBASE_MANAGES_ZK=true
export HBASE_OPTS="-XX:+UseParallelGC"
export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -Xloggc:$A/logs/rs-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
echo "HBASE_OPTS=$HBASE_OPTS"; echo "HBASE_REGIONSERVER_OPTS=$HBASE_REGIONSERVER_OPTS"; echo "HBASE_HEAPSIZE=$HBASE_HEAPSIZE"
grep -E 'chunkpool|mslab|compacting|global.memstore|flush.size|maxlogs|compactionThreshold' "$A/conf/hbase-site.xml"
ss -ltn | grep -E ':(21891|16100|16110|16120|16130)\b' && { echo "port busy"; exit 3; }
for d in zookeeper master regionserver; do "$HB/bin/hbase-daemon.sh" --config "$A/conf" start $d; sleep 2; done
for i in $(seq 1 60); do ls "$A"/logs/hbase-*-master-*.log "$A"/logs/hbase-*-regionserver-*.log >/dev/null 2>&1 && break; sleep 1; done
ML=$(ls "$A"/logs/hbase-*-master-*.log); RL=$(ls "$A"/logs/hbase-*-regionserver-*.log)
mark() { echo "MARK $1 $(date +%s.%N) $(wc -l < "$RL")" | tee -a "$A/marks.txt"; }
python3 "$LIB/jvm.py" wait-log "$ML" 'Master has completed initialization' --timeout 240 || { echo "master not ready"; }
MPID=$(cat "$A"/pids/hbase-*-master.pid); RPID=$(cat "$A"/pids/hbase-*-regionserver.pid); ZPID=$(cat "$A"/pids/hbase-*-zookeeper.pid)
echo "pids master=$MPID rs=$RPID zk=$ZPID"
ps -o args= -p "$RPID" | tr ' ' '\n' | grep -E '^-Xm|UseParallel|UseConcMark|UseG1' | sort -u
mark started
grep -E 'Allocating (data|index) MemStoreChunkPool|poolSizePercentage is less than 0' "$RL" | tee "$A/pool-lines.txt"
python3 "$LIB/jvm.py" jmx "$RPID" java.lang:type=Memory HeapMemoryUsage > "$A/rs-heap-mxbean.json" 2>&1; tr -d '\n ' < "$A/rs-heap-mxbean.json"; echo
PE() { echo "--- PE rows=$1 start epoch $(date +%s.%N)"; "$HB/bin/hbase" --config "$A/conf" pe --nomapred --rows="$1" --valueSize=1000 --autoFlush=false \
       --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy sequentialWrite 1 > "$A/pe-$2.out" 2>&1; local rc=$?
       echo "--- PE end epoch $(date +%s.%N) rc=$rc"; grep -E 'Finished|Elapsed|ERROR|Exception' "$A/pe-$2.out" | grep -v DEBUG | head -5; }
FLUSH() { local before; before=$(grep -c 'Finished flush of' "$RL"); echo "--- flush start epoch $(date +%s.%N) finished-flush lines $before"
          "$HB/bin/hbase" --config "$A/conf" shell -n "$H/flush.rb" > "$A/shell-flush-$1.out" 2>&1; echo "--- flush shell rc=$? epoch $(date +%s.%N)"
          for i in $(seq 1 120); do [ "$(grep -c 'Finished flush of' "$RL")" -gt "$before" ] && break; sleep 1; done
          echo "--- flush end epoch $(date +%s.%N) finished-flush lines $(grep -c 'Finished flush of' "$RL")"; }
HEAP() { echo "--- live-heap $1 epoch $(date +%s.%N)"; python3 "$LIB/jvm.py" live-heap "$RPID" --classes org.apache.hadoop.hbase.regionserver.OnheapChunk > "$A/heap-$1.json"; tr -d '\n ' < "$A/heap-$1.json"; echo; mark "heap-$1"; }
STATS() { local before; before=$(grep -c 'data stats (chunk size' "$RL"); echo "--- wait data stats line (now $before) epoch $(date +%s.%N)"
          for i in $(seq 1 340); do [ "$(grep -c 'data stats (chunk size' "$RL")" -gt "$before" ] && break; sleep 1; done
          grep 'data stats (chunk size' "$RL" | tail -1; mark "stats-$1"; }
PE 20000 warm; mark warm-pe
FLUSH warm; mark warm-flush
python3 "$LIB/jvm.py" direct "$RPID" > "$A/attach-warmup.json" 2>&1; echo "attach warm-up rc=$?"
sleep 5
HEAP B
for r in 1 2; do
  PE "$ROWS" "r$r"; mark "pe-r$r"
  HEAP "L$r"
  FLUSH "r$r"; mark "flush-r$r"
  sleep 3
  HEAP "F$r"
  if [ "$P" != "0.0" ]; then STATS "r$r"; fi
done
echo "--- stop epoch $(date +%s.%N)"
"$HB/bin/hbase" --config "$A/conf" master stop --shutDownCluster > "$A/stop-master.out" 2>&1; echo "master stop rc=$?"
python3 "$LIB/jvm.py" wait-exit "$MPID" --timeout 180; python3 "$LIB/jvm.py" wait-exit "$RPID" --timeout 180
"$HB/bin/hbase-daemon.sh" --config "$A/conf" stop zookeeper
python3 "$LIB/jvm.py" wait-exit "$ZPID" --timeout 120
for p in $MPID $RPID $ZPID; do kill -0 $p 2>/dev/null && { echo "kill -9 leftover $p"; kill -9 $p; }; done
python3 "$LIB/jvm.py" leftovers --ports 21891,16100,16110,16120,16130 --ignore "cluster-run.sh|chain.sh|tee -a" > "$A/leftovers.json" 2>&1; echo "leftovers rc=$? (0 = clean apart from this script)"
grep -E 'Allocating (data|index) MemStoreChunkPool|poolSizePercentage is less than 0|stats \(chunk size|max count for chunks' "$RL" > "$A/pool-stats-lines.txt"
grep -E 'Flushing [0-9a-f]{32} |Finished flush of|Flush requested|Opened TestTable|TestTable,,' "$RL" > "$A/flush-lines.txt"
echo "pool-full TRACE lines: $(grep -c 'The chunk pool is full. Reached maxCount=' "$RL")"
cp "$RL" "$A/rs.log.copy"
echo "=== cluster-run.sh $PHASE $ARM end $(date '+%F %T %Z') epoch $(date +%s)"
