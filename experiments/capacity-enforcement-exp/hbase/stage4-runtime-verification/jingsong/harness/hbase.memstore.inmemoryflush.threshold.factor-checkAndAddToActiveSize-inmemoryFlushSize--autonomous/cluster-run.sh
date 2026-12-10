#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A9, 2026-12-10), order 71,
# hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous.
# Runs ON the node (pc99). Usage: cluster-run.sh <phase> <N> [replay]
#   phase = instcheck | main  (output under $R/cluster/<phase>/); N = puts per table (frozen: 50000)
# ONE standalone boot (HMaster JVM with the in-process RegionServer and ZooKeeper, as filed), default ports,
# local filesystem, HBASE_HEAPSIZE=4G (as filed), HBASE_OPTS unset (bin/hbase adds CMS on JDK 8).
# Tables in the filed order t_none, t_def, t_f001, t_f005, t_f010, then t_pc; then (replay) the optional
# WAL-replay step B3e.4 on t_f001. Per table: L_pre -> create -> regions -> L0 -> load -> sleep 10 -> L1 ->
# wait until 65 s after the load end (A6: region metrics refresh every 45 s, /jmx cache 10 s) -> /jmx -> L2 ->
# heap_info -> flush, disable, drop.
# 'MARK <name> <epoch> <log line count>' lines go to marks.txt; the analyzer slices the log by them.
set -uo pipefail
PHASE=${1:?phase}; N=${2:?N}; REPLAY=${3:-}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS
R=/mydata/jingsong-s4-hbase/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-run1
H=$R/harness; HB=$R/hbase; LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
A=$R/cluster/$PHASE
[ -e "$A" ] && { echo "$A exists"; exit 2; }
mkdir -p "$A"/{conf,logs,pids,tmp,zk,data}
exec > >(tee -a "$A/cluster-run.log") 2>&1
echo "=== cluster-run.sh $PHASE N=$N replay=${REPLAY:-no} start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o71 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o71"; exit 3; }
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
J=$(ps -eo user,comm | awk -v u="$USER" '$1==u && $2=="java"'); if [ -n "$J" ]; then echo "java of $USER running before start"; ps -u "$USER" -o pid,cmd; exit 3; fi
ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b' && { echo "port busy"; exit 3; }
[ -x "$HB/bin/hbase" ] || { cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$HB" || exit 3; }
cp "$HB"/conf/* "$A/conf/"
cat > "$A/conf/hbase-site.xml" <<XML
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
  <!-- B3a as filed (literal run path for \$RUN) -->
  <property><name>hbase.cluster.distributed</name><value>false</value></property>
  <property><name>hbase.rootdir</name><value>file://$A/data/hbase</value></property>
  <property><name>hbase.tmp.dir</name><value>$A/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$A/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
</configuration>
XML
cat >> "$A/conf/log4j2.properties" <<L4J

# order 71, B3a as filed
logger.cms.name = org.apache.hadoop.hbase.regionserver.CompactingMemStore
logger.cms.level = TRACE
logger.cpl.name = org.apache.hadoop.hbase.regionserver.CompactionPipeline
logger.cpl.level = DEBUG
L4J
export HBASE_CONF_DIR=$A/conf HBASE_LOG_DIR=$A/logs HBASE_PID_DIR=$A/pids HBASE_HEAPSIZE=4G
echo "HBASE_HEAPSIZE=$HBASE_HEAPSIZE HBASE_OPTS=${HBASE_OPTS:-unset}"
cat "$A/conf/hbase-site.xml" | grep -E '<name>'; tail -6 "$A/conf/log4j2.properties"
"$HB/bin/start-hbase.sh" --config "$A/conf"
for i in $(seq 1 60); do ls "$A"/logs/hbase-*-master-*.log >/dev/null 2>&1 && break; sleep 1; done
ML=$(ls "$A"/logs/hbase-*-master-*.log)
mark() { echo "MARK $1 $(date +%s.%N) $(wc -l < "$ML")" | tee -a "$A/marks.txt"; }
python3 "$LIB/jvm.py" wait-log "$ML" 'Master has completed initialization' --timeout 300 || echo "master not ready"
MPID=$(cat "$A"/pids/hbase-*-master.pid)
echo "pid master(standalone)=$MPID"
ps -o args= -p "$MPID" | tr ' ' '\n' | grep -E '^-Xm|UseParallel|UseConcMark|UseG1' | sort -u
mark started
SH() { "$HB/bin/hbase" --config "$A/conf" shell -n "$1" > "$A/shell-$2.out" 2>&1; local rc=$?; echo "--- shell $2 rc=$rc epoch $(date +%s.%N)"; grep -E 'LOADED|LOAD-TIME|REGION|ERROR|DONE' "$A/shell-$2.out" | head -5; }
JCMD=/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd
spec() { case $1 in
  t_none) echo "create 't_none', {NAME => 'f', IN_MEMORY_COMPACTION => 'NONE'}";;
  t_def)  echo "create 't_def',  {NAME => 'f', IN_MEMORY_COMPACTION => 'BASIC'}";;
  t_f001) echo "create 't_f001', {NAME => 'f', IN_MEMORY_COMPACTION => 'BASIC', CONFIGURATION => {'hbase.memstore.inmemoryflush.threshold.factor' => '0.01'}}";;
  t_f005) echo "create 't_f005', {NAME => 'f', IN_MEMORY_COMPACTION => 'BASIC', CONFIGURATION => {'hbase.memstore.inmemoryflush.threshold.factor' => '0.05'}}";;
  t_f010) echo "create 't_f010', {NAME => 'f', IN_MEMORY_COMPACTION => 'BASIC', CONFIGURATION => {'hbase.memstore.inmemoryflush.threshold.factor' => '0.10'}}";;
  t_pc)   echo "create 't_pc', {NAME => 'f', IN_MEMORY_COMPACTION => 'BASIC'}, MEMSTORE_FLUSHSIZE => '16777216'";;
esac; }
table() {   # $1 = table, $2 = label
  local t=$1 l=$2
  printf '%s\nputs "CREATE-DONE"\nexit\n' "$(spec "$t")" > "$A/ddl-create-$l.rb"
  printf "flush '%s'\ndisable '%s'\ndrop '%s'\nputs \"DROP-DONE\"\nexit\n" "$t" "$t" "$t" > "$A/ddl-drop-$l.rb"
  echo "##### table $t ($l) $(date '+%T')"
  mark "pre-$l"
  SH "$A/ddl-create-$l.rb" "create-$l"
  TABLE=$t SH "$H/regions.rb" "regions-$l"
  grep '^REGION ' "$A/shell-regions-$l.out" > "$A/regions-$l.txt"
  mark "created-$l"
  TABLE=$t N=$N SH "$H/load.rb" "load-$l"
  local tend; tend=$(date +%s)
  mark "loaded-$l"
  sleep 10
  mark "settled-$l"
  while [ $(( $(date +%s) - tend )) -lt 65 ]; do sleep 1; done
  python3 "$LIB/jvm.py" http-jmx http://localhost:16010/jmx 'Hadoop:service=HBase,name=RegionServer,sub=Regions' > "$A/jmx-regions-$l.json" 2>&1
  echo "jmx rc=$? memStoreSize keys: $(grep -o "table_${t}_region_[0-9a-f]*_metric_memStoreSize\"[^,]*" "$A/jmx-regions-$l.json" | head -2)"
  mark "jmx-$l"
  $JCMD "$MPID" GC.heap_info > "$A/heapinfo-$l.txt" 2>&1
  if [ "$l" != "replay" ]; then SH "$A/ddl-drop-$l.rb" "drop-$l"; mark "dropped-$l"; fi
}
for t in t_none t_def t_f001 t_f005 t_f010 t_pc; do table "$t" "$t"; done
if [ -n "$REPLAY" ]; then
  echo "##### optional WAL-replay step (B3e.4)"
  table t_f001 replay
  ENC=$(awk '{print $3}' "$A/regions-replay.txt" | head -1); echo "replay region $ENC"
  mark "prekill-replay"
  echo "--- kill -9 $MPID epoch $(date +%s.%N)"; kill -9 "$MPID"
  python3 "$LIB/jvm.py" wait-exit "$MPID" --timeout 60
  sleep 2
  "$HB/bin/start-hbase.sh" --config "$A/conf"
  sleep 5
  MPID=$(cat "$A"/pids/hbase-*-master.pid); echo "pid master after restart=$MPID"
  python3 "$LIB/jvm.py" wait-log "$ML" "Finished flush of .*$ENC" --timeout 600 || echo "no post-replay flush of $ENC within 600 s"
  grep -c "Replaying edits from .*$ENC" "$ML" | sed 's/^/replaying-edits lines for region: /'
  mark "reopened-replay"
  TABLE=t_f001 N=100 START=$N SH "$H/load.rb" "load-replay-plus100"
  sleep 10
  mark "plus100-replay"
  SH "$A/ddl-drop-replay.rb" "drop-replay"; mark "dropped-replay"
fi
echo "--- stop epoch $(date +%s.%N)"
"$HB/bin/stop-hbase.sh" --config "$A/conf" > "$A/stop-hbase.out" 2>&1; echo "stop-hbase rc=$?"
python3 "$LIB/jvm.py" wait-exit "$MPID" --timeout 180
kill -0 "$MPID" 2>/dev/null && { echo "kill leftover $MPID"; kill "$MPID"; sleep 10; kill -0 "$MPID" 2>/dev/null && kill -9 "$MPID"; }
sleep 3
python3 "$LIB/jvm.py" leftovers --ports 2181,16000,16010,16020,16030 --ignore "cluster-run.sh|chain.sh|tee -a" > "$A/leftovers.json" 2>&1; echo "leftovers rc=$? (0 = clean apart from this script)"
grep -E 'in-memory flush size threshold|IN-MEMORY FLUSH|flattened|Suffix data size|Finished flush of|Replaying edits from|FLUSHING TO DISK' "$ML" > "$A/key-lines.txt"
cp "$ML" "$A/master.log.copy"
echo "=== cluster-run.sh $PHASE end $(date '+%F %T %Z') epoch $(date +%s)"
