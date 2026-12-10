#!/bin/bash
# o102 cluster tier (B3 as amended by A5-A7). Runs ON pc72. Usage: run-cluster.sh <instcheck|run>
# Standalone HBase 2.6.7 (one HMaster JVM with RS + ZK), JDK 8, HBASE_HEAPSIZE=1g (explicit), CMS as bin/hbase sets it.
# Per trial: disable, place header-only f1.9999999999999 in the FILE-tracker store's .filelist, JFR on, enable,
# JFR dump, master-log window, liveness, count, `hbase sft -f`, remove the crafted file, recover the region.
set -uo pipefail
MODE=${1:?mode}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
unset HADOOP_HOME
JCMD=$JAVA_HOME/bin/jcmd
JFR11=/usr/lib/jvm/java-11-openjdk-amd64/bin/jfr
RUN=/mydata/jingsong-s4-hbase/StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE-run1
HN="$RUN/harness"
H="$RUN/hbase"
C="$RUN/cluster-$MODE"
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib/jvm.py
mkdir -p "$C/jfr" "$C/trials"
exec > >(tee -a "$C/run-cluster.log") 2>&1
ts() { date -u +%FT%T.%3NZ; }
echo "== $(ts) run-cluster.sh mode=$MODE host=$(hostname)"
if [ "$MODE" = instcheck ]; then TABLE=sftchk; ROWS=100; else TABLE=sftcap; ROWS=1000; fi

[ -d "$H" ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"
[ -f "$H/lib/hbase-server-2.6.7.jar.orig" ] && cp "$H/lib/hbase-server-2.6.7.jar.orig" "$H/lib/hbase-server-2.6.7.jar"
sha256sum "$H/lib/hbase-server-2.6.7.jar" /mydata/jingsong-s4-hbase/hbase-2.6.7/lib/hbase-server-2.6.7.jar

rm -rf "$C/conf"; cp -r "$H/conf" "$C/conf"
cat > "$C/conf/hbase-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>false</value></property>
  <property><name>hbase.tmp.dir</name><value>$C/tmp</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.zookeeper.property.clientPort</name><value>2281</value></property>
  <property><name>hbase.master.port</name><value>16100</value></property>
  <property><name>hbase.master.info.port</name><value>16110</value></property>
  <property><name>hbase.regionserver.port</name><value>16120</value></property>
  <property><name>hbase.regionserver.info.port</name><value>16130</value></property>
</configuration>
XML
mkdir -p "$C/oom"
# OOM witness (A7): a heap dump file java_pid<PID>.hprof is written before -XX:OnOutOfMemoryError kills the JVM
# (the daemon .out cannot hold the JVM's OOM text: hbase-daemon.sh's wrapper rewrites the .out from offset 0 when the JVM dies).
# HBASE_MASTER_OPTS leaves bin/hbase's CMS default in place (it is only set when HBASE_OPTS is unset).
export HBASE_CONF_DIR="$C/conf" HBASE_LOG_DIR="$C/logs" HBASE_PID_DIR="$C/pids" HBASE_HEAPSIZE=1g
export HBASE_MASTER_OPTS="-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$C/oom"
MLOG="$C/logs/hbase-$USER-master-$(hostname).log"
MOUT="$C/logs/hbase-$USER-master-$(hostname).out"
SH() { timeout "${2:-120}" "$H/bin/hbase" shell -n <<< "$1" 2>&1 | grep -v -E '^(SLF4J|WARN|.*NativeCodeLoader)' ; return "${PIPESTATUS[0]}"; }

PID=
start_hbase() {
  echo "-- $(ts) start-hbase"
  local loff; loff=$(stat -c %s "$MLOG" 2>/dev/null || echo 0)
  "$H/bin/start-hbase.sh"
  for i in $(seq 1 120); do
    tail -c +$((loff + 1)) "$MLOG" 2>/dev/null | grep -q "Master has completed initialization" && break; sleep 1
  done
  PID=$(cat "$C/pids/hbase-$USER-master.pid")
  echo "-- $(ts) master pid=$PID ready_after=${i}s"
  ps -o args= -p "$PID" | tr ' ' '\n' | grep -E '^-X|^-D(proc|hbase.log)' > "$C/daemon-flags-$1.txt"
  $JCMD "$PID" VM.flags >> "$C/daemon-flags-$1.txt" 2>&1
  for i in $(seq 1 60); do SH "status" 60 | grep -q "1 active master" && break; sleep 2; done
}
stop_hbase() {
  echo "-- $(ts) stop-hbase pid=$PID"
  if kill -0 "$PID" 2>/dev/null; then
    timeout 180 "$H/bin/stop-hbase.sh"
    python3 "$LIB" wait-exit "$PID" --timeout 120 || { echo "kill $PID"; kill -9 "$PID"; }
  fi
}

ROWFILE="$C/load.rb"
start_hbase base
{
  echo "create '$TABLE', 'f', {CONFIGURATION => {'hbase.store.file-tracker.impl' => 'FILE'}}"
  V=$(head -c 100 /dev/zero | tr '\0' x)
  for i in $(seq 1 $ROWS); do echo "put '$TABLE','r$i','f:q','$V'"; done
  echo "flush '$TABLE'"
  echo "exit"
} > "$ROWFILE"
echo "-- $(ts) load $ROWS rows"
timeout 600 "$H/bin/hbase" shell -n "$ROWFILE" > "$C/load.log" 2>&1; echo "load exit $?"
tail -3 "$C/load.log"
D=$(ls -d "$C"/tmp/hbase/data/default/$TABLE/*/f/.filelist)
echo "D=$D"; ls -la "$D" | tee "$C/filelist-before.txt"
python3 "$LIB" direct "$PID" > "$C/direct-warmup.json" 2>&1   # starts the local JMX agent before any reading (measure-lib Perturbation)
SH "count '$TABLE'" 120 | tee "$C/count-before.txt"

region_open() {   # count returns ROWS within 40 s
  SH "count '$TABLE'" 40 | tee "$1" | grep -q "^$ROWS row(s)"
}

# trial <label> <L> <expect: open|reject|oom>
trial() {
  local label=$1 L=$2 expect=$3 T="$C/trials/$1"
  mkdir -p "$T"
  echo "-- $(ts) trial $label L=$L expect=$expect pid=$PID"
  SH "disable '$TABLE'" 180 > "$T/disable.txt"; echo "disable exit $?"
  python3 -I -c "import struct,sys; open(sys.argv[1],'wb').write(struct.pack('>i',int(sys.argv[2])))" "$D/f1.9999999999999" "$L"
  ls -la "$D" > "$T/filelist.txt"
  local off; off=$(stat -c %s "$MLOG")
  local ooff; ooff=$(stat -c %s "$MOUT" 2>/dev/null || echo 0)
  $JCMD "$PID" JFR.start name="$label" settings=profile > "$T/jfr-start.txt" 2>&1
  local t0; t0=$(date +%s.%N)
  SH "enable '$TABLE'" 90 > "$T/enable.txt"; local ex=$?
  local t1; t1=$(date +%s.%N)
  echo "enable exit $ex after $(echo "$t1 - $t0" | bc) s"
  sleep 3
  local alive=0; kill -0 "$PID" 2>/dev/null && alive=1
  if [ $alive = 1 ]; then
    $JCMD "$PID" JFR.dump name="$label" filename="$C/jfr/$label.jfr" > "$T/jfr-dump.txt" 2>&1
    $JCMD "$PID" JFR.stop name="$label" >> "$T/jfr-dump.txt" 2>&1
  fi
  tail -c +$((off + 1)) "$MLOG" > "$T/master-log-window.txt"
  tail -c +$((ooff + 1)) "$MOUT" > "$T/master-out-window.txt" 2>/dev/null
  local inval; inval=$(grep -c "Invalid file length $L," "$T/master-log-window.txt")
  local oomlog; oomlog=$(cat "$T/master-log-window.txt" "$T/master-out-window.txt" | grep -c "OutOfMemoryError")
  ls -la "$C/oom" > "$T/oom-dir.txt"
  [ -f "$C/oom/java_pid$PID.hprof" ] && oomlog=$((oomlog + 1))
  local cnt=NA
  if [ "$expect" = open ] && [ $alive = 1 ]; then
    region_open "$T/count.txt" && cnt=$ROWS || cnt=$(grep -o '^[0-9]* row(s)' "$T/count.txt" | head -1 | tr -d ' row(s)' ); [ -n "$cnt" ] || cnt=FAIL
  fi
  local hl=NA
  [ $alive = 1 ] && { python3 "$LIB" live-heap "$PID" > "$T/live-heap.json" 2>&1; hl=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1])).get('live_bytes','NA'))" "$T/live-heap.json" 2>/dev/null || echo NA); }
  HBASE_HEAPSIZE=256m timeout 120 "$H/bin/hbase" sft -f "file://$D/f1.9999999999999" > "$T/sft.txt" 2>&1; local sx=$?
  local jfrsum=NA
  if [ -f "$C/jfr/$label.jfr" ]; then
    $JFR11 print --json --events jdk.ObjectAllocationOutsideTLAB,jdk.ObjectAllocationInNewTLAB "$C/jfr/$label.jfr" > "$T/alloc.json" 2>"$T/jfr-print.err"
    jfrsum=$(python3 -I "$HN/jfr-loads.py" "$T/alloc.json" > "$T/jfr-loads.txt"; tail -1 "$T/jfr-loads.txt")
  fi
  rm -f "$D/f1.9999999999999" "$D/.f1.9999999999999.crc"
  printf '%s\tL=%s\texpect=%s\tenable_exit=%s\talive=%s\tinvalid_lines=%s\toom_lines=%s\tcount=%s\tsft_exit=%s\tlive_heap=%s\t%s\n' \
    "$label" "$L" "$expect" "$ex" "$alive" "$inval" "$oomlog" "$cnt" "$sx" "$hl" "$jfrsum" | tee -a "$C/trials.tsv"
  if [ "$expect" != open ] && [ $alive = 1 ]; then
    echo "-- $(ts) recover: wait up to 120 s for the region to reopen"
    local ok=0
    for i in 1 2 3; do region_open "$T/recover-count-$i.txt" && { ok=1; break; }; sleep 10; done
    echo "recovered=$ok"
    if [ $ok = 0 ]; then stop_hbase; start_hbase "after-$label"; region_open "$T/recover-count-restart.txt" && echo "recovered after restart"; fi
  fi
}

if [ "$MODE" = instcheck ]; then
  trial I4M 4194304 open
  trial I20M 20971520 reject
  PATCHED=( "I24Mp 25165824 open" "I1250Mp 1310720000 oom" )
else
  trial L8M 8388608 open
  trial L16M 16777216 open
  trial L16Mp1 16777217 reject
  trial L1536M 1610612736 reject
  PATCHED=( "CP32M 33554432 open" "CP1536M 1610612736 oom" )
fi

# positive control C-patch (A6): constant patched to Integer.MAX_VALUE, jar from the case's patched copy (package only)
stop_hbase
[ -f "$H/lib/hbase-server-2.6.7.jar.orig" ] || cp "$H/lib/hbase-server-2.6.7.jar" "$H/lib/hbase-server-2.6.7.jar.orig"
cp "$RUN/src-patched/hbase-server/target/hbase-server-2.6.7.jar" "$H/lib/hbase-server-2.6.7.jar"
sha256sum "$H/lib/hbase-server-2.6.7.jar" | tee "$C/patched-jar.sha256"
rm -rf "$C/javap"; mkdir -p "$C/javap"; (cd "$C/javap" && unzip -q -o "$H/lib/hbase-server-2.6.7.jar" org/apache/hadoop/hbase/regionserver/storefiletracker/StoreFileListFile.class)
$JAVA_HOME/bin/javap -p -constants "$C/javap/org/apache/hadoop/hbase/regionserver/storefiletracker/StoreFileListFile.class" | grep MAX_FILE_SIZE | tee "$C/patched-const.txt"
start_hbase patched
SH "is_enabled '$TABLE'" 60 | tee "$C/patched-enabled.txt"
for p in "${PATCHED[@]}"; do trial $p; done
kill -0 "$PID" 2>/dev/null && stop_hbase
cp "$H/lib/hbase-server-2.6.7.jar.orig" "$H/lib/hbase-server-2.6.7.jar"
sha256sum "$H/lib/hbase-server-2.6.7.jar"
echo "== $(ts) cluster $MODE done"
python3 "$LIB" leftovers --ports 2281,16100,16110,16120,16130 > "$C/leftovers.json" 2>&1; echo "leftovers exit $?"
