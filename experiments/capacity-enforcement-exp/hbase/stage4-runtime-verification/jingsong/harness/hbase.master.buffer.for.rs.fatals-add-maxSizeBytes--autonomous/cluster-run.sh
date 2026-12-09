#!/usr/bin/env bash
# Cluster tier (B3) for order 60. Runs ON pc85.
# Usage: cluster-run.sh <label> <arm>:<cap|unset>:<reports> [...]
#   e.g. cluster-run.sh run1 C1:unset:400 C2:67108864:400 C3:268435456:400 C4:1073741824:400
# Per arm: fresh data dir and a freshly written hbase-site.xml (resets every knob), ZooKeeper + HMaster + one
# RegionServer with hbase-daemon.sh, the /conf check, measure-lib warm-up, sender warm-up report, discarded
# live-heap reading, baseline, flood (gated by a go file), 30 s pause, held reading, /dump section summary,
# master WARN count, ordered stop with wait-exit on each JVM pid.
set -uo pipefail
LABEL=${1:?label}; shift
R=/mydata/jingsong-s4-hbase/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-run1
H=$R/hbase
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
OUTL=$R/cluster/$LABEL
mkdir -p "$OUTL"
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS
export HBASE_CONF_DIR=$R/conf HBASE_PID_DIR=$R/pids
export HBASE_HEAPSIZE=1G
exec > >(tee -a "$OUTL/cluster-run.log") 2>&1
FQDN=$(hostname -f)
CLASSES='org.apache.hadoop.hbase.monitoring.MemoryBoundedLogMessageBuffer$LogMessage,[B,[C,java.lang.String'
log() { echo "[$(date '+%F %T %Z') $(date +%s)] $*"; }
log "cluster-run $LABEL start host=$(hostname -s) fqdn=$FQDN args: $*"

# ---- one-time preparation (distribution copy, conf copy, sender compile)
if [ ! -x "$H/bin/hbase" ]; then
  log "copy distribution"; cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"
fi
if [ ! -d "$R/conf" ]; then cp -r "$H/conf" "$R/conf"; fi
if [ ! -f "$R/tools/RsFatalFlood.class" ]; then
  mkdir -p "$R/tools"
  "$H/bin/hbase" --internal-classpath classpath > "$R/tools/internal-classpath.txt"
  javac -cp "$(cat "$R/tools/internal-classpath.txt")" -d "$R/tools" "$R/harness/RsFatalFlood.java" || { log "javac failed"; exit 2; }
fi
CP="$R/tools:$(ls "$H"/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')$(cat "$R/tools/internal-classpath.txt")"

java_pids() { ps -u "$USER" -o pid=,comm= | awk '$2=="java"{print $1}'; }

write_site() { # $1 = cap or unset
  {
    echo '<?xml version="1.0"?>'; echo '<configuration>'
    p() { echo "  <property><name>$1</name><value>$2</value></property>"; }
    p hbase.cluster.distributed true
    p hbase.tmp.dir "$R/tmp"
    p hbase.unsafe.stream.capability.enforce false
    [ "$1" = unset ] || p hbase.master.buffer.for.rs.fatals "$1"
    echo '</configuration>'
  } > "$R/conf/hbase-site.xml"
}

stop_all() { # $1 = arm out dir
  local O=$1 mp rp zp
  mp=$(cat "$R/pids/hbase-$USER-master.pid" 2>/dev/null); rp=$(cat "$R/pids/hbase-$USER-regionserver.pid" 2>/dev/null)
  zp=$(cat "$R/pids/hbase-$USER-zookeeper.pid" 2>/dev/null)
  log "stop: master=$mp rs=$rp zk=$zp"
  "$H/bin/hbase" master stop --shutDownCluster > "$O/stop-master.out" 2>&1
  for p in $mp $rp; do python3 "$LIB/jvm.py" wait-exit "$p" --timeout 120 || { log "kill $p"; kill -9 "$p"; }; done
  "$H/bin/hbase-daemon.sh" stop zookeeper > "$O/stop-zk.out" 2>&1
  [ -n "$zp" ] && { python3 "$LIB/jvm.py" wait-exit "$zp" --timeout 60 || { log "kill $zp"; kill -9 "$zp"; }; }
  log "java left after stop: $(java_pids | tr '\n' ' ')"
}

run_arm() { # name cap reports
  local NAME=$1 CAP=$2 N=$3 O=$OUTL/$1
  rm -rf "$O"; mkdir -p "$O/logs"
  echo "arm=$NAME cap=$CAP reports=$N size=1000000" > "$O/arm.txt"
  log "== arm $NAME cap=$CAP reports=$N"
  if [ -n "$(java_pids)" ]; then log "java already running: $(java_pids) -> abort"; exit 5; fi
  rm -rf "${R:?}/tmp" "${R:?}/pids"; mkdir -p "$R/tmp" "$R/pids"
  write_site "$CAP"; cp "$R/conf/hbase-site.xml" "$O/hbase-site.xml"
  export HBASE_LOG_DIR=$O/logs
  export HBASE_MASTER_OPTS="-Xms2g -Xmx2g -XX:NativeMemoryTracking=summary -Xloggc:$O/master-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
  for d in zookeeper master regionserver; do "$H/bin/hbase-daemon.sh" start $d > "$O/start-$d.out" 2>&1; done
  python3 "$LIB/jvm.py" ready hbase master --timeout 180 > "$O/ready-master.json" 2>&1 || { log "master not ready"; stop_all "$O"; return 1; }
  python3 "$LIB/jvm.py" ready hbase regionserver --timeout 180 > "$O/ready-rs.json" 2>&1 || { log "rs not ready"; stop_all "$O"; return 1; }
  python3 "$LIB/jvm.py" wait-log "$(ls "$O"/logs/hbase-*-master-*.log)" 'Master has completed initialization' --timeout 180 > "$O/ready-init.json" 2>&1 \
    || { log "master init not seen"; stop_all "$O"; return 1; }
  local MPID; MPID=$(cat "$R/pids/hbase-$USER-master.pid")
  log "ready; master pid $MPID; heap flags: $(/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd "$MPID" VM.flags | tr ' ' '\n' | grep -E 'MaxHeapSize|UseConcMarkSweepGC|UseCompressedOops' | tr '\n' ' ')"
  curl -s "http://$FQDN:16010/conf" > "$O/conf.xml"
  python3 "$LIB/jvm.py" direct "$MPID" > "$O/direct-warm.json" 2>&1   # starts the local JMX agent (warm-up)
  rm -f "$O/go"
  java -Xmx1g -cp "$CP" RsFatalFlood "$N" 1000000 "$O/go" > "$O/sender.log" 2>&1 &
  local SPID=$!
  python3 "$LIB/jvm.py" wait-log "$O/sender.log" 'WARMUP ok' --timeout 120 > /dev/null 2>&1 || { log "sender warm-up failed"; kill "$SPID"; stop_all "$O"; return 1; }
  sleep 15
  python3 "$LIB/jvm.py" live-heap "$MPID" --classes "$CLASSES" > "$O/live-pre.json" 2>&1   # discarded (recorded only)
  sleep 5
  python3 "$LIB/jvm.py" live-heap "$MPID" --classes "$CLASSES" > "$O/live-base.json" 2>&1
  log "baseline taken; go"
  date +%s.%N > "$O/go.epoch"; touch "$O/go"
  wait "$SPID"; echo "sender_rc=$?" > "$O/sender.rc"
  log "sender done: $(grep '^FLOOD' "$O/sender.log") $(cat "$O/sender.rc")"
  sleep 30
  python3 "$LIB/jvm.py" live-heap "$MPID" --classes "$CLASSES" > "$O/live-held.json" 2>&1
  python3 "$LIB/jvm.py" direct "$MPID" > "$O/direct-held.json" 2>&1   # recorded only
  curl -s "http://$FQDN:16010/dump?tailkb=0" | python3 "$R/harness/parse_dump.py" > "$O/dump-summary.txt" 2>&1
  # %.1000m in log4j2.properties keeps the LAST 1000 characters of a message, so a flood report's WARN line shows
  # only its 'x' tail (not the server name): count WARN lines of MasterRpcServices whose message starts with 100 'x'.
  grep -cE 'WARN .*master\.MasterRpcServices: x{100}' "$O"/logs/hbase-*-master-*.log > "$O/warn-count.txt"
  log "held reading done: $(cat "$O/dump-summary.txt" | tr '\n' ' ') warn=$(cat "$O/warn-count.txt")"
  stop_all "$O"
}

for spec in "$@"; do
  IFS=: read -r NAME CAP N <<< "$spec"
  run_arm "$NAME" "$CAP" "$N" || log "arm $NAME failed"
done
log "java left at end: $(java_pids | tr '\n' ' ') (leftovers checked separately from a fresh shell)"
log "cluster-run $LABEL end"
