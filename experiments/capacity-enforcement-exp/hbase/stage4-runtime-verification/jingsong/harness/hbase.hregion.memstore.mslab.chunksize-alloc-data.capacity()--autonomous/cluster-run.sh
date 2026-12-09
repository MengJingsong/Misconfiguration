#!/usr/bin/env bash
# Cluster tier runner (B3e as amended, A5-A7). One arm per call, on pc91:
#   cluster-run.sh <mode> <arm> <kind> <C> [NCELLS] [T2FLUSH]
#   kind C1  : sizing arm  (chunksize=C, max.allocation=32768, chunkpool.maxsize=0.0; t0 warm-up, t1 no-flush, t2 flush-size control)
#   kind C2  : edge arm    (chunksize=C, max.allocation=C, pool default; control put L=C-1000, trigger put L=C-2)
#   kind C2CTL: edge control (chunksize=C, max.allocation default 262144; same puts)
set -uo pipefail
MODE=$1 ARM=$2 KIND=$3 C=$4 NCELLS=${5:-65536} T2FLUSH=${6:-16777216}
RUN=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity-run1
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
HOSTF=$(hostname -f)

# ---- configuration: fresh per arm (every knob reset), A5
cp "$H/conf/log4j2.properties" "$A/conf/"; cp "$H/conf/hbase-env.sh" "$A/conf/"
cp "$H/conf/regionservers" "$A/conf/" 2>/dev/null || true
EXTRA=""
case $KIND in
  C1) EXTRA="<property><name>hbase.hregion.memstore.mslab.max.allocation</name><value>32768</value></property>
<property><name>hbase.hregion.memstore.chunkpool.maxsize</name><value>0.0</value></property>" ;;
  C2) EXTRA="<property><name>hbase.hregion.memstore.mslab.max.allocation</name><value>$C</value></property>" ;;
  C2CTL) EXTRA="" ;;
esac
cat > "$A/conf/hbase-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
<property><name>hbase.cluster.distributed</name><value>true</value></property>
<property><name>hbase.tmp.dir</name><value>$A/tmp</value></property>
<property><name>hbase.rootdir</name><value>file://$A/tmp/hbase</value></property>
<property><name>hbase.zookeeper.property.dataDir</name><value>$A/tmp/zk</value></property>
<property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
<property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
<property><name>hbase.regionserver.optionalcacheflushinterval</name><value>0</value></property>
<property><name>hbase.hregion.memstore.mslab.chunksize</name><value>$C</value></property>
$EXTRA
</configuration>
XML
GCLOG="$A/logs/rs-gc-%p.log"   # %p: cleanAfterRun's zkcli JVM inherits these opts and would overwrite one shared file (instcheck IC2)
RSO="-Xms2g -Xmx2g -XX:NativeMemoryTracking=summary -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:$GCLOG"
[ "$KIND" != C1 ] && RSO="$RSO -XX:+PrintClassHistogramBeforeFullGC"
export HBASE_REGIONSERVER_OPTS="$RSO"
export HBASE_MASTER_OPTS="-Xms512m -Xmx512m"
export HBASE_ZOOKEEPER_OPTS="-Xms256m -Xmx256m"
export HBASE_SHELL_OPTS="-Xmx1g"
log "ARM $MODE/$ARM kind=$KIND C=$C NCELLS=$NCELLS T2FLUSH=$T2FLUSH RS_OPTS=$RSO"
cp "$A/conf/hbase-site.xml" "$A/hbase-site.used.xml"

shell() { # file -> runs hbase shell -n on it, output to $A/<name>.out, rc echoed
  local f=$1 to=${2:-300}
  timeout "$to" "$H/bin/hbase" shell -n "$f" > "${f%.rb}.out" 2>&1; local rc=$?
  log "shell $(basename "$f") rc=$rc"; return $rc
}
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

# ---- start (A5)
for d in zookeeper master; do "$H/bin/hbase-daemon.sh" start $d >> "$A/run.log" 2>&1; done
# HBASE_NO_REDIRECT_LOG: the JVM then writes to the wrapper's own .out descriptor, so the wrapper's "Killed" line no longer
# overwrites the JVM's OnOutOfMemoryError report at offset 0 of the .out (instcheck IC2)
HBASE_NO_REDIRECT_LOG=1 "$H/bin/hbase-daemon.sh" start regionserver >> "$A/run.log" 2>&1
MLOG=$(ls "$A"/logs/hbase-$USER-master-*.log)
python3 "$LIB/jvm.py" wait-log "$MLOG" 'Master has completed initialization' --timeout 180 > "$A/ready-master.json" 2>&1 || { log "master not ready"; exit 3; }
python3 "$LIB/jvm.py" ready hbase regionserver --timeout 120 > "$A/ready-rs.json" 2>&1 || { log "rs not ready"; exit 3; }
RS=$(cat "$A/pids/hbase-$USER-regionserver.pid")
# run-1 defect R1 (2026-12-08): the RS log is created by the JVM's log4j, not by hbase-daemon.sh under
# HBASE_NO_REDIRECT_LOG, so it is looked up only once the RS is ready
RLOG=$(ls "$A"/logs/hbase-$USER-regionserver-*.log 2>/dev/null)
ROUT=$(ls "$A"/logs/hbase-$USER-regionserver-*.out 2>/dev/null)
[ -n "$RLOG" ] && [ -n "$ROUT" ] || { log "RS log/out not found"; exit 3; }
log "ready; RS pid $RS"
GCF=$A/logs/rs-gc-pid$RS.log   # JDK 8 expands %p as "pid<N>"
jcmd_8=/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd
$jcmd_8 "$RS" VM.flags > "$A/rs-vmflags.txt" 2>&1
curl -s "http://$HOSTF:16030/conf" > "$A/rs-conf.xml" || curl -s "http://localhost:16030/conf" > "$A/rs-conf.xml"
grep -E 'MemStoreChunkPool|poolSizePercentage' "$RLOG" > "$A/rs-chunkpool-lines.txt" || true

if [ "$KIND" = C1 ]; then
  cat > "$A/create.rb" <<RB
create 't0', {NAME=>'f'}, {SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
create 't1', {NAME=>'f'}, {MEMSTORE_FLUSHSIZE=>'1073741824', SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
create 't2', {NAME=>'f'}, {MEMSTORE_FLUSHSIZE=>'$T2FLUSH', SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
describe 't1'
describe 't2'
exit
RB
  shell "$A/create.rb" || exit 4
  enc() { ls "$A/tmp/hbase/data/default/$1" | grep -v '^\.' | head -1; }
  E0=$(enc t0) E1=$(enc t1) E2=$(enc t2)
  rd "regions t0=$E0 t1=$E1 t2=$E2"
  # warm-up (A6): discarded load of 2000 cells into t0, then flush t0
  NCELLS=2000 VLEN=970 TABLE=t0 timeout 300 "$H/bin/hbase" shell -n "$RUN/harness/load.rb" > "$A/load-t0.out" 2>&1; log "load t0 rc=$?"
  printf "flush 't0'\nexit\n" > "$A/flush0.rb"; shell "$A/flush0.rb"
  python3 "$LIB/jvm.py" direct "$RS" > "$A/direct-warmup.json" 2>&1   # starts the local JMX agent before any baseline
  sleep 30
  fl() { grep 'Finished flush of' "$RLOG" | grep -c "for $1 in" ; }
  reading() { # label
    python3 "$LIB/jvm.py" live-heap "$RS" --classes 'org.apache.hadoop.hbase.regionserver.OnheapChunk,java.nio.HeapByteBuffer,[B' > "$A/live-$1.json" 2> "$A/live-$1.err"
    python3 "$LIB/jvm.py" jmx "$RS" 'Hadoop:service=HBase,name=RegionServer,sub=Server' memStoreSize memStoreHeapSize storeFileCount > "$A/jmx-$1.json" 2>&1
    rd "label=$1 epoch=$(date +%s) flushes_t0=$(fl "$E0") flushes_t1=$(fl "$E1") flushes_t2=$(fl "$E2")"
  }
  reading B
  NCELLS=$NCELLS VLEN=970 TABLE=t1 timeout 600 "$H/bin/hbase" shell -n "$RUN/harness/load.rb" > "$A/load-t1.out" 2>&1; log "load t1 rc=$?"
  sleep 30
  reading N1
  NCELLS=$NCELLS VLEN=970 TABLE=t2 timeout 600 "$H/bin/hbase" shell -n "$RUN/harness/load.rb" > "$A/load-t2.out" 2>&1; log "load t2 rc=$?"
  sleep 60
  reading N2
  du -sb "$A/tmp/hbase/data/default/t2" > "$A/du-t2.txt"; find "$A/tmp/hbase/data/default/t2" -path '*/f/*' -type f | xargs -r ls -l > "$A/t2-files.txt"
  rd "label=END rs_alive=$(kill -0 "$RS" 2>/dev/null && echo 1 || echo 0)"
else
  # C2 / C2CTL
  LCTL=$((C - 1000)) LTRG=$((C - 2))
  printf "create 't3', 'f'\nexit\n" > "$A/create.rb"; shell "$A/create.rb" || exit 4
  sleep 10
  printf "put 't3','c1','f:q','x'*%d\nexit\n" $((LCTL - 24)) > "$A/put-control.rb"
  shell "$A/put-control.rb" 300; rc=$?
  rd "label=control rc=$rc L=$LCTL rs_alive=$(kill -0 "$RS" 2>/dev/null && echo 1 || echo 0)"
  cat > "$A/get-control.rb" <<'RB'
t = get_table('t3')
r = t.table.get(org.apache.hadoop.hbase.client.Get.new('c1'.to_java_bytes)); nil
v = r.getValue('f'.to_java_bytes, 'q'.to_java_bytes); nil
puts "GOTLEN c1 #{v.nil? ? -1 : v.length}"
exit
RB
  shell "$A/get-control.rb" 300
  sleep 5
  printf "put 't3','r1','f:q','x'*%d\nexit\n" $((LTRG - 24)) > "$A/put-trigger.rb"
  T0=$(date +%s); rd "label=trigger_start epoch=$T0 L=$LTRG"
  ( timeout 180 "$H/bin/hbase" shell -n "$A/put-trigger.rb" > "$A/put-trigger.out" 2>&1; echo "rc=$?" > "$A/put-trigger.rc" ) &
  SH=$!
  DEAD=""
  for i in $(seq 1 120); do
    sleep 1
    if ! kill -0 "$RS" 2>/dev/null; then DEAD=$(date +%s); break; fi
    ps -o rss= -p "$RS" | awk -v t=$i '{print "t="t" rss_kb="$1}' >> "$A/rs-rss.txt"
  done
  rd "label=trigger_watch rs_dead_epoch=${DEAD:-none} dt=$([ -n "$DEAD" ] && echo $((DEAD - T0)) || echo NA)"
  if [ -z "$DEAD" ]; then
    # RS survived: read back the trigger cell (C2CTL expectation)
    wait $SH
    cat > "$A/get-trigger.rb" <<'RB'
t = get_table('t3')
r = t.table.get(org.apache.hadoop.hbase.client.Get.new('r1'.to_java_bytes)); nil
v = r.getValue('f'.to_java_bytes, 'q'.to_java_bytes); nil
puts "GOTLEN r1 #{v.nil? ? -1 : v.length}"
exit
RB
    shell "$A/get-trigger.rb" 300
    sleep 30
    rd "label=after60 rs_alive=$(kill -0 "$RS" 2>/dev/null && echo 1 || echo 0)"
  else
    sleep 5
    kill "$SH" 2>/dev/null; pkill -u "$USER" -f "put-trigger.rb" 2>/dev/null; wait $SH 2>/dev/null
  fi
  cat "$A/put-trigger.rc" 2>/dev/null | sed 's/^/READING label=trigger_shell /' | tee -a "$R"
  bash "$RUN/harness/extract-c2.sh" "$A" "$RS"
fi
log "ARM DONE"
