#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A9, 2026-12-10), order 69,
# hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous.
# Runs ON the node (pc75). Usage: cluster-run.sh <phase> <arm> [short]
#   phase = instcheck | main   (output under $R/cluster/<phase>/<arm>/)
#   arm   = M (idle pool, initialsize 1.0) | P, Pn, Pf (initialsize 0.0, PE load; positive control per A10)
#   short = instcheck only: shorter waits (no stats-line wait; 10 s settles; PE rows 40000)
# Pseudo-distributed (ZooKeeper + HMaster from conf-master, HRegionServer from conf-rs), local FS,
# ports 22181 / 26000 / 26010 / 26020 / 26030 (B3a). RS -Xms2g -Xmx2g -XX:+UseParallelGC; HBASE_OPTS set to
# -XX:+UseParallelGC (A6: otherwise bin/hbase adds CMS and the JVM refuses two collectors); master 1g; ZK 256m.
# Every reading: python3 jvm.py live-heap RS --classes OnheapChunk HeapByteBuffer (A7: TLAB-free live histogram).
# Every step writes 'MARK <name> <epoch> <RS-log line count>' to marks.txt.
set -uo pipefail
PHASE=${1:?phase}; ARM=${2:?arm}; SHORT=${3:-}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-run1
H=$R/harness; HB=$R/hbase; LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
A=$R/cluster/$PHASE/$ARM
[ -e "$A" ] && { echo "$A exists"; exit 2; }
mkdir -p "$A"/{conf-master,conf-rs,logs,pids,data}
exec > >(tee -a "$A/cluster-run.log") 2>&1
echo "=== cluster-run.sh $PHASE $ARM $SHORT start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o69 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o69"; exit 3; }
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
J=$(ps -eo user,comm | awk -v u="$USER" '$1==u && $2=="java"'); if [ -n "$J" ]; then echo "java of $USER running before start"; ps -u "$USER" -o pid,cmd; exit 3; fi
[ -f "$HB/lib/s4-tuner.jar" ] || { echo "tuner jar missing"; exit 3; }
if [ "$ARM" = M ]; then INIT=1.0; else INIT=0.0; fi
if [ -n "$SHORT" ]; then SETTLE=10; ROWS=40000; else SETTLE=30; ROWS=400000; fi
TF=$A/tuner-target; rm -f "$TF"
SHARED="
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$A/data/root</value></property>
  <property><name>hbase.tmp.dir</name><value>$A/data/tmp</value></property>
  <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
  <property><name>hbase.zookeeper.property.clientPort</name><value>22181</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$A/data/zk</value></property>
  <property><name>hbase.master.port</name><value>26000</value></property>
  <property><name>hbase.master.info.port</name><value>26010</value></property>
  <property><name>hbase.regionserver.port</name><value>26020</value></property>
  <property><name>hbase.regionserver.info.port</name><value>26030</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>"
for c in conf-master conf-rs; do cp "$HB"/conf/* "$A/$c/"; done
cat > "$A/conf-master/hbase-site.xml" <<XML
<?xml version="1.0"?>
<configuration>$SHARED
</configuration>
XML
cat > "$A/conf-rs/hbase-site.xml" <<XML
<?xml version="1.0"?>
<configuration>$SHARED
  <property><name>hbase.hregion.memstore.chunkpool.maxsize</name><value>1.0</value></property>
  <property><name>hbase.hregion.memstore.chunkpool.initialsize</name><value>$INIT</value></property>
  <property><name>hbase.regionserver.global.memstore.size</name><value>0.4</value></property>
  <property><name>hbase.regionserver.global.memstore.size.min.range</name><value>0.1</value></property>
  <property><name>hbase.regionserver.global.memstore.size.max.range</name><value>0.4</value></property>
  <property><name>hfile.block.cache.size</name><value>0.3</value></property>
  <!-- A5: max.range 0.35, not 0.3: with min = max = size for the block cache HeapMemoryManager.doInit sets
       tuneOn=false (HeapMemoryManager.java:185-190). The scripted tuner always asks for 0.3, so the cache is unchanged. -->
  <property><name>hfile.block.cache.size.min.range</name><value>0.3</value></property>
  <property><name>hfile.block.cache.size.max.range</name><value>0.35</value></property>
  <property><name>hbase.regionserver.heapmemory.tuner.period</name><value>10000</value></property>
  <property><name>hbase.regionserver.heapmemory.tuner.class</name><value>s4.FileScriptedTuner</value></property>
  <property><name>s4.tuner.file</name><value>$TF</value></property>
  <property><name>hbase.hregion.memstore.flush.size</name><value>268435456</value></property>
</configuration>
XML
cat >> "$A/conf-rs/log4j2.properties" <<L4J

# order 69 (B3a): pool statistics line every 300 s (DEBUG); HeapMemoryManager decisions (DEBUG)
logger.s4chunk.name = org.apache.hadoop.hbase.regionserver.ChunkCreator
logger.s4chunk.level = DEBUG
logger.s4hmm.name = org.apache.hadoop.hbase.regionserver.HeapMemoryManager
logger.s4hmm.level = DEBUG
L4J
export HBASE_LOG_DIR=$A/logs HBASE_PID_DIR=$A/pids HBASE_MANAGES_ZK=false
unset HBASE_HEAPSIZE
export HBASE_OPTS="-XX:+UseParallelGC"
export HBASE_MASTER_OPTS="-Xmx1g" HBASE_ZOOKEEPER_OPTS="-Xmx256m"
export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseParallelGC"
echo "HBASE_OPTS=$HBASE_OPTS RS_OPTS=$HBASE_REGIONSERVER_OPTS"
grep -E 'chunkpool|global.memstore|block.cache|tuner|flush.size' "$A/conf-rs/hbase-site.xml"
ss -ltn | grep -E ':(22181|26000|26010|26020|26030)\b' && { echo "port busy"; exit 3; }
"$HB/bin/hbase-daemon.sh" --config "$A/conf-master" start zookeeper; sleep 3
"$HB/bin/hbase-daemon.sh" --config "$A/conf-master" start master; sleep 3
"$HB/bin/hbase-daemon.sh" --config "$A/conf-rs" start regionserver
for i in $(seq 1 60); do ls "$A"/logs/hbase-*-master-*.log "$A"/logs/hbase-*-regionserver-*.log >/dev/null 2>&1 && break; sleep 1; done
ML=$(ls "$A"/logs/hbase-*-master-*.log); RL=$(ls "$A"/logs/hbase-*-regionserver-*.log)
mark() { echo "MARK $1 $(date +%s.%N) $(wc -l < "$RL")" | tee -a "$A/marks.txt"; }
python3 "$LIB/jvm.py" wait-log "$ML" 'Master has completed initialization' --timeout 240 || echo "master not ready"
MPID=$(cat "$A"/pids/hbase-*-master.pid); RPID=$(cat "$A"/pids/hbase-*-regionserver.pid); ZPID=$(cat "$A"/pids/hbase-*-zookeeper.pid)
echo "pids master=$MPID rs=$RPID zk=$ZPID"
ps -o args= -p "$RPID" | tr ' ' '\n' | grep -E '^-Xm|UseParallel|UseConcMark|UseG1' | sort | uniq -c
mark started
grep -E 'Allocating (data|index) MemStoreChunkPool|poolSizePercentage is less than 0|tuneOn' "$RL" | tee "$A/pool-lines.txt"
python3 "$LIB/jvm.py" jmx "$RPID" java.lang:type=Memory HeapMemoryUsage > "$A/rs-heap-mxbean.json" 2>&1; tr -d '\n ' < "$A/rs-heap-mxbean.json"; echo
python3 "$LIB/jvm.py" direct "$RPID" > "$A/attach-warmup.json" 2>&1; echo "attach warm-up rc=$?"
HEAP() { echo "--- live-heap $1 epoch $(date +%s.%N)"
         python3 "$LIB/jvm.py" live-heap "$RPID" --classes org.apache.hadoop.hbase.regionserver.OnheapChunk,java.nio.HeapByteBuffer > "$A/heap-$1.json"
         tr -d '\n ' < "$A/heap-$1.json"; echo; mark "heap-$1"; }
MS() { curl -s "http://localhost:26030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server" > "$A/jmx-server-$1.json"
       grep -E '"memStoreSize"|"memStoreHeapSize"' "$A/jmx-server-$1.json" | tr -d ' ' | tr '\n' ' '; echo " ($1)"; }
TUNE() { local before_d before_i; before_d=$(grep -c "data max count for chunks $3" "$RL"); before_i=$(grep -c "index max count for chunks $3" "$RL")
         echo "$1 $2" > "$TF"; mark "tune-$1-$2"; echo "--- tuner-target '$1 $2' epoch $(date +%s.%N)"
         for i in $(seq 1 40); do [ "$(grep -c "data max count for chunks $3" "$RL")" -gt "$before_d" ] && [ "$(grep -c "index max count for chunks $3" "$RL")" -gt "$before_i" ] && break; sleep 1; done
         grep -E "max count for chunks $3" "$RL" | tail -2; mark "tuned-$1"; }
STATS() { local before; before=$(grep -c 'data stats (chunk size' "$RL"); echo "--- wait data stats line (now $before) epoch $(date +%s.%N)"
          for i in $(seq 1 340); do [ "$(grep -c 'data stats (chunk size' "$RL")" -gt "$before" ] && break; sleep 1; done
          sleep 1; grep -E '(data|index) stats \(chunk size' "$RL" | tail -2; mark "stats-$1"; }
sleep 5   # master init (above) implies meta and namespace are online on the only RegionServer
if [ "$ARM" = M ]; then
  [ -z "$SHORT" ] && sleep 60
  TUNE 0.4 0.3 none; mark noop; sleep $SETTLE
  echo "decreased lines after no-op: $(grep -c 'max count for chunks decreased' "$RL")"
  HEAP M0; MS M0
  TUNE 0.25 0.3 decreased; sleep $SETTLE; HEAP M1a
  TUNE 0.1 0.3 decreased; sleep $SETTLE; HEAP M1; MS M1
  if [ -z "$SHORT" ]; then STATS M2; HEAP M2; fi
  TUNE 0.4 0.3 increased; sleep $SETTLE; HEAP M3
else
  # A10 (2026-12-10): P = shrink to 0.1 on the empty pool, then load + flush (chunks reach putbackChunks after the
  # decrease); Pn = the same load + flush with no tuning (reference); Pf = the filed order (load, shrink, flush),
  # recorded only. See case-amended.md A10.
  PE() { echo "--- PE rows=$ROWS start epoch $(date +%s.%N)"; mark pe-start
    HBASE_HEAPSIZE=1G "$HB/bin/hbase" --config "$A/conf-master" pe --nomapred --presplit=4 --table=s4t --valueSize=1000 \
       --writeToWAL=false --rows=$ROWS sequentialWrite 1 > "$A/pe.out" 2>&1; echo "--- PE end epoch $(date +%s.%N) rc=$?"
    grep -E 'Finished|Elapsed|ERROR|Exception' "$A/pe.out" | grep -v DEBUG | head -6
    mark pe-done; echo "finished-flush lines so far: $(grep -c 'Finished flush of' "$RL")"; }
  FLUSHALL() { echo "--- flush start epoch $(date +%s.%N)"
    "$HB/bin/hbase" --config "$A/conf-master" shell -n "$H/flush.rb" > "$A/shell-flush.out" 2>&1; echo "--- flush shell rc=$? epoch $(date +%s.%N)"
    for i in $(seq 1 120); do MS wait > /dev/null; v=$(python3 -c "import json,sys;d=json.load(open('$A/jmx-server-wait.json'));print(d['beans'][0]['memStoreSize'])" 2>/dev/null || echo 999999999); [ "$v" -lt 1048576 ] && break; sleep 1; done
    mark flushed; }
  mark pre-pe; HEAP Pbase
  case $ARM in
    P)  TUNE 0.1 0.3 decreased; sleep 5; PE; FLUSHALL; MS P1; sleep 3; HEAP P1
        if [ -z "$SHORT" ]; then STATS P2; HEAP P2; fi ;;
    Pn) PE; FLUSHALL; MS Pn1; sleep 3; HEAP Pn1 ;;
    Pf) PE; sleep 5; MS Pf0; HEAP Pf0; TUNE 0.1 0.3 decreased; FLUSHALL; MS Pf1; sleep 3; HEAP Pf1 ;;
  esac
fi
echo "--- stop epoch $(date +%s.%N)"
"$HB/bin/hbase" --config "$A/conf-master" master stop --shutDownCluster > "$A/stop-master.out" 2>&1; echo "master stop rc=$?"
python3 "$LIB/jvm.py" wait-exit "$MPID" --timeout 180; python3 "$LIB/jvm.py" wait-exit "$RPID" --timeout 180
"$HB/bin/hbase-daemon.sh" --config "$A/conf-master" stop zookeeper
python3 "$LIB/jvm.py" wait-exit "$ZPID" --timeout 120
for p in $MPID $RPID $ZPID; do kill -0 $p 2>/dev/null && { echo "kill -9 leftover $p"; kill -9 $p; }; done
python3 "$LIB/jvm.py" leftovers --ports 22181,26000,26010,26020,26030 --ignore "cluster-run.sh|chain.sh|tee -a" > "$A/leftovers.json" 2>&1; echo "leftovers rc=$? (0 = clean apart from this script)"
grep -E 'Allocating (data|index) MemStoreChunkPool|poolSizePercentage is less than 0|stats \(chunk size|max count for chunks|tuneOn|Setting block cache heap size|heap occupancy|HeapMemoryTuner|s4.FileScriptedTuner' "$RL" > "$A/pool-stats-lines.txt"
grep -E 'Flushing [0-9a-f]{32} |Finished flush of|Flush requested|Flush of region|s4t,' "$RL" > "$A/flush-lines.txt"
cp "$RL" "$A/rs.log.copy"
echo "=== cluster-run.sh $PHASE $ARM end $(date '+%F %T %Z') epoch $(date +%s)"
