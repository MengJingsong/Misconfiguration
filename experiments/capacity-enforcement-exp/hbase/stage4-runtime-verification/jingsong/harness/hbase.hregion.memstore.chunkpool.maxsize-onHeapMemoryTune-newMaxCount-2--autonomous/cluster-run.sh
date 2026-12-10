#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A9, 2026-12-10), order 70,
# hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2--autonomous.
# Runs ON the node (pc82). Usage: cluster-run.sh <phase> <arm> <maxsize> <stepdown|none>
#   phase = instcheck | main (output under $R/cluster/<phase>/<arm>/)
#   maxsize = hbase.hregion.memstore.chunkpool.maxsize; stepdown = o70.stepdown.memstore, or none (no trigger)
# One fresh pseudo-distributed boot per arm (as filed): HQuorumPeer, HMaster, HRegionServer, each its own JVM, started
# with hbase-daemon.sh (ssh to localhost does not work on the nodes), local filesystem, ports 22181/26000/26010/
# 26020/26030. HBASE_OPTS=-XX:+UseG1GC -XX:G1HeapRegionSize=32m for every daemon (set, so bin/hbase adds no CMS);
# RegionServer -Xms2g -Xmx2g (+ GC log), master -Xms1536m -Xmx1536m, ZooKeeper HBASE_HEAPSIZE=1g.
# Steps: conf -> start zk, master, rs -> wait 'Master has completed initialization' -> RS pool/tuner lines ->
# attach warm-up (jvm.py direct) -> discarded histogram W -> PE load 1 (--presplit=4) -> flush -> wait the next
# 'data stats' line (pre) -> live-heap S0 -> trigger (stepdown arms) + wait 'max count for chunks decreased', or the
# same 10 s -> 60 s -> live-heap S1 -> wait the next 'data stats' line (post) -> PE load 2 (no presplit) -> flush ->
# 15 s -> live-heap S2 -> stop -> leftovers -> extract.
# Every step writes 'MARK <name> <epoch> <RS log line count>' to marks.txt.
set -uo pipefail
PHASE=${1:?phase}; ARM=${2:?arm}; P=${3:?maxsize}; F=${4:?stepdown|none}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2-run1
H=$R/harness; HB=$R/hbase; LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
A=$R/cluster/$PHASE/$ARM
PORTS=22181,26000,26010,26020,26030
[ -e "$A" ] && { echo "$A exists"; exit 2; }
mkdir -p "$A"/{conf,logs,pids,tmp,zk}
exec > >(tee -a "$A/cluster-run.log") 2>&1
echo "=== cluster-run.sh $PHASE $ARM maxsize=$P stepdown=$F start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o70 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o70"; exit 3; }
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
J=$(ps -eo user,comm | awk -v u="$USER" '$1==u && $2=="java"'); if [ -n "$J" ]; then echo "java of $USER running before start"; ps -u "$USER" -o pid,cmd; exit 3; fi
if [ ! -x "$HB/bin/hbase" ]; then cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$HB" || exit 3; fi
if [ ! -f "$HB/lib/o70-stepdown-tuner.jar" ]; then
  mkdir -p "$R/tuner/classes"
  CP=$("$HB/bin/hbase" --internal-classpath classpath 2>/dev/null)
  javac -cp "$CP" -d "$R/tuner/classes" "$H/tuner/o70/StepDownTuner.java" || { echo "tuner compile failed"; exit 3; }
  jar cf "$HB/lib/o70-stepdown-tuner.jar" -C "$R/tuner/classes" . || exit 3
fi
sha256sum "$HB/lib/o70-stepdown-tuner.jar" "$H/tuner/o70/StepDownTuner.java"
cp "$HB"/conf/* "$A/conf/"
cat > "$A/conf/hbase-site.xml" <<XML
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$A/data/hbase</value></property>
  <property><name>hbase.tmp.dir</name><value>$A/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$A/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.wal.provider</name><value>filesystem</value></property>
  <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
  <property><name>hbase.zookeeper.property.clientPort</name><value>22181</value></property>
  <property><name>hbase.master.port</name><value>26000</value></property>
  <property><name>hbase.master.info.port</name><value>26010</value></property>
  <property><name>hbase.regionserver.port</name><value>26020</value></property>
  <property><name>hbase.regionserver.info.port</name><value>26030</value></property>
  <!-- memstore / block cache and tuner ranges (B3a as filed) -->
  <property><name>hbase.regionserver.global.memstore.size</name><value>0.4</value></property>
  <property><name>hbase.regionserver.global.memstore.size.min.range</name><value>0.10</value></property>
  <property><name>hbase.regionserver.global.memstore.size.max.range</name><value>0.40</value></property>
  <property><name>hfile.block.cache.size</name><value>0.4</value></property>
  <property><name>hfile.block.cache.size.min.range</name><value>0.30</value></property>
  <property><name>hfile.block.cache.size.max.range</name><value>0.50</value></property>
  <property><name>hbase.regionserver.heapmemory.tuner.class</name><value>o70.StepDownTuner</value></property>
  <property><name>hbase.regionserver.heapmemory.tuner.period</name><value>10000</value></property>
  <property><name>o70.stepdown.trigger.file</name><value>$A/trigger-tune</value></property>
  <property><name>o70.stepdown.memstore</name><value>${F/none/0.10}</value></property>
  <!-- the constraint and pool setup -->
  <property><name>hbase.hregion.memstore.mslab.enabled</name><value>true</value></property>
  <property><name>hbase.hregion.memstore.chunkpool.maxsize</name><value>$P</value></property>
  <property><name>hbase.hregion.memstore.chunkpool.initialsize</name><value>1.0</value></property>
  <property><name>hbase.hregion.memstore.mslab.indexchunksize.percent</name><value>0</value></property>
</configuration>
XML
cat >> "$A/conf/log4j2.properties" <<L4J

# order 70 (B3a as filed): pool statistics every 300 s (DEBUG, ChunkCreator.java:412-421)
logger.o70chunk.name = org.apache.hadoop.hbase.regionserver.ChunkCreator
logger.o70chunk.level = DEBUG
L4J
export HBASE_CONF_DIR=$A/conf HBASE_LOG_DIR=$A/logs HBASE_PID_DIR=$A/pids HBASE_HEAPSIZE=1g HBASE_MANAGES_ZK=true
export HBASE_OPTS="-XX:+UseG1GC -XX:G1HeapRegionSize=32m"
export HBASE_MASTER_OPTS="-Xms1536m -Xmx1536m"
export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -Xloggc:$A/logs/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
echo "HBASE_OPTS=$HBASE_OPTS"; echo "HBASE_REGIONSERVER_OPTS=$HBASE_REGIONSERVER_OPTS"; echo "HBASE_MASTER_OPTS=$HBASE_MASTER_OPTS"
grep -E 'distributed|chunkpool|memstore.size|block.cache|tuner|stepdown|indexchunk' "$A/conf/hbase-site.xml"
ss -ltn | grep -E ":(22181|26000|26010|26020|26030)\b" && { echo "port busy"; exit 3; }
"$HB/bin/hbase-daemon.sh" --config "$A/conf" start zookeeper
python3 "$LIB/jvm.py" wait-port localhost 22181 --timeout 60 || echo "zk port not up"
"$HB/bin/hbase-daemon.sh" --config "$A/conf" start master
"$HB/bin/hbase-daemon.sh" --config "$A/conf" start regionserver
for i in $(seq 1 60); do ls "$A"/logs/hbase-*-regionserver-*.log >/dev/null 2>&1 && ls "$A"/logs/hbase-*-master-*.log >/dev/null 2>&1 && break; sleep 1; done
ML=$(ls "$A"/logs/hbase-*-master-*.log); RL=$(ls "$A"/logs/hbase-*-regionserver-*.log)
mark() { echo "MARK $1 $(date +%s.%N) $(wc -l < "$RL")" | tee -a "$A/marks.txt"; }
python3 "$LIB/jvm.py" wait-log "$ML" 'Master has completed initialization' --timeout 300 || echo "master not ready"
ZPID=$(cat "$A"/pids/hbase-*-zookeeper.pid); MPID=$(cat "$A"/pids/hbase-*-master.pid); RPID=$(cat "$A"/pids/hbase-*-regionserver.pid)
echo "pid zookeeper=$ZPID master=$MPID regionserver=$RPID"
for p in $ZPID $MPID $RPID; do echo "pid $p: $(ps -o args= -p "$p" | tr ' ' '\n' | grep -E '^-Xm|UseG1|UseConcMark|UseParallel|G1HeapRegion|proc_' | sort -u | tr '\n' ' ')"; done
/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd "$RPID" VM.flags > "$A/rs-vmflags.txt" 2>&1
mark started
grep -E 'Allocating (data|index) MemStoreChunkPool|poolSizePercentage is less than 0|HeapMemoryManager.*Starting, tuneOn|globalMemStoreLimit=' "$RL" | tee "$A/pool-lines.txt"
python3 "$LIB/jvm.py" jmx "$RPID" java.lang:type=Memory HeapMemoryUsage > "$A/heap-mxbean.json" 2>&1; tr -d '\n ' < "$A/heap-mxbean.json"; echo
python3 "$LIB/jvm.py" direct "$RPID" > "$A/attach-warmup.json" 2>&1; echo "attach warm-up rc=$?"
HEAP() { echo "--- live-heap $1 epoch $(date +%s.%N)"; python3 "$LIB/jvm.py" live-heap "$RPID" --classes 'org.apache.hadoop.hbase.regionserver.OnheapChunk,java.util.concurrent.LinkedBlockingQueue$Node,[B' > "$A/heap-$1.json"; tr -d '\n ' < "$A/heap-$1.json" | cut -c1-500; echo; mark "heap-$1"; }
SH() { "$HB/bin/hbase" --config "$A/conf" shell -n "$1" > "$A/shell-$2.out" 2>&1; local rc=$?; echo "--- shell $2 rc=$rc epoch $(date +%s.%N)"; grep -E 'DONE|ERROR' "$A/shell-$2.out" | head -5; }
PE() { echo "--- PE $1 start epoch $(date +%s.%N)"; mark "pe-$1-start"
       "$HB/bin/hbase" --config "$A/conf" pe --nomapred $2 --valueSize=1000 --rows=300000 randomWrite 1 > "$A/pe-$1.out" 2>&1
       echo "--- PE $1 rc=$? end epoch $(date +%s.%N)"; grep -E 'Finished|Summary|Min:|Avg:|Exception' "$A/pe-$1.out" | head -6; mark "pe-$1-end"; }
FLUSH() { mark "flush-$1-start"; SH "$H/flush.rb" "flush-$1"; sleep 15; mark "flush-$1-end"
          echo "finished-flush lines in RS log: $(grep -c 'Finished flush of' "$RL")"; }
STATS() { local before; before=$(grep -c 'data stats (chunk size' "$RL"); echo "--- wait data stats line (now $before) epoch $(date +%s.%N)"
          for i in $(seq 1 330); do [ "$(grep -c 'data stats (chunk size' "$RL")" -gt "$before" ] && break; sleep 1; done
          grep 'data stats (chunk size' "$RL" | tail -1; mark "stats-$1"; }
HEAP W
PE 1 --presplit=4
FLUSH 1
STATS pre
HEAP S0
if [ "$F" != "none" ]; then
  touch "$A/trigger-tune"; mark trigger
  python3 "$LIB/jvm.py" wait-log "$RL" 'max count for chunks decreased' --timeout 120 || echo "NO decreased line within 120 s"
  mark tuned
else
  mark no-trigger; sleep 10; mark no-tune
fi
grep -E 'max count for chunks|Setting block cache heap size|heap occupancy alarm|New memstoreSize from HeapMemoryTuner|exceeds the allowed' "$RL" | tail -5
sleep 60
HEAP S1
STATS post
PE 2 ""
FLUSH 2
HEAP S2
echo "--- stop epoch $(date +%s.%N)"
"$HB/bin/hbase" --config "$A/conf" master stop --shutDownCluster > "$A/stop-master.out" 2>&1; echo "master stop rc=$?"
python3 "$LIB/jvm.py" wait-exit "$RPID" --timeout 180
python3 "$LIB/jvm.py" wait-exit "$MPID" --timeout 120
for p in $RPID $MPID; do kill -0 "$p" 2>/dev/null && { echo "kill leftover $p"; kill "$p"; sleep 10; kill -0 "$p" 2>/dev/null && kill -9 "$p"; }; done
"$HB/bin/hbase-daemon.sh" --config "$A/conf" stop zookeeper
python3 "$LIB/jvm.py" wait-exit "$ZPID" --timeout 60
kill -0 "$ZPID" 2>/dev/null && { echo "kill leftover zk $ZPID"; kill "$ZPID"; sleep 5; kill -9 "$ZPID" 2>/dev/null; }
sleep 3
python3 "$LIB/jvm.py" leftovers --ports "$PORTS" --ignore "cluster-run.sh|chain.sh|tee -a|until grep|sleep 10" > "$A/leftovers.json" 2>&1; echo "leftovers rc=$? (0 = clean apart from this script)"
grep -E 'Allocating (data|index) MemStoreChunkPool|poolSizePercentage is less than 0|stats \(chunk size|max count for chunks|Setting block cache heap size|Starting, tuneOn|heapOccupancyPercent|New memstoreSize from HeapMemoryTuner|exceeds the allowed|globalMemStoreLimit=' "$RL" > "$A/pool-stats-lines.txt"
grep -E 'Finished flush of|compaction requested=true' "$RL" > "$A/flush-lines.txt"
echo "flush lines: $(wc -l < "$A/flush-lines.txt")"
cp "$RL" "$A/rs.log.copy"; cp "$ML" "$A/master.log.copy"
rm -f "$A/trigger-tune"
echo "=== cluster-run.sh $PHASE $ARM end $(date '+%F %T %Z') epoch $(date +%s)"
