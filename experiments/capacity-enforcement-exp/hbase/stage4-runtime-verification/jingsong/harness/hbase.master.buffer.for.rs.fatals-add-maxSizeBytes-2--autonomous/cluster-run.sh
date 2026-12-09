#!/usr/bin/env bash
# Cluster tier (B3, frozen with A4/A5) for order 61, on pc91. Usage: cluster-run.sh <limit-bytes> <session-tag> [waves]
#   Standalone HBase 2.6.7 (one HMaster JVM with master, RS and ZooKeeper), HBASE_HEAPSIZE=1g, shipped GC (CMS),
#   default ports. limit 0 (or any value <= 0) = the key-0 start check (recorded only).
# Per session: fresh data dirs, start, warm-up (64 reports of a 1,024-char payload, one new connection each, two
# live-heap readings),
# wave 0 (baseline) sample, then <waves> (default 8) waves of 250 reports of a 65,536-char payload, a sample after each.
# Sample = measure-lib live-heap (LogMessage instances + histogram Total); one "O61C SAMPLE" line. /dump once at the end
# ("O61C DUMP" line), after the last heap reading (A5).
set -euo pipefail
LIMIT=${1:?limit}; TAG=${2:?tag}; NW=${3:-8}
R=/mydata/jingsong-s4-hbase/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2-run1
HD=$(dirname "$(readlink -f "$0")")
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib/jvm.py
CLS='org.apache.hadoop.hbase.monitoring.MemoryBoundedLogMessageBuffer$LogMessage'
grep -q '^jingsong-hbase-s4 o61 ' /mydata/s4/NODE-LOCK/owner || { echo "node lock not o61" >&2; exit 2; }
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
unset HADOOP_HOME HBASE_OPTS
H=$R/hbase
[ -x "$H/bin/hbase" ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"
O=$R/cluster/$TAG; S=$R/data/$TAG
[ ! -e "$O" ] || { echo "$O exists" >&2; exit 1; }
mkdir -p "$O" "$S"
LOG=$O/cluster-run.log
log() { echo "[$(date '+%F %T %Z') epoch=$(date +%s.%N | cut -c1-14)] $*" | tee -a "$LOG"; }
# driver (compiled once per run folder)
DRV=$R/driver
CP="$("$H/bin/hbase" --internal-classpath classpath 2>/dev/null)"
L4J=$(ls "$H"/lib/client-facing-thirdparty/log4j-*.jar | tr '\n' ':')
if [ ! -f "$DRV/RsFatalLoad.class" ] || ! cmp -s "$HD/RsFatalLoad.java" "$DRV/RsFatalLoad.java"; then
  mkdir -p "$DRV"; cp "$HD/RsFatalLoad.java" "$DRV/"
  javac -cp "$CP" -d "$DRV" "$DRV/RsFatalLoad.java"
fi
# conf: the shipped conf dir, hbase-site.xml rewritten with absolute data dirs and the knob
C=$O/conf; cp -r "$H/conf" "$C"
cat > "$C/hbase-site.xml" <<EOF
<?xml version="1.0"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>false</value></property>
  <property><name>hbase.tmp.dir</name><value>$S/tmp</value></property>
  <property><name>hbase.rootdir</name><value>file://$S/root</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$S/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.master.buffer.for.rs.fatals</name><value>$LIMIT</value></property>
</configuration>
EOF
export HBASE_CONF_DIR=$C HBASE_LOG_DIR=$O/logs HBASE_PID_DIR=$O/pids HBASE_HEAPSIZE=1g
mkdir -p "$HBASE_LOG_DIR" "$HBASE_PID_DIR"
MLOG=$HBASE_LOG_DIR/hbase-$USER-master-$(hostname).log
log "session $TAG limit=$LIMIT waves=$NW conf=$C"
python3 "$LIB" leftovers --ports 2181,16000,16010,16020,16030 > "$O/leftovers-before.txt" 2>&1 || { log "NOT CLEAN before start"; cat "$O/leftovers-before.txt"; exit 3; }
"$H/bin/start-hbase.sh" >> "$LOG" 2>&1
PID=$(cat "$HBASE_PID_DIR/hbase-$USER-master.pid")
log "master pid $PID"
stop_all() {
  log "stopping"
  timeout 180 "$H/bin/stop-hbase.sh" >> "$LOG" 2>&1 || log "stop-hbase.sh rc=$?"
  python3 "$LIB" wait-exit "$PID" --timeout 120 >> "$LOG" 2>&1 || { log "kill $PID"; kill "$PID" 2>/dev/null || true; sleep 10; kill -9 "$PID" 2>/dev/null || true; }
  python3 "$LIB" leftovers --ports 2181,16000,16010,16020,16030 > "$O/leftovers-after.txt" 2>&1 && log "leftovers: clean" || log "leftovers: NOT CLEAN"
}
if [ "$LIMIT" -le 0 ]; then
  # key-0 check (recorded only): the master is expected to fail in the constructor
  for i in $(seq 1 90); do
    kill -0 "$PID" 2>/dev/null || break
    grep -q 'IllegalArgumentException' "$MLOG" 2>/dev/null && break
    sleep 1
  done
  sleep 5
  ALIVE=no; kill -0 "$PID" 2>/dev/null && ALIVE=yes
  grep -n -m3 -B2 -A6 'IllegalArgumentException' "$MLOG" > "$O/key0-excerpt.txt" 2>/dev/null || true
  grep -c 'Master has completed initialization' "$MLOG" > "$O/key0-init-count.txt" 2>/dev/null || echo 0 > "$O/key0-init-count.txt"
  ls "$HBASE_LOG_DIR" > "$O/key0-logs.txt"
  log "O61C KEY0 alive_after=$ALIVE iae_lines=$(grep -c IllegalArgumentException "$MLOG" 2>/dev/null || true) init_lines=$(cat "$O/key0-init-count.txt")"
  stop_all
  exit 0
fi
python3 "$LIB" wait-log "$MLOG" 'Master has completed initialization' --timeout 240 >> "$LOG" 2>&1 || { log "master not ready"; stop_all; exit 4; }
sleep 5
/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd "$PID" VM.flags > "$O/vm-flags.txt" 2>&1 || true
ps -o pid,args -p "$PID" > "$O/master-cmdline.txt"
load() {  # from to payload prefix label [perCall]
  log "load $5: RsFatalLoad $1 $2 $3 $4 ${6:-0}"
  java -cp "$L4J$CP:$DRV" -Dlog4j2.configurationFile="$C/log4j2.properties" RsFatalLoad "$1" "$2" "$3" "$4" "${6:-0}" > "$O/load-$5.out" 2> "$O/load-$5.err" || log "driver rc=$?"
  grep -h 'O61LOAD' "$O/load-$5.out" | tee -a "$LOG"
}
dumpscan() {  # label -> prints "count first last"
  local f=$O/dump-$1.txt
  curl -s -o "$f" "http://localhost:16010/dump" || true
  awk '/^Recent regionserver aborts:/{s=1;next} s&&/^Logs$/{s=0} s' "$f" > "$f.sec" || true
  local n first last
  n=$(grep -c 'reported a fatal error' "$f.sec" || true)
  first=$(grep -o -m1 '^#[^#]*#' "$f.sec" || true); last=$(grep -o '^#[^#]*#' "$f.sec" | tail -1 || true)
  echo "$(stat -c %s "$f")" > "$O/dump-$1.size"
  rm -f "$f" "$f.sec"
  echo "${n:-NA} ${first:-none} ${last:-none}"
}
heap() {  # label -> prints "liveBytes instances"
  local j=$O/heap-$1.json
  python3 "$LIB" live-heap "$PID" --classes "$CLS" > "$j" 2>&1 || true
  python3 - "$j" <<'PY'
import json,sys
try:
    d=json.load(open(sys.argv[1])); c=list(d['classes'].values())[0]
    print(d['live_bytes'], c['instances'])
except Exception:
    print('NA NA')
PY
}
sample() {  # wave sent
  read -r LB NI <<<"$(heap "w$1")"
  local LD; LD=$(du -sb "$HBASE_LOG_DIR" | cut -f1)
  log "O61C SAMPLE session=$TAG limit=$LIMIT wave=$1 sent=$2 liveBytes=$LB logMsgInstances=$NI logDirBytes=$LD epochMs=$(date +%s%3N)"
  if [ "${O61_DIAG:-0}" = 1 ]; then
    /usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd "$PID" GC.class_histogram > "$O/hist-w$1.txt" 2>&1 || true
  fi
}
# warm-up (A4/A5): 64 small reports, each on its own new RPC connection (starts the master's Netty event loops), two live-heap readings (the first starts the attach listener). No /dump here:
# /dump works only once per master process (StateDumpServlet redacts the live conf; A5), so it is read once, at the end.
load 0 64 1024 w warmup 1
heap warmup1 > /dev/null; heap warmup2 > /dev/null
log "O61C WARMUP session=$TAG"
sample 0 0
for w in $(seq 1 "$NW"); do
  load $(( (w-1)*250 )) $(( w*250 )) 65536 "" "w$w"
  sample "$w" $(( w*250 ))
done
if [ "${O61_DIAG:-0}" = 1 ]; then
  for i in 1 2 3 4 5 6; do sleep 5; read -r LB NI <<<"$(heap "idle$i")"; log "O61C IDLE session=$TAG i=$i liveBytes=$LB logMsgInstances=$NI"; done
  /usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd "$PID" GC.class_histogram > "$O/hist-idle.txt" 2>&1 || true
fi
read -r DC DF DL <<<"$(dumpscan final)"
log "O61C DUMP session=$TAG limit=$LIMIT wave=$NW dumpCount=$DC first=$DF last=$DL dumpBytes=$(cat "$O/dump-final.size")"
grep -c 'reported a fatal error' "$MLOG" > "$O/master-log-fatal-lines.txt" || true
stop_all
log "session $TAG done"
