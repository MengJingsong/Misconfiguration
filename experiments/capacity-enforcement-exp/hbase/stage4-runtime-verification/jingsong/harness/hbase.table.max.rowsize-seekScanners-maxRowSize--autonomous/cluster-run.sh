#!/usr/bin/env bash
# Cluster tier (B3), order 101. Runs on pc72 as: cluster-run.sh <phase: prefreeze|run1>
#  prefreeze: CELLS=4 VSIZE=1 MiB, arms L = 1073741824 and 1 (P=false), then parallel-seek arm L = 2 MiB, D=10 s
#  run1:      CELLS=12 VSIZE=4 MiB, arms 1073741824 27262976 10485760 1 (P=false), then run 5 L=10485760 (P=true), D=60 s
# One standalone HBase (HMaster with in-process RS + ZK) per parallel-seek setting; data in $R/data-<phase>.
set -uo pipefail
PHASE=${1:?phase}
R=/mydata/jingsong-s4-hbase/hbase.table.max.rowsize-seekScanners-maxRowSize-run1
HN=$R/harness
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
unset HADOOP_HOME
J8=$JAVA_HOME/bin
case $PHASE in
  prefreeze) CELLS=4;  VSIZE=1048576; ARMS="1073741824 1"; PL=2097152; D=10; OUT=$R/prefreeze/cluster ;;
  run1)      CELLS=12; VSIZE=4194304; ARMS="1073741824 27262976 10485760 1"; PL=10485760; D=60; OUT=$R/run1/cluster ;;
  *) echo "bad phase"; exit 2 ;;
esac
N=20; C=8
DATA=$R/data-$PHASE
H=$R/hbase
mkdir -p "$OUT"
exec > >(tee -a "$OUT/cluster-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') $(date +%s)] $*"; }
log "== cluster-run $PHASE host=$(hostname -s) CELLS=$CELLS VSIZE=$VSIZE ARMS=$ARMS PL=$PL D=$D N=$N C=$C"

# ---- distribution copy (once) and ThreadAlloc helper
[ -x "$H/bin/hbase" ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"
mkdir -p "$R/tools"
[ -f "$R/tools/ThreadAlloc.class" ] || $J8/javac -cp "$J8/../lib/tools.jar" -d "$R/tools" "$HN/ThreadAlloc.java"
talloc() { $J8/java -cp "$R/tools:$J8/../lib/tools.jar" ThreadAlloc "$1"; }

write_conf() { # $1 = parallel seek true|false
  local CD=$OUT/conf-P$1
  rm -rf "$CD"; cp -r "$H/conf" "$CD"
  cat > "$CD/hbase-site.xml" <<EOF
<?xml version="1.0"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>false</value></property>
  <property><name>hbase.rootdir</name><value>file://$DATA/hbase</value></property>
  <property><name>hbase.wal.dir</name><value>file://$DATA/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$DATA/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$DATA/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.server.allocator.pool.enabled</name><value>false</value></property>
  <property><name>hbase.hstore.blockingStoreFiles</name><value>100</value></property>
  <property><name>hbase.storescanner.parallel.seek.enable</name><value>$1</value></property>
</configuration>
EOF
  echo "$CD"
}

start_hbase() { # $1 = parallel true|false
  export HBASE_CONF_DIR=$(write_conf "$1")
  export HBASE_LOG_DIR=$OUT/logs-P$1 HBASE_PID_DIR=$R/pids HBASE_HEAPSIZE=4g
  export HBASE_MASTER_OPTS="-Xloggc:$OUT/gc-P$1.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
  unset HBASE_OPTS
  mkdir -p "$HBASE_LOG_DIR"
  log "start master P=$1 conf=$HBASE_CONF_DIR"
  "$H/bin/hbase-daemon.sh" start master
  RSLOG=$(ls "$HBASE_LOG_DIR"/hbase-*-master-*.log)
  python3 "$LIB/jvm.py" wait-log "$RSLOG" "Master has completed initialization" --timeout 180 || { log "FAIL: master not ready"; return 1; }
  RSPID=$(cat "$R"/pids/hbase-*-master.pid)
  log "ready pid=$RSPID log=$RSLOG"
  $J8/jcmd "$RSPID" VM.flags > "$OUT/vmflags-P$1.txt" 2>&1
  talloc "$RSPID" > /dev/null  # warm-up: starts the local management agent before any baseline
  python3 "$LIB/jvm.py" version > "$OUT/measure-lib.version"
}

stop_hbase() {
  log "stop master pid=$RSPID"
  "$H/bin/hbase-daemon.sh" stop master
  python3 "$LIB/jvm.py" wait-exit "$RSPID" --timeout 300 && log "exited $RSPID"
}

shell_rb() { "$H/bin/hbase" shell -n "$HN/rowsize.rb"; }
shell_cmd() { echo "$1" | "$H/bin/hbase" shell -n 2>&1 | grep -v "^SLF4J\|^$" | tail -15; }

hfiles() { find "$DATA/hbase/data/default/$1" -path "*/f/*" -type f ! -name '.*' 2>/dev/null | wc -l; }
logsize() { stat -c %s "$RSLOG"; }

measure_get() { # $1 = tag, $2 = table, $3 = row
  local tag=$1 tb=$2 row=$3
  local o0; o0=$(logsize)
  talloc "$RSPID" > "$OUT/alloc-$tag-before.tsv"
  log "MARK get-start $tag"
  RSPID=$RSPID MODE=get TABLE=$tb ROW=$row N=$N CELLS=$CELLS VSIZE=$VSIZE shell_rb > "$OUT/get-$tag.out" 2>&1
  log "MARK get-end $tag"
  talloc "$RSPID" > "$OUT/alloc-$tag-after.tsv"
  local o1; o1=$(logsize)
  tail -c +$((o0 + 1)) "$RSLOG" | head -c $((o1 - o0)) > "$OUT/rslog-get-$tag.txt"
  echo "WARNCOUNT tag=$tag warn=$(grep -c 'WARN.*Max row size allowed' "$OUT/rslog-get-$tag.txt")" | tee -a "$OUT/warncount.txt"
  grep -E "GETRESULT|^rchar_per_get" "$OUT/get-$tag.out"
}

measure_conc() { # recorded only: jstat during C threads x D s
  local tag=$1
  $J8/jstat -gc "$RSPID" 1000 > "$OUT/jstat-$tag.txt" 2>&1 &
  local JS=$!
  RSPID=$RSPID MODE=conc C=$C D=$D shell_rb > "$OUT/conc-$tag.out" 2>&1
  kill $JS; wait $JS 2>/dev/null
  grep gets= "$OUT/conc-$tag.out"
}

arm() { # $1 = L, $2 = run label
  local L=$1 tag=$2
  log "== arm $tag L=$L"
  shell_cmd "alter 'rt', {NAME => 'f', CONFIGURATION => {'hbase.table.max.rowsize' => '$L'}}" > "$OUT/alter-$tag.out"
  cat "$OUT/alter-$tag.out"
  shell_cmd "describe 'rt'" | grep -o "CONFIGURATION => {[^}]*}" | tee "$OUT/describe-$tag.out"
  echo "HFILES tag=$tag phase=before n=$(hfiles rt)" | tee -a "$OUT/hfiles.txt"
  measure_get "$tag" rt r1
  echo "HFILES tag=$tag phase=after-get n=$(hfiles rt)" | tee -a "$OUT/hfiles.txt"
  measure_conc "$tag"
  echo "HFILES tag=$tag phase=after-conc n=$(hfiles rt)" | tee -a "$OUT/hfiles.txt"
  kill -0 "$RSPID" && echo "ALIVE tag=$tag pid=$RSPID" | tee -a "$OUT/alive.txt"
}

# ---- phase A: parallel seek off
for p in 2181 16000 16010 16020 16030; do ss -ltn | awk '{print $4}' | grep -q ":$p\$" && { log "FAIL: port $p busy"; exit 1; }; done
df -h /mydata | tail -1
rm -rf "$DATA"; mkdir -p "$DATA"
start_hbase false || exit 1
shell_cmd "create 'rt', {NAME => 'f', BLOCKCACHE => 'false', BLOOMFILTER => 'NONE'}, {COMPACTION_ENABLED => false}; create 'st', {NAME => 'f', BLOCKCACHE => 'false'}"
RSPID=$RSPID MODE=load CELLS=$CELLS VSIZE=$VSIZE shell_rb 2>&1 | grep LOADED
RSPID=$RSPID MODE=loadsmall TABLE=st shell_rb 2>&1 | grep LOADED
echo "HFILES tag=load phase=after-load n=$(hfiles rt)" | tee -a "$OUT/hfiles.txt"
measure_get warm-PA st s1   # discarded warm-up (A7): first client of the server
measure_get base-PA st s1
i=1
for L in $ARMS; do arm "$L" "run$i"; i=$((i + 1)); done
stop_hbase
# ---- phase B: parallel seek on (control run 5)
start_hbase true || exit 1
grep -c "RS_PARALLEL_SEEK" "$RSLOG" | sed 's/^/PARALLEL_SEEK_LOG_LINES /'
measure_get warm-PB st s1   # discarded warm-up (A7)
measure_get base-PB st s1
arm "$PL" "run5"
talloc "$RSPID" | grep -c RS_PARALLEL_SEEK | sed 's/^/PARALLEL_SEEK_THREADS /'
stop_hbase
log "== cluster-run $PHASE done"
