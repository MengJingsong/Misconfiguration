#!/usr/bin/env bash
# Cluster tier (B3 as amended A4-A6, 2026-12-10), order 72,
# hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2--autonomous.
# Runs ON the node (pc72). Usage: cluster-run.sh <phase> <arm-spec> [<arm-spec> ...]
#   phase = instcheck | main  (output under $R/cluster/<phase>/)
#   arm-spec = <label>:<policy NONE|BASIC>:<factor or ->:<rows>     (the first arm is the discarded warm-up W)
# One standalone boot (B3a: hbase.cluster.distributed=false, one HMaster JVM with master, RS and ZK), HBASE_HEAPSIZE=2g,
# shipped GC (HBASE_OPTS unset -> CMS on JDK 8), shipped ports, local FS under the run folder, flush size 256 MiB,
# TRACE on CompactingMemStore. Per arm (B3e as amended): drop + create IMF -> describe -> 10 s -> TRACE count + live-heap B
# -> PE (--nomapred --table=IMF --rows=<rows> --valueSize=1000 sequentialWrite 1) -> 30 s -> live-heap A1 -> 10 s ->
# live-heap A2 -> TRACE count, threshold lines, /jmx Regions memStoreSize. 'MARK <name> <epoch> <log lines>' -> marks.txt.
set -uo pipefail
PHASE=${1:?phase}; shift
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS
R=/mydata/jingsong-s4-hbase/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2-run1
H=$R/harness; HB=$R/hbase; LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
A=$R/cluster/$PHASE
[ -e "$A" ] && { echo "$A exists"; exit 2; }
mkdir -p "$A"/{conf,logs,pids,tmp}
exec > >(tee -a "$A/cluster-run.log") 2>&1
echo "=== cluster-run.sh $PHASE $* start $(date '+%F %T %Z') epoch $(date +%s) UTC $(date -u '+%T') host $(hostname -s)"
grep -q ' o72 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o72"; exit 3; }
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
J=$(ps -eo user,comm | awk -v u="$USER" '$1==u && $2=="java"'); if [ -n "$J" ]; then echo "java of $USER running before start"; ps -u "$USER" -o pid,cmd; exit 3; fi
ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b' && { echo "port busy"; exit 3; }
[ -x "$HB/bin/hbase" ] || { cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$HB" || exit 3; }
cp "$HB"/conf/* "$A/conf/"
cat > "$A/conf/hbase-site.xml" <<XML
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>false</value></property>
  <property><name>hbase.rootdir</name><value>file://$A/rootdir</value></property>
  <property><name>hbase.wal.dir</name><value>file://$A/waldir</value></property>
  <property><name>hbase.tmp.dir</name><value>$A/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$A/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.hregion.memstore.flush.size</name><value>268435456</value></property>
</configuration>
XML
cat >> "$A/conf/log4j2.properties" <<L4J

# order 72 (B3a): TRACE line "IN-MEMORY FLUSH: Pushing active segment into compaction pipeline" (CompactingMemStore.java:485)
logger.cms.name = org.apache.hadoop.hbase.regionserver.CompactingMemStore
logger.cms.level = TRACE
L4J
export HBASE_CONF_DIR=$A/conf HBASE_LOG_DIR=$A/logs HBASE_PID_DIR=$A/pids HBASE_HEAPSIZE=2g
echo "HBASE_HEAPSIZE=$HBASE_HEAPSIZE HBASE_OPTS=${HBASE_OPTS:-unset}"
cat "$A/conf/hbase-site.xml" | grep '<property>'
"$HB/bin/start-hbase.sh"
for i in $(seq 1 60); do ls "$A"/logs/hbase-*-master-*.log >/dev/null 2>&1 && break; sleep 1; done
ML=$(ls "$A"/logs/hbase-*-master-*.log)
python3 "$LIB/jvm.py" wait-log "$ML" 'Master has completed initialization' --timeout 240 || echo "master not ready"
MPID=$(cat "$A"/pids/hbase-*-master.pid); echo "master pid $MPID"
ps -o args= -p "$MPID" | tr ' ' '\n' | grep -E '^-Xm|UseParallel|UseConcMark|UseG1|UseParNew' | sort | uniq -c
python3 "$LIB/jvm.py" jmx "$MPID" java.lang:type=Memory HeapMemoryUsage > "$A/heap-mxbean.json" 2>&1; tr -d '\n ' < "$A/heap-mxbean.json"; echo
python3 "$LIB/jvm.py" direct "$MPID" > "$A/attach-warmup.json" 2>&1; echo "attach warm-up rc=$?"
mark() { echo "MARK $1 $(date +%s.%N) $(wc -l < "$ML")" | tee -a "$A/marks.txt"; }
TR='IN-MEMORY FLUSH: Pushing active segment into compaction pipeline'
CLS=org.apache.hadoop.hbase.regionserver.NoTagByteBufferChunkKeyValue,org.apache.hadoop.hbase.regionserver.CSLMImmutableSegment,'java.util.concurrent.ConcurrentSkipListMap$Node'
SH() { "$HB/bin/hbase" shell -n "$1" > "$2" 2>&1; echo "shell $(basename "$1") rc=$?"; }
HEAP() { echo "--- live-heap $1/$2 epoch $(date +%s.%N)"; python3 "$LIB/jvm.py" live-heap "$MPID" --classes "$CLS" > "$A/$1/heap-$2.json"; tr -d '\n ' < "$A/$1/heap-$2.json" | cut -c1-600; echo; mark "$1-heap-$2"; }
for spec in "$@"; do
  IFS=: read -r ARM POL FAC ROWS <<< "$spec"
  mkdir -p "$A/$ARM"; echo "=== arm $ARM policy=$POL factor=$FAC rows=$ROWS epoch $(date +%s.%N)"
  mark "$ARM-start"
  if [ "$POL" = NONE ]; then CR="create 'IMF', {NAME => 'info0', IN_MEMORY_COMPACTION => 'NONE'}"
  elif [ "$FAC" = "-" ]; then CR="create 'IMF', {NAME => 'info0', IN_MEMORY_COMPACTION => 'BASIC'}"
  else CR="create 'IMF', {NAME => 'info0', IN_MEMORY_COMPACTION => 'BASIC', CONFIGURATION => {'hbase.memstore.inmemoryflush.threshold.factor' => '$FAC'}}"; fi
  printf "if exists('IMF')\n  disable 'IMF'\n  drop 'IMF'\nend\n%s\ndescribe 'IMF'\nexit\n" "$CR" > "$A/$ARM/create.rb"
  SH "$A/$ARM/create.rb" "$A/$ARM/create.out"; grep -E "IN_MEMORY_COMPACTION|CONFIGURATION|ERROR" "$A/$ARM/create.out" | head -5
  mark "$ARM-created"
  sleep 10
  echo "TRACE before: $(grep -c "$TR" "$ML")" | tee "$A/$ARM/trace-before.txt"
  grep -c 'Store=info0, in-memory flush size threshold' "$ML" > "$A/$ARM/thr-count-before.txt"
  HEAP "$ARM" B
  echo "TRACE before (after B): $(grep -c "$TR" "$ML")" | tee -a "$A/$ARM/trace-before.txt"
  mark "$ARM-pe-start"; t0=$(date +%s.%N)
  "$HB/bin/hbase" pe --nomapred --table=IMF --rows="$ROWS" --valueSize=1000 sequentialWrite 1 > "$A/$ARM/pe.out" 2>&1; rc=$?
  t1=$(date +%s.%N); mark "$ARM-pe-end"
  echo "PE rc=$rc elapsed $(python3 -c "print(round($t1-$t0,2))") s" | tee "$A/$ARM/pe-elapsed.txt"
  grep -E 'Finished|Elapsed|ERROR|Exception|Deleting|Creating table|disabl' "$A/$ARM/pe.out" | grep -v DEBUG | head -8
  sleep 30
  HEAP "$ARM" A1
  sleep 10
  HEAP "$ARM" A2
  echo "TRACE after: $(grep -c "$TR" "$ML")" | tee "$A/$ARM/trace-after.txt"
  grep -c 'Store=info0, in-memory flush size threshold' "$ML" > "$A/$ARM/thr-count-after.txt"
  grep 'Store=info0, in-memory flush size threshold' "$ML" | tail -1 > "$A/$ARM/threshold-line.txt"; cat "$A/$ARM/threshold-line.txt"
  curl -s 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Regions' > "$A/$ARM/jmx-regions.json"; echo "jmx regions rc=$?"
  curl -s 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' > "$A/$ARM/jmx-server.json"; echo "jmx server rc=$?"
  grep -o '"Namespace_default_table_IMF_region_[0-9a-f]*_metric_memStore[A-Za-z]*": [0-9]*' "$A/$ARM/jmx-regions.json"
  sed -n "$(awk -v a="MARK $ARM-start" 'index($0,a)==1{print $4+1}' "$A/marks.txt"),\$p" "$ML" | grep -E "$TR|Dispatching the MemStore|Store=info0|IMF" > "$A/$ARM/log-slice.txt"
  mark "$ARM-end"
done
echo "--- stop epoch $(date +%s.%N)"
"$HB/bin/stop-hbase.sh" > "$A/stop.out" 2>&1; echo "stop rc=$?"
python3 "$LIB/jvm.py" wait-exit "$MPID" --timeout 240
kill -0 "$MPID" 2>/dev/null && { echo "kill -9 leftover $MPID"; kill -9 "$MPID"; }
python3 "$LIB/jvm.py" leftovers --ports 2181,16000,16010,16020,16030 --ignore "cluster-run.sh|chain.sh|tee -a" > "$A/leftovers.json" 2>&1; echo "leftovers rc=$? (0 = clean apart from this script)"
cp "$ML" "$A/master.log.copy"
echo "=== cluster-run.sh $PHASE end $(date '+%F %T %Z') epoch $(date +%s)"
