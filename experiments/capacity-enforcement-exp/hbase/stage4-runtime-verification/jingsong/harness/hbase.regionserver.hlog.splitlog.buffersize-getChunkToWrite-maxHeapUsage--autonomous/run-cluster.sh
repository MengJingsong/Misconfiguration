#!/bin/bash
# o110 cluster tier (B3 as amended A5-A9). Runs ON pc72, one run per call.
# Usage: run-cluster.sh <phase: instcheck|run1> <RUNID> <bufferBytes> <bounded true|false> <rowsPerClient> <clients> <valueSize>
# One run = reset -> start ZK/master/RS -> PE randomWrite -> pre-kill checks -> kill -9 RS -> set buffersize
#           -> restart RS -> 1 s histogram sampler through the split -> stop everything.
set -uo pipefail
PHASE=${1:?phase}; RID=${2:?run}; CAP=${3:?cap}; BOUNDED=${4:?bounded}; ROWS=${5:?rows}; CL=${6:?clients}; VS=${7:?valueSize}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
unset HADOOP_HOME
RUN=/mydata/jingsong-s4-hbase/hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage-run1
H=$RUN/hbase
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
OUT=$RUN/cluster-$PHASE/$RID
D=$RUN/data            # rootdir, tmp, zk (deleted per run)
mkdir -p "$OUT"
exec > >(tee -a "$OUT/run.log") 2>&1
export HBASE_CONF_DIR=$RUN/conf HBASE_LOG_DIR=$OUT/logs HBASE_PID_DIR=$RUN/pids HBASE_HEAPSIZE=1G
export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:$OUT/logs/rs-gc-RS.log"
JCMD=$JAVA_HOME/bin/jcmd
ts() { date +%s.%N; }
log() { echo "== $(date -u +%FT%T.%3NZ) [$(ts)] $*"; }
pidof_d() { cat "$HBASE_PID_DIR/hbase-$USER-$1.pid" 2>/dev/null; }
stop_all() {
  for d in regionserver master zookeeper; do
    p=$(pidof_d $d)
    if [ -n "$p" ] && kill -0 "$p" 2>/dev/null; then
      log "stop $d pid=$p"
      timeout 150 "$H/bin/hbase-daemon.sh" stop $d >/dev/null 2>&1
      python3 "$LIB/jvm.py" wait-exit "$p" --timeout 60 >/dev/null 2>&1 || { log "kill -9 own $d pid=$p"; kill -9 "$p"; sleep 2; }
    fi
  done
}
log "run-cluster.sh phase=$PHASE run=$RID cap=$CAP bounded=$BOUNDED rows=$ROWS clients=$CL valueSize=$VS host=$(hostname)"

# ---- 1. reset
stop_all
rm -rf "${D:?}" "${HBASE_PID_DIR:?}"; mkdir -p "$D" "$HBASE_PID_DIR" "$OUT/logs"
rm -rf "$RUN/conf"; cp -r "$H/conf" "$RUN/conf"
cat > "$RUN/conf/hbase-site.xml" <<EOF
<?xml version="1.0"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.tmp.dir</name><value>$D/tmp</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/hbase</value></property>
  <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$D/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.regionserver.hlog.blocksize</name><value>1073741824</value></property>
  <property><name>hbase.regionserver.logroll.multiplier</name><value>0.95</value></property>
  <property><name>hbase.hregion.memstore.flush.size</name><value>268435456</value></property>
  <property><name>hbase.regionserver.optionalcacheflushinterval</name><value>0</value></property>
  <property><name>hbase.regionserver.wal.max.splitters</name><value>1</value></property>
  <property><name>hbase.split.writer.creation.bounded</name><value>$BOUNDED</value></property>
  <property><name>hbase.regionserver.hlog.splitlog.writer.threads</name><value>3</value></property>
</configuration>
EOF
printf '\nlogger.o110eb.name = org.apache.hadoop.hbase.wal.EntryBuffers\nlogger.o110eb.level = DEBUG\n' >> "$RUN/conf/log4j2.properties"
cp "$RUN/conf/hbase-site.xml" "$OUT/hbase-site.start.xml"
ss -ltn | grep -E ':(2181|16000|16010|16020|16030) ' && { log "PORT BUSY"; exit 2; }

# ---- 2. start
for d in zookeeper master regionserver; do "$H/bin/hbase-daemon.sh" start $d; sleep 2; done
ML=$(ls "$OUT"/logs/hbase-*-master-*.log)
for i in $(seq 1 120); do grep -q "Master has completed initialization" "$ML" && break; sleep 1; done
grep -q "Master has completed initialization" "$ML" || { log "MASTER NOT READY"; stop_all; exit 3; }
log "master ready; RS pid=$(pidof_d regionserver)"
echo "status 'simple'" | "$H/bin/hbase" shell -n > "$OUT/status-start.txt" 2>&1
grep -E "live servers|dead servers" "$OUT/status-start.txt"

# ---- 3. write (PE randomWrite, one Put per RPC)
log "PE start"
"$H/bin/hbase" pe --nomapred --presplit=8 --valueSize=$VS --rows=$ROWS --autoFlush=true randomWrite $CL > "$OUT/pe.log" 2>&1
log "PE exit $?"
grep -E "Finished class|Summary of timings|Exception" "$OUT/pe.log" | tail -12

# ---- 4. pre-kill checks
RSPID=$(pidof_d regionserver)
curl -s "http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server" > "$OUT/rs-jmx-prekill.json"
python3 - "$OUT/rs-jmx-prekill.json" <<'PY'
import json,sys
b=json.load(open(sys.argv[1]))["beans"][0]
print("prekill jmx", {k:b.get(k) for k in ("memStoreSize","storeFileCount","regionCount","walFileCount","walFileSize","flushedCellsCount","totalRequestCount")})
PY
ls -la "$D"/hbase/WALs/*/ > "$OUT/wals-prekill.txt" 2>&1; cat "$OUT/wals-prekill.txt"
find "$D/hbase/data/default/TestTable" -path '*/info0/*' -type f > "$OUT/hfiles-prekill.txt"; echo "hfiles-prekill=$(wc -l < "$OUT/hfiles-prekill.txt")"
grep -c "Rolled WAL\|Rolling WAL\|rollWriter" "$OUT"/logs/hbase-*-regionserver-*.log > "$OUT/rolls-prekill.txt"; echo "roll-lines=$(cat "$OUT/rolls-prekill.txt")"

# ---- 5. kill -9 the RS (own pid only), set the knob, restart RS
WRAP=$(ps -o ppid= -p "$RSPID" | tr -d ' ')
log "kill -9 RS pid=$RSPID (hbase-daemon.sh wrapper pid=$WRAP)"
kill -9 "$RSPID"
python3 "$LIB/jvm.py" wait-exit "$RSPID" --timeout 30
# the shipped wrapper's cleanAfterRun (rm pid file, zkcli delete of the dead RS znode) must finish before the
# restart, or it removes the NEW RS's pid file (pre-freeze instcheck I3)
for i in $(seq 1 120); do kill -0 "$WRAP" 2>/dev/null || break; sleep 0.5; done
kill -0 "$WRAP" 2>/dev/null && { log "WRAPPER STILL ALIVE"; }
log "wrapper gone; znode/pid cleanup done"
rm -f "$HBASE_PID_DIR/hbase-$USER-regionserver.pid"
sed -i "s#</configuration>#  <property><name>hbase.regionserver.hlog.splitlog.buffersize</name><value>$CAP</value></property>\n</configuration>#" "$RUN/conf/hbase-site.xml"
cp "$RUN/conf/hbase-site.xml" "$OUT/hbase-site.split.xml"
RL=$(ls "$OUT"/logs/hbase-*-regionserver-*.log)
OFF=$(stat -c %s "$RL"); echo "$OFF" > "$OUT/rslog-offset-at-restart.txt"
export HBASE_REGIONSERVER_OPTS="${HBASE_REGIONSERVER_OPTS/rs-gc-RS.log/rs-gc-RS2.log}"
log "restart RS"
"$H/bin/hbase-daemon.sh" start regionserver
sleep 1; NP=$(pidof_d regionserver); log "new RS pid=$NP"
[ -n "$NP" ] || { log "NO NEW RS PID"; stop_all; exit 4; }

# ---- 6. sampler: one live histogram per iteration; user-WAL Splitting/Processed counts before/after it
S=$OUT/hist.txt; : > "$S"
cnt() { tail -c +$((OFF+1)) "$RL" | grep -E "$1" | grep -vc '\.meta'; }
T0=$(date +%s); post=0; extra=0
while kill -0 "$NP" 2>/dev/null; do
  pre=$(cnt 'wal\.WALSplitter.*Splitting .*, size=')
  t1=$(ts)
  hist=$($JCMD "$NP" GC.class_histogram 2>&1)
  t2=$(ts)
  post=$(cnt 'Processed [0-9]+ edits across')
  echo "SAMPLE t1=$t1 t2=$t2 splitPre=$pre processedPost=$post"
  # keep the whole histogram's Total line (never cut it); a failed attach prints NOHIST + its first lines
  if echo "$hist" | grep -q '^Total'; then
    echo "$hist" | grep -E ' org\.apache\.hadoop\.hbase\.KeyValue$| org\.apache\.hadoop\.hbase\.wal\.WALKeyImpl$| \[B$|^Total'
  else
    echo "NOHIST $(echo "$hist" | head -3 | tr '\n' ' ')"
  fi
  if [ "$post" -ge 1 ]; then extra=$((extra+1)); [ $extra -ge 2 ] && break; fi
  [ $(( $(date +%s) - T0 )) -gt 900 ] && { echo "SAMPLER TIMEOUT"; break; }
  sleep 0.2
done >> "$S"
log "sampler done: $(grep -c '^SAMPLE' "$S") samples"
tail -c +$((OFF+1)) "$RL" > "$OUT/rs-after-restart.log"
grep -E "WALSplitter.*Splitting |Processed [0-9]+ edits|Used [0-9]+ bytes of buffered edits|split writer threads finished|Instantiating WALProvider|WALSplitter.*Exception|ERROR" "$OUT/rs-after-restart.log" > "$OUT/split-lines.txt"
grep -E "Processed [0-9]+ edits" "$OUT/split-lines.txt"
echo "used-lines=$(grep -c 'Used [0-9]* bytes of buffered edits' "$OUT/split-lines.txt")"
grep -E "Instantiating WALProvider|WALProvider" "$OUT"/logs/hbase-*-regionserver-*.log | head -2 > "$OUT/walprovider.txt"
"$JAVA_HOME/bin/jinfo" -flag MaxHeapSize "$NP" > "$OUT/rs-maxheap.txt" 2>&1; cat "$OUT/rs-maxheap.txt"
"$JAVA_HOME/bin/jcmd" "$NP" VM.flags > "$OUT/rs-vmflags.txt" 2>&1

# ---- 7. stop everything
stop_all
du -sh "$D" | tee "$OUT/data-du.txt"
rm -rf "${D:?}"
ps -eo user,pid,comm | awk '$3=="java"' > "$OUT/java-after.txt"; echo "java-after: $(wc -l < "$OUT/java-after.txt")"
log "done"
