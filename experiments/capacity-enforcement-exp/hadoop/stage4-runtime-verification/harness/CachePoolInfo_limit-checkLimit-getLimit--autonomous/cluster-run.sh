#!/usr/bin/env bash
# Stage-4 cluster tier (B3 + A4-A8) for CachePoolInfo_limit-checkLimit-getLimit--autonomous. Runs on pc91.
# Usage: cluster-run.sh <harness-dir> setup|run|stop
#   setup: native hadoop-common build in the case copy, dist copy + libhadoop, configs, checknative (A7)
#   run:   format, start NN+DN, workload and phases (B3e steps 1-7), then stop daemons
#   stop:  stop daemons (idempotent)
# Every command and its output is logged to $LOGS/cluster-run.log (append).
set -uo pipefail
H=${1:?harness dir}; MODE=${2:?mode}
RUNDIR=/mydata/jingsong-s4/CachePoolInfo_limit-checkLimit-getLimit-run1
SRC=$RUNDIR/src
RUN=$RUNDIR/cluster
LOGS=$RUNDIR/logs/cluster
DIST=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
B=16777216
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$RUN/hadoop HADOOP_CONF_DIR=$RUN/conf HADOOP_LOG_DIR=$RUN/logs HADOOP_PID_DIR=$RUN/pid
export HADOOP_HEAPSIZE_MAX=1g
export PATH=$JAVA_HOME/bin:$HADOOP_HOME/bin:$PATH
mkdir -p "$LOGS"
exec > >(tee -a "$LOGS/cluster-run.log") 2>&1
run() { echo "+ $*  [$(date '+%F %T')]"; "$@"; local rc=$?; echo "  rc=$rc"; return $rc; }
die() { echo "STOP: $*"; exit 1; }
echo "=== cluster-run.sh $MODE start $(date '+%F %T %Z') host=$(hostname)"

jmxcache() { curl -s 'http://localhost:9864/jmx?qry=Hadoop:service=DataNode,name=FSDatasetState*' \
  | python3 -I -c 'import json,sys; b=json.load(sys.stdin)["beans"][0]; print(b["CacheUsed"], b["NumBlocksCached"], b["CacheCapacity"], b["NumBlocksFailedToCache"])'; }
dnpid() { cat "$HADOOP_PID_DIR/hadoop-$USER-datanode.pid"; }
vmlck() { awk '/^VmLck/{print $2}' "/proc/$(dnpid)/status"; }
nnlog() { echo "$HADOOP_LOG_DIR/hadoop-$USER-namenode-$(hostname).log"; }
waitzero() {  # wait until DN CacheUsed = 0 (max 120 s)
  for i in $(seq 1 60); do set -- $(jmxcache); [ "${1:-x}" = 0 ] && { echo "  CacheUsed=0 after $((i*2)) s; VmLck=$(vmlck) kB"; return 0; }; sleep 2; done
  echo "  CacheUsed not 0 after 120 s: $(jmxcache)"; return 1; }
waitdn() {  # wait for 1 live DN
  for i in $(seq 1 60); do
    n=$(hdfs dfsadmin -report 2>/dev/null | grep -oE 'Live datanodes \([0-9]+\)' | grep -oE '[0-9]+')
    [ "${n:-0}" = 1 ] && { hdfs dfsadmin -report | grep -E 'Live datanodes|Cache Capacity|Cache Used' | head -4; return 0; }; sleep 2; done
  return 1; }
# Added 2026-11-25 for attempt 2 (amendment A9): a 1-s trace of DN VmLck and JMX over the whole run, and phase marks,
# so the maximum over each phase covers the time before the sampler starts (adds, -force adds, phase-D puts).
trace() { while :; do p=$(cat "$HADOOP_PID_DIR/hadoop-$USER-datanode.pid" 2>/dev/null)
  v=$(awk '/^VmLck/{print $2}' "/proc/$p/status" 2>/dev/null); j=$(jmxcache 2>/dev/null | tr ' ' ',')
  echo "$(date +%s.%N),${p:-NA},${v:-NA},${j:-NA,NA,NA,NA}"; sleep 1; done; }
mark() { echo "$(date +%s.%N),$1" >> "$LOGS/phase-marks.csv"; echo "MARK $1 $(date '+%T')"; }
stoptrace() { [ -s "$RUNDIR/trace.pid" ] && { kill "$(cat "$RUNDIR/trace.pid")" 2>/dev/null; rm -f "$RUNDIR/trace.pid"; echo "  trace stopped"; }; return 0; }
waitcap() {  # waitcap <bytes>: DN JMX CacheCapacity and NN report "Configured Cache Capacity" both equal <bytes>
  local want=$1 nn=""
  for i in $(seq 1 60); do set -- $(jmxcache 2>/dev/null)
    nn=$(hdfs dfsadmin -report 2>/dev/null | grep -m1 'Configured Cache Capacity' | awk '{print $4}')
    if [ "${3:-x}" = "$want" ] && [ "$nn" = "$want" ]; then echo "  cache capacity $want at DN (JMX) and NN (report) after $((i*2)) s"; return 0; fi
    sleep 2; done
  echo "  cache capacity not $want after 120 s: jmx=$(jmxcache) nn=$nn"; return 1; }
base() { VBASE=$(vmlck); echo "VmLck baseline (kB) = $VBASE; jmx(CacheUsed NumBlocksCached CacheCapacity NumBlocksFailedToCache) = $(jmxcache)"; }
sample() {  # sample <phase> <pool> <limit> <t0> <nnlog-offset>
  mark "$1-sampler"
  run python3 -I "$H/sampler.py" "$1" "$2" "$3" "$4" "$(nnlog)" "$5" "$(dnpid)" "$VBASE" "$LOGS/samples-$1.csv"
  run hdfs cacheadmin -listPools -stats "$2"
  run hdfs cacheadmin -listDirectives -stats -pool "$2"
  hdfs dfsadmin -report | grep -E 'Cache (Capacity|Used)' | head -2
  echo "  jmx after sample: $(jmxcache)"
  mark "$1-end"
}
# phaseA <tag> <pool> <limit> <nfiles>: add /o34/f01.. without -force until the first failure
phaseA() {
  local tag=$1 pool=$2 lim=$3 n=$4 acc=0
  echo "--- phase A ($tag): pool $pool limit $lim"; mark "A-$tag-start"
  run hdfs cacheadmin -addPool "$pool" -limit "$lim" || die "addPool"
  OFF=$(stat -c %s "$(nnlog)")
  for i in $(seq -w 1 "$n"); do
    out=$(hdfs cacheadmin -addDirective -path /o34/f$i -pool "$pool" -replication 1 2>&1); rc=$?
    echo "+ addDirective /o34/f$i -> rc=$rc: $out"
    if [ $rc -ne 0 ]; then echo "CLADD,$tag,A,/o34/f$i,rejected,rc=$rc,$(echo "$out" | head -1)"; break; fi
    acc=$((acc+1)); echo "CLADD,$tag,A,/o34/f$i,accepted"
  done
  ACC=$acc; echo "CLPHASEA,$tag,L=$lim,accepted=$acc"
  T0=$(date +%s.%N)
}
endpool() { run hdfs cacheadmin -removePool "$1"; waitzero; }
stopall() {
  stoptrace
  hdfs --daemon stop datanode; hdfs --daemon stop namenode; sleep 3
  echo "+ ps check:"; ps -u "$USER" -o pid=,args= | awk -v r="$RUN" 'index($0, r) && /proc_(namenode|datanode)/ && !/awk/' | cut -c1-120
  echo "  (end of ps check)"
}

case "$MODE" in
setup)
  [ -x "$DIST/bin/hadoop" ] || die "no base dist"
  [ -d "$SRC" ] || die "no source copy (unit-run.sh makes it)"
  cd "$SRC" || exit 1
  run cmake --version | head -1
  run mvn -B -pl hadoop-common-project/hadoop-common package -Pnative -DskipTests -Dmaven.javadoc.skip=true \
    > "$LOGS/native-build.log" 2>&1
  grep -E "BUILD (SUCCESS|FAILURE)|Total time" "$LOGS/native-build.log"
  NL=$SRC/hadoop-common-project/hadoop-common/target/native/target/usr/local/lib
  run ls -l "$NL" || die "no native lib"
  rm -rf "$RUN"; mkdir -p "$RUN"/{logs,pid,tmp}
  run cp -a "$DIST" "$RUN/hadoop" || die "dist copy"
  run mkdir -p "$RUN/hadoop/lib/native"
  run cp -a "$NL"/libhadoop.so* "$RUN/hadoop/lib/native/" || die "copy native"
  run cp -r "$RUN/hadoop/etc/hadoop" "$RUN/conf"
  cat > "$RUN/conf/core-site.xml" <<EOC
<?xml version="1.0"?>
<configuration>
  <property><name>fs.defaultFS</name><value>hdfs://localhost:9000</value></property>
  <property><name>hadoop.tmp.dir</name><value>$RUN/tmp</value></property>
</configuration>
EOC
  cat > "$RUN/conf/hdfs-site.xml" <<EOC
<?xml version="1.0"?>
<configuration>
  <property><name>dfs.replication</name><value>1</value></property>
  <property><name>dfs.namenode.name.dir</name><value>$RUN/nn</value></property>
  <property><name>dfs.datanode.data.dir</name><value>$RUN/dn</value></property>
  <property><name>dfs.blocksize</name><value>16777216</value></property>
  <property><name>dfs.datanode.max.locked.memory</name><value>536870912</value></property>
  <property><name>dfs.namenode.path.based.cache.refresh.interval.ms</name><value>3000</value></property>
  <property><name>dfs.cachereport.intervalMsec</name><value>3000</value></property>
</configuration>
EOC
  run cat "$RUN/conf/core-site.xml" "$RUN/conf/hdfs-site.xml"
  run hadoop version | head -1
  run hadoop checknative
  echo "+ ulimit -l: $(ulimit -l)"
  ;;
run)
  echo "+ ulimit -l: $(ulimit -l) (must be >= 524288 kB)"
  hadoop checknative 2>&1 | grep -E '^hadoop:' | grep -q true || die "native hadoop not true"
  echo "+ ss -ltn on 9000 9870 9864 9866 9867 9868:"; busy=$(ss -ltn | grep -E ':(9000|9870|9864|9866|9867|9868) '); echo "${busy:-  free}"
  [ -z "$busy" ] || die "ports busy"
  echo "+ free -g:"; free -g | head -2
  if [ -d "$RUN/nn" ] || [ -n "$(ls -A "$RUN/logs" 2>/dev/null)" ]; then
    a="$LOGS/aborted-$(date +%H%M%S)"; mkdir -p "$a"; cp -a "$RUN/logs/." "$a/" 2>/dev/null
    echo "+ previous attempt: daemon logs kept in $a; removing nn dn tmp logs pid"
    rm -rf "$RUN/nn" "$RUN/dn" "$RUN"/tmp/* "$RUN"/logs/* "$RUN"/pid/* "$RUN"/f.bin
  fi
  # B3e step 1
  run hdfs namenode -format -nonInteractive > "$LOGS/format.log" 2>&1 || die "format"
  run hdfs --daemon start namenode || die "nn"
  run hdfs --daemon start datanode || die "dn"
  waitdn || { stopall; die "DN not live"; }
  waitcap 536870912 || { stopall; die "DN cache capacity"; }
  trace >> "$LOGS/trace.csv" 2>/dev/null & echo $! > "$RUNDIR/trace.pid"; echo "+ trace pid $(cat "$RUNDIR/trace.pid") -> $LOGS/trace.csv"
  trap 'stoptrace' EXIT
  run hdfs dfsadmin -safemode wait
  run hadoop daemonlog -setlevel localhost:9870 org.apache.hadoop.hdfs.server.blockmanagement.CacheReplicationMonitor DEBUG
  echo "+ DN pid $(dnpid)"
  grep -E 'maxLockedMemory|NativeCodeLoader' "$HADOOP_LOG_DIR"/hadoop-$USER-datanode-*.log | head -3
  sleep 4; base
  # B3e step 2 / B3c: sixteen files of exactly 16 MiB
  run hdfs dfs -mkdir -p /o34
  for i in $(seq -w 1 16); do head -c $B /dev/urandom > "$RUN/f.bin"; hdfs dfs -put -f "$RUN/f.bin" /o34/f$i || die "put f$i"; done
  rm -f "$RUN/f.bin"
  run hdfs dfs -ls /o34
  run hdfs fsck /o34 -files -blocks | grep -cE 'blk_'
  # step 3: L = 4B-1, phase A
  base; phaseA L4B-1 p34 67108863 16; sample A-L4B-1 p34 67108863 "$T0" "$OFF"; endpool p34
  # step 4: L = 4B, phases A, B, C
  base; phaseA L4B p34 67108864 16; sample A-L4B p34 67108864 "$T0" "$OFF"
  echo "--- phase B: the rest with -force"; mark "B-start"
  OFF=$(stat -c %s "$(nnlog)")
  for i in $(seq -w $((ACC+1)) 16); do
    out=$(hdfs cacheadmin -addDirective -path /o34/f$i -pool p34 -replication 1 -force 2>&1); rc=$?
    echo "+ addDirective -force /o34/f$i -> rc=$rc: $out"; echo "CLADD,L4B,B,/o34/f$i,rc=$rc"
  done
  T0=$(date +%s.%N); sample B p34 67108864 "$T0" "$OFF"
  echo "--- phase C: lower to 2B"; mark "C-start"
  OFF=$(stat -c %s "$(nnlog)"); T0=$(date +%s.%N)
  run hdfs cacheadmin -modifyPool p34 -limit 33554432
  sample C p34 33554432 "$T0" "$OFF"; endpool p34
  # step 5: phase D, directory directive on the empty /o34/grow
  base
  echo "--- phase D"; mark "D-start"
  run hdfs dfs -mkdir -p /o34/grow
  run hdfs cacheadmin -addPool p34d -limit 67108864
  OFF=$(stat -c %s "$(nnlog)")
  out=$(hdfs cacheadmin -addDirective -path /o34/grow -pool p34d -replication 1 2>&1); rc=$?
  echo "+ addDirective /o34/grow -> rc=$rc: $out"; echo "CLADD,D,D,/o34/grow,rc=$rc"
  run hdfs cacheadmin -listPools -stats p34d
  for i in $(seq -w 1 16); do head -c $B /dev/urandom > "$RUN/f.bin"; hdfs dfs -put -f "$RUN/f.bin" /o34/grow/g$i || die "put g$i"; done
  rm -f "$RUN/f.bin"
  T0=$(date +%s.%N); sample D p34d 67108864 "$T0" "$OFF"; endpool p34d
  # step 6: unlimited control
  base; phaseA unlimited p34u unlimited 16; sample unlimited p34u unlimited "$T0" "$OFF"; endpool p34u
  # step 7: DN-cap positive control
  run sed -i 's#<value>536870912</value>#<value>67108864</value>#' "$RUN/conf/hdfs-site.xml"
  grep max.locked "$RUN/conf/hdfs-site.xml"
  run hdfs --daemon stop datanode; sleep 3
  run hdfs --daemon start datanode
  waitdn || { stopall; die "DN not live after restart"; }
  waitcap 67108864 || { stopall; die "DN cache capacity after restart"; }
  grep -E 'maxLockedMemory' "$HADOOP_LOG_DIR"/hadoop-$USER-datanode-*.log | tail -1
  sleep 4; base; phaseA dncap p34u unlimited 16; sample dncap p34u unlimited "$T0" "$OFF"; endpool p34u
  # step 8: cleanup
  run hdfs cacheadmin -listPools
  stopall
  run python3 -I "$H/tracemax.py" "$LOGS/trace.csv" "$LOGS/phase-marks.csv"
  echo "=== cluster-run.sh run end $(date '+%F %T %Z')"
  ;;
stop) stopall ;;
esac
