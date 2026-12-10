#!/usr/bin/env bash
# Cluster tier runner (B3e as amended, A4-A5). One arm per call, on pc75:
#   cluster-run.sh <mode> <arm> <maxAlloc> <rows> [flushSize]
# Pseudo-distributed (ZooKeeper, master, RegionServer JVMs started with hbase-daemon.sh), fresh conf/data per arm.
# Warm-up table t0 (MSLAB disabled for that table) gets WROWS PE rows and is flushed before the baseline B.
# Readings B (baseline), N1 (after the measured PE load, quiesced), F (after flush 'TestTable').
set -uo pipefail
MODE=$1 ARM=$2 KNOB=$3 ROWS=$4 FLUSH=${5:-}
WROWS=${WROWS:-60}
RUN=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc-run1
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS HBASE_HEAPSIZE
H=$RUN/hbase
A=$RUN/cluster/$MODE/$ARM
[ -e "$A" ] && { echo "arm dir $A exists"; exit 2; }
mkdir -p "$A/conf" "$A/logs" "$A/pids"
export HBASE_CONF_DIR=$A/conf HBASE_LOG_DIR=$A/logs HBASE_PID_DIR=$A/pids
R=$A/readings.txt
log() { echo "$(date '+%F %T %Z') epoch=$(date +%s) $*" | tee -a "$A/run.log"; }
rd() { echo "READING $*" | tee -a "$R"; }
SPLITP=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy
CLS='org.apache.hadoop.hbase.regionserver.OnheapChunk,org.apache.hadoop.hbase.regionserver.NoTagByteBufferChunkKeyValue,org.apache.hadoop.hbase.NoTagsKeyValue,org.apache.hadoop.hbase.KeyValue,[B'
MB='Hadoop:service=HBase,name=RegionServer,sub=Server'

# ---- configuration: fresh per arm (every knob written here)
cp "$H/conf/log4j2.properties" "$A/conf/"; cp "$H/conf/hbase-env.sh" "$A/conf/"
cp "$H/conf/regionservers" "$A/conf/" 2>/dev/null || true
EXTRA="<property><name>hbase.hregion.memstore.mslab.max.allocation</name><value>$KNOB</value></property>"
[ -n "$FLUSH" ] && EXTRA="$EXTRA
<property><name>hbase.hregion.memstore.flush.size</name><value>$FLUSH</value></property>"
cat > "$A/conf/hbase-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
<property><name>hbase.cluster.distributed</name><value>true</value></property>
<property><name>hbase.tmp.dir</name><value>$A/tmp</value></property>
<property><name>hbase.rootdir</name><value>file://$A/tmp/hbase</value></property>
<property><name>hbase.zookeeper.property.dataDir</name><value>$A/tmp/zk</value></property>
<property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
<property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
$EXTRA
</configuration>
XML
export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:$A/logs/rs-gc-%p.log"
export HBASE_MASTER_OPTS="-Xms1g -Xmx1g"
export HBASE_ZOOKEEPER_OPTS="-Xms512m -Xmx512m"
export HBASE_SHELL_OPTS="-Xmx1g"
log "ARM $MODE/$ARM maxAlloc=$KNOB rows=$ROWS flush=${FLUSH:-default} wrows=$WROWS RS_OPTS=$HBASE_REGIONSERVER_OPTS"
cp "$A/conf/hbase-site.xml" "$A/hbase-site.used.xml"

stopall() {
  log "stopping daemons"
  for d in regionserver master zookeeper; do
    pf=$A/pids/hbase-$USER-$d.pid
    if [ -f "$pf" ]; then
      p=$(cat "$pf")
      if kill -0 "$p" 2>/dev/null; then
        "$H/bin/hbase-daemon.sh" stop $d >> "$A/run.log" 2>&1 &
        python3 "$LIB/jvm.py" wait-exit "$p" --timeout 120 >> "$A/run.log" 2>&1 || { log "kill -9 $d $p"; kill -9 "$p"; sleep 2; }
        wait
      fi
      rm -f "$pf"
    fi
  done
  log "stopped"
}
trap 'stopall' EXIT
shell() { # rbfile [timeout]
  local f=$1 to=${2:-300}
  timeout "$to" "$H/bin/hbase" shell -n "$f" > "${f%.rb}.out" 2>&1; local rc=$?
  log "shell $(basename "$f") rc=$rc"; return $rc
}
pe() { # out table rows
  local out=$1 t=$2 n=$3
  log "PE start table=$t rows=$n"
  timeout 600 "$H/bin/hbase" pe --nomapred --valueSize=102400 --rows=$n --presplit=0 --table=$t \
    --splitPolicy=$SPLITP sequentialWrite 1 > "$out" 2>&1; local rc=$?
  log "PE end table=$t rc=$rc"; return $rc
}

# ---- start
for d in zookeeper master regionserver; do "$H/bin/hbase-daemon.sh" start $d >> "$A/run.log" 2>&1; done
MLOG=$(ls "$A"/logs/hbase-$USER-master-*.log)
python3 "$LIB/jvm.py" wait-log "$MLOG" 'Master has completed initialization' --timeout 180 > "$A/ready-master.json" 2>&1 || { log "master not ready"; exit 3; }
python3 "$LIB/jvm.py" ready hbase regionserver --timeout 120 > "$A/ready-rs.json" 2>&1 || { log "rs not ready"; exit 3; }
RS=$(cat "$A/pids/hbase-$USER-regionserver.pid")
RLOG=$(ls "$A"/logs/hbase-$USER-regionserver-*.log 2>/dev/null)
[ -n "$RLOG" ] || { log "RS log not found"; exit 3; }
log "ready; RS pid $RS"
/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd "$RS" VM.flags > "$A/rs-vmflags.txt" 2>&1
HOSTF=$(hostname -f)
curl -s "http://$HOSTF:16030/conf" > "$A/rs-conf.xml" || curl -s "http://localhost:16030/conf" > "$A/rs-conf.xml"
grep -E 'MemStoreChunkPool|poolSizePercentage' "$RLOG" > "$A/rs-chunkpool-lines.txt" || true

cat > "$A/create.rb" <<RB
create 't0', {NAME=>'info0', CONFIGURATION=>{'hbase.hregion.memstore.mslab.enabled'=>'false'}}, {SPLIT_POLICY=>'$SPLITP'}
create 'TestTable', {NAME=>'info0'}, {SPLIT_POLICY=>'$SPLITP'}
describe 't0'
describe 'TestTable'
exit
RB
shell "$A/create.rb" || exit 4
enc() { ls "$A/tmp/hbase/data/default/$1" | grep -v '^\.' | head -1; }
E0=$(enc t0) ET=$(enc TestTable)
rd "regions t0=$E0 TestTable=$ET"
# ---- warm-up (A4): discarded PE load into t0 (MSLAB off for t0), then flush t0
pe "$A/pe-t0.out" t0 "$WROWS"
printf "flush 't0'\nexit\n" > "$A/flush0.rb"; shell "$A/flush0.rb"
python3 "$LIB/jvm.py" jmx "$RS" "$MB" memStoreSize > "$A/jmx-warmup.json" 2>&1   # starts the local JMX agent before any baseline
sleep 20
fl() { grep 'Finished flush of' "$RLOG" | grep -c "for $1 in" ; }
reading() { # label
  python3 "$LIB/jvm.py" live-heap "$RS" --classes "$CLS" --top 40 > "$A/live-$1.json" 2> "$A/live-$1.err"
  python3 "$LIB/jvm.py" jmx "$RS" "$MB" memStoreSize memStoreHeapSize memStoreOffHeapSize > "$A/jmx-$1.json" 2>&1
  rd "label=$1 epoch=$(date +%s) flushes_t0=$(fl "$E0") flushes_TestTable=$(fl "$ET") rs_alive=$(kill -0 "$RS" 2>/dev/null && echo 1 || echo 0)"
}
reading B
# ---- measured load; memStoreSize sampled every 1 s for 90 s (recorded only)
python3 "$LIB/jvm.py" poll "$RS" 1000 90 "$MB#memStoreSize" > "$A/poll-memstore.tsv" 2> "$A/poll-memstore.err" &
POLL=$!
pe "$A/pe-TestTable.out" TestTable "$ROWS"
wait $POLL
sleep 5
reading N1
printf "flush 'TestTable'\nexit\n" > "$A/flush1.rb"; shell "$A/flush1.rb"
sleep 30
reading F
grep 'Finished flush of' "$RLOG" > "$A/rs-flush-lines.txt" || true
du -sb "$A/tmp/hbase/data/default/TestTable" "$A/tmp/hbase/WALs" "$A/tmp/hbase/oldWALs" > "$A/du.txt" 2>&1
log "ARM DONE"
