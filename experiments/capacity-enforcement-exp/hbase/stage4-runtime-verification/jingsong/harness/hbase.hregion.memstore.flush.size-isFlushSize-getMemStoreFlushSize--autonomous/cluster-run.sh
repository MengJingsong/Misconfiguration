#!/usr/bin/env bash
# Cluster tier (B3 as amended A6-A9, 2026-12-10), order 77,
# hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize--autonomous.
# Runs ON the node (pc72). Usage: cluster-run.sh <phase> <arm-spec> [<arm-spec> ...]
#   phase    = instcheck | main  (output under $R/cluster/<phase>/<arm>/)
#   arm-spec = <label>:<F bytes | default>:<rows>
# Per arm (B3e): fresh data dirs, conf with F (key omitted for 'default'), pseudo-distributed on local FS (ZK, master, RS
# JVMs via hbase-daemon.sh; RS -Xms2g -Xmx2g, G1 for all, HBASE_HEAPSIZE=1g), non-default ports 22181/26000/26010/26020/26030,
# chunk pool max 0.0, metrics period 1 s; create TestTable (COMPACTION_ENABLED false, DisabledRegionSplitPolicy);
# samplers M1 (measure-lib poll, 1 s, sub=Server memStoreHeapSize/memStoreOffHeapSize/blockedRequestCount/flushQueueLength),
# M3 (measure-lib live-heap every 10 s, OnheapChunk instances), M4 (jstat -gc 1000, recorded only);
# PE sequentialWrite 1 (--rows, --valueSize=1000, same split policy); 60 s tail; stop samplers; M2 RS log slice; M5 disk;
# stop all daemons; wait for each JVM to exit. 'MARK <name> <epoch> <RS log lines>' -> marks.txt.
set -uo pipefail
PHASE=${1:?phase}; shift
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize-run1
H=$R/harness; HB=$R/hbase; LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
P=$R/cluster/$PHASE; mkdir -p "$P"
exec > >(tee -a "$P/cluster-run.log") 2>&1
echo "=== cluster-run.sh $PHASE $* start $(date '+%F %T %Z') epoch $(date +%s) UTC $(date -u '+%T') host $(hostname -s)"
grep -q ' o77 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o77"; exit 3; }
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
[ -x "$HB/bin/hbase" ] || { cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$HB" || exit 3; }
PORTS='22181|26000|26010|26020|26030'
for spec in "$@"; do
  IFS=: read -r ARM F ROWS <<< "$spec"
  A=$P/$ARM; [ -e "$A" ] && { echo "$A exists"; exit 2; }
  mkdir -p "$A"/{conf,logs,pids,data}; echo "$ARM $F $ROWS" > "$A/spec.txt"
  echo "=== arm $ARM F=$F rows=$ROWS epoch $(date +%s.%N) $(date '+%T %Z') UTC $(date -u '+%T')"
  J=$(ps -eo user,comm | awk -v u="$USER" '$1==u && $2=="java"'); [ -n "$J" ] && { echo "java of $USER running before arm"; ps -u "$USER" -o pid,cmd; exit 3; }
  ss -ltn | grep -E ":($PORTS)\b" && { echo "port busy"; exit 3; }
  cp "$HB"/conf/* "$A/conf/"
  D=$A/data
  if [ "$F" = default ]; then FL="<!-- hbase.hregion.memstore.flush.size: not set (shipped default) -->"
  else FL="<property><name>hbase.hregion.memstore.flush.size</name><value>$F</value></property>"; fi
  cat > "$A/conf/hbase-site.xml" <<XML
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/hbase</value></property>
  <property><name>hbase.wal.dir</name><value>file://$D/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$D/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$D/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.zookeeper.property.clientPort</name><value>22181</value></property>
  <property><name>hbase.master.port</name><value>26000</value></property>
  <property><name>hbase.master.info.port</name><value>26010</value></property>
  <property><name>hbase.regionserver.port</name><value>26020</value></property>
  <property><name>hbase.regionserver.info.port</name><value>26030</value></property>
  <property><name>hbase.regionserver.metrics.period</name><value>1000</value></property>
  <property><name>hbase.hregion.memstore.chunkpool.maxsize</name><value>0.0</value></property>
  <property><name>hbase.hregion.memstore.block.multiplier</name><value>4</value></property>
  $FL
</configuration>
XML
  export HBASE_CONF_DIR=$A/conf HBASE_LOG_DIR=$A/logs HBASE_PID_DIR=$A/pids HBASE_HEAPSIZE=1g
  export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g" HBASE_OPTS="-XX:+UseG1GC" HBASE_MANAGES_ZK=true
  grep -E '<property>|<!--' "$A/conf/hbase-site.xml" | grep -E 'flush|chunkpool|multiplier|period' 
  for d in zookeeper master regionserver; do "$HB/bin/hbase-daemon.sh" start $d; done
  for i in $(seq 1 60); do ls "$A"/logs/hbase-*-regionserver-*.log >/dev/null 2>&1 && ls "$A"/logs/hbase-*-master-*.log >/dev/null 2>&1 && break; sleep 1; done
  ML=$(ls "$A"/logs/hbase-*-master-*.log); RL=$(ls "$A"/logs/hbase-*-regionserver-*.log)
  python3 "$LIB/jvm.py" wait-log "$ML" 'Master has completed initialization' --timeout 240 || echo "master not ready"
  MPID=$(cat "$A"/pids/hbase-*-master.pid); RPID=$(cat "$A"/pids/hbase-*-regionserver.pid); ZPID=$(cat "$A"/pids/hbase-*-zookeeper.pid)
  echo "pids master $MPID rs $RPID zk $ZPID"
  ps -o args= -p "$RPID" | tr ' ' '\n' | grep -E '^-Xm|UseG1|UseConcMark|UseParallel' | sort | uniq -c
  python3 "$LIB/jvm.py" jmx "$RPID" java.lang:type=Memory HeapMemoryUsage > "$A/rs-heap-mxbean.json" 2>&1; tr -d '\n ' < "$A/rs-heap-mxbean.json"; echo
  mark() { echo "MARK $1 $(date +%s.%N) $(wc -l < "$RL")" | tee -a "$A/marks.txt"; }
  printf "create 'TestTable', {NAME => 'info0'}, {COMPACTION_ENABLED => false, SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}\ndescribe 'TestTable'\nexit\n" > "$A/create.rb"
  "$HB/bin/hbase" shell -n "$A/create.rb" > "$A/create.out" 2>&1; echo "shell create rc=$?"
  grep -E "^\{NAME|COMPACTION_ENABLED|SPLIT_POLICY|ERROR" "$A/create.out" | grep -v "^create" | head -5
  sleep 5
  ENC=$(ls "$D/hbase/data/default/TestTable/" | grep -E '^[0-9a-f]{32}$'); echo "TestTable region $ENC" | tee "$A/region.txt"
  python3 "$LIB/jvm.py" jmx "$RPID" 'Hadoop:service=HBase,name=RegionServer,sub=Server' memStoreHeapSize > "$A/jmx-warmup.json" 2>&1; echo "jmx warm-up rc=$?"
  mark "$ARM-samplers-start"
  python3 "$LIB/jvm.py" poll "$RPID" 1000 1800 'Hadoop:service=HBase,name=RegionServer,sub=Server#memStoreHeapSize' \
    'Hadoop:service=HBase,name=RegionServer,sub=Server#memStoreOffHeapSize' 'Hadoop:service=HBase,name=RegionServer,sub=Server#blockedRequestCount' \
    'Hadoop:service=HBase,name=RegionServer,sub=Server#flushQueueLength' > "$A/m1-poll.tsv" 2> "$A/m1-poll.err" &
  M1=$!
  rm -f "$A/m3.stop"
  ( n=0; while [ ! -e "$A/m3.stop" ]; do n=$((n+1)); python3 "$LIB/jvm.py" live-heap "$RPID" --classes org.apache.hadoop.hbase.regionserver.OnheapChunk > "$A/m3-$(printf %03d $n).json" 2>&1; for s in 1 2 3 4 5 6 7 8 9 10; do [ -e "$A/m3.stop" ] && break; sleep 1; done; done ) &
  M3=$!
  jstat -gc "$RPID" 1000 > "$A/m4-jstat.txt" 2>&1 &
  M4=$!
  sleep 3
  mark "$ARM-pe-start"; t0=$(date +%s.%N)
  "$HB/bin/hbase" pe --nomapred --rows="$ROWS" --valueSize=1000 --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy sequentialWrite 1 > "$A/pe.out" 2>&1; rc=$?
  t1=$(date +%s.%N); mark "$ARM-pe-end"
  echo "PE rc=$rc elapsed $(python3 -c "print(round($t1-$t0,2))") s" | tee "$A/pe-elapsed.txt"
  grep -E 'Finished |Elapsed|ERROR|Exception|recreated|Creating table|Deleting' "$A/pe.out" | grep -v DEBUG | head -8
  sleep 60
  mark "$ARM-tail-end"
  touch "$A/m3.stop"; wait "$M3"; kill "$M1" "$M4" 2>/dev/null; wait "$M1" "$M4" 2>/dev/null
  mark "$ARM-samplers-stopped"
  S=$(awk -v a="MARK $ARM-samplers-start" 'index($0,a)==1{print $4+1}' "$A/marks.txt")
  E=$(awk -v a="MARK $ARM-samplers-stopped" 'index($0,a)==1{print $4}' "$A/marks.txt")
  sed -n "${S},${E}p" "$RL" > "$A/rslog-window.log"
  grep -E "Flushing $ENC|Finished flush of.* for $ENC |global|Too many WALs|too busy|too many store files|Table will be recreated" "$A/rslog-window.log" > "$A/m2-lines.txt"
  echo "M2: Finished flush lines for TestTable in window: $(grep -c "Finished flush of.* for $ENC " "$A/m2-lines.txt")"
  ls -l "$D/hbase/data/default/TestTable/$ENC/info0/" > "$A/m5-hfiles.txt" 2>&1
  du -sb "$D/hbase" "$D/wal" > "$A/m5-du.txt" 2>&1; cat "$A/m5-du.txt"
  ls -1 "$D/wal"/*/ 2>/dev/null | wc -l | sed 's/^/WAL files: /' | tee -a "$A/m5-du.txt"
  curl -s 'http://localhost:26030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Regions' > "$A/jmx-regions.json"
  mark "$ARM-stop"
  "$HB/bin/hbase" master stop --shutDownCluster > "$A/stop.out" 2>&1; echo "master stop rc=$?"
  python3 "$LIB/jvm.py" wait-exit "$RPID" --timeout 240; python3 "$LIB/jvm.py" wait-exit "$MPID" --timeout 240
  "$HB/bin/hbase-daemon.sh" stop zookeeper; python3 "$LIB/jvm.py" wait-exit "$ZPID" --timeout 120
  for p in $RPID $MPID $ZPID; do kill -0 "$p" 2>/dev/null && { echo "kill -9 leftover $p"; kill -9 "$p"; }; done
  cp "$RL" "$A/rs.log.copy"
  python3 "$LIB/jvm.py" leftovers --ports 22181,26000,26010,26020,26030 --ignore "cluster-run.sh|chain.sh|tee -a" > "$A/leftovers.json" 2>&1; echo "leftovers rc=$? (0 = clean apart from this script)"
  echo "=== arm $ARM end epoch $(date +%s)"
done
echo "=== cluster-run.sh $PHASE end $(date '+%F %T %Z') epoch $(date +%s)"
