#!/usr/bin/env bash
# Cluster tier (B3, as amended A5-A8) for hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous, order 21.
# Runs ON the node (pc75). Usage: cluster-run.sh precheck|run
#   precheck: distribution copy, conf, 48 MiB dictionary in conf/ (B3a); no daemon is started (no reading).
#   run:      seed with M = 64 MiB (B3e step 2), save the seeded data, then for each measured M in the order
#             50331647, 50331648, unset, 67108864: restore the seeded data (A6), start, sleep 90, count, measure, stop.
# Everything is logged to $C/cluster-run-<mode>.log; per-run files in $C/out/<label>/.
set -uo pipefail
MODE=${1:?precheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME HBASE_OPTS
B=/mydata/jingsong-s4-hbase/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize-run1
C=$B/cluster; H=$C/hbase; CONF=$C/conf; D=$C/data; SEED=$C/seed-data; P=$C/pids
HAR=$B/harness
DICT=dictcap-48m.dict; DSIZE=50331648
JCMD=$JAVA_HOME/bin/jcmd
mkdir -p "$C"
LOG=$C/cluster-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== cluster-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o21 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o21: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
export HBASE_CONF_DIR=$CONF HBASE_PID_DIR=$P

javas() { ps -eo user,pid,comm | awk '$3=="java"'; }
ports() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; }

site() {  # $1 = max size or "unset"
  {
    echo '<?xml version="1.0"?>'; echo '<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>'; echo '<configuration>'
    p() { echo "  <property><name>$1</name><value>$2</value></property>"; }
    p hbase.cluster.distributed false
    p hbase.rootdir "file://$D/root"
    p hbase.wal.dir "file://$D/wal"
    p hbase.tmp.dir "$D/tmp"
    p hbase.zookeeper.property.dataDir "$D/zk"
    p hbase.unsafe.stream.capability.enforce false
    p hbase.io.compress.zstd.codec org.apache.hadoop.hbase.io.compress.zstd.ZstdCodec
    p hbase.assignment.maximum.attempts 3
    [ "$1" = unset ] || p hbase.io.compress.dictionary.max.size "$1"
    echo '</configuration>'
  } > "$CONF/hbase-site.xml"
  echo "--- hbase-site.xml (M=$1)"; cat "$CONF/hbase-site.xml"
}

mpid() { cat "$P/hbase-$USER-master.pid" 2>/dev/null; }

start() {  # $1 = label; sets OUT, MLOG, PID
  OUT=$C/out/$1; mkdir -p "$OUT"
  export HBASE_LOG_DIR=$OUT/logs
  export HBASE_MASTER_OPTS="-Xloggc:$OUT/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
  [ -z "$(ports)" ] || { echo "PORTS BUSY"; ports; exit 5; }
  [ -z "$(javas)" ] || { echo "JAVA PRESENT"; javas; exit 5; }
  local t0=$(date +%s)
  echo "+ start-hbase.sh ($1) epoch $t0 $(date -u '+%T UTC')"
  "$H/bin/start-hbase.sh"
  MLOG=$(ls "$HBASE_LOG_DIR"/hbase-*-master-*.log 2>/dev/null | head -1)
  for i in $(seq 1 120); do
    MLOG=$(ls "$HBASE_LOG_DIR"/hbase-*-master-*.log 2>/dev/null | head -1)
    [ -n "$MLOG" ] && grep -q 'Master has completed initialization' "$MLOG" && break
    sleep 1
  done
  PID=$(mpid)
  echo "START $1 initialised=$(grep -c 'Master has completed initialization' "$MLOG") after $(( $(date +%s) - t0 )) s pid=$PID"
  ps -o pid,args -p "$PID" | tr ' ' '\n' | grep -E '^-Xm|^-XX:\+Use|loggc' | tr '\n' ' '; echo
  $JCMD "$PID" VM.flags 2>/dev/null | tr ' ' '\n' | grep -E 'MaxHeapSize|UseConcMarkSweepGC|UseParallelGC|UseG1GC' | tr '\n' ' '; echo
}

stop() {  # waits for the JVM pid itself (case-notes lesson 6)
  local pid=$(mpid); [ -z "$pid" ] && pid=$PID
  echo "+ stop-hbase.sh epoch $(date +%s)"
  timeout 180 "$H/bin/stop-hbase.sh"; echo "stop rc=$?"
  for i in $(seq 1 60); do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
  if kill -0 "$pid" 2>/dev/null; then echo "JVM $pid still alive -> TERM"; kill "$pid"; sleep 15; fi
  if kill -0 "$pid" 2>/dev/null; then echo "JVM $pid still alive -> KILL"; kill -9 "$pid"; sleep 3; fi
  echo "STOPPED java=$(javas | wc -l) ports=$(ports | wc -l)"
}

shell() {  # $1 = ruby file, $2 = output, $3 = timeout s
  local t0=$(date +%s)
  timeout "$3" "$H/bin/hbase" shell -n < "$1" > "$2" 2>&1; local rc=$?
  echo "SHELL $(basename "$1") rc=$rc in $(( $(date +%s) - t0 )) s"
  return $rc
}

measure() {  # $1 = label, $2 = M
  local out=$OUT pid=$PID
  echo "--- measure $1 epoch $(date +%s) $(date -u '+%T UTC')"
  grep VmRSS /proc/$pid/status | tee "$out/rss.txt"
  $JCMD "$pid" GC.class_histogram > "$out/hist.txt" 2>&1
  local bb=$(awk '$4=="[B"{print $3}' "$out/hist.txt")
  echo "HIST [B bytes=$bb"; grep -E '^ *(num|Total)' "$out/hist.txt"
  $JCMD "$pid" GC.heap_dump "$out/heap.hprof" > "$out/heap_dump.out" 2>&1; cat "$out/heap_dump.out"
  python3 -I "$HAR/HprofScan.py" "$out/heap.hprof" $DSIZE 4194304 > "$out/hprof.txt" 2>&1; cat "$out/hprof.txt"
  ls -la "$out/heap.hprof"; rm -f "$out/heap.hprof"
  local L="$MLOG"
  local nload=$(grep -c "Loaded dictionary from resource://$DICT (size $DSIZE)" "$L")
  local nload_any=$(grep -c "Loaded dictionary from" "$L")
  local ntl=$(grep -c "is too large, limit=" "$L")
  local lims=$(grep -o "is too large, limit=[0-9]*" "$L" | sort | uniq -c | tr '\n' ';' | tr -s ' ')
  local cnt=$(grep -oE '^[0-9]+ row\(s\)' "$out/count.txt" | tail -1)
  local hx=$(awk -F= '/^EXACT_COUNT=/{print $2}' "$out/hprof.txt")
  local hbig=$(awk -F= '/^BIG=/{print $2}' "$out/hprof.txt")
  {
    echo "label=$1"; echo "M=$2"; echo "loaded_D=$nload"; echo "loaded_any=$nload_any"; echo "toolarge=$ntl"
    echo "toolarge_limits=$lims"; echo "count=${cnt:-none}"; echo "count_rc=$CRC"
    echo "hprof_exact_D=$hx"; echo "hprof_big=$hbig"; echo "hist_B=$bb"; echo "rss=$(awk '{print $2}' "$out/rss.txt")"
    echo "retry_lines=$(grep -c 'Retry=' "$L")"; echo "failed_open=$(grep -c 'FAILED_OPEN' "$L")"
    echo "corrupt_hfile=$(grep -c 'CorruptHFileException' "$L")"
    echo "codec_lines=$(grep -c 'Loaded codec org.apache.hadoop.hbase.io.compress.zstd.ZstdCodec' "$L")"
    echo "aborting=$(grep -c 'ABORTING' "$L")"
  } > "$out/summary.txt"
  echo "SUMMARY $1"; cat "$out/summary.txt"
  grep -E 'Loaded dictionary|too large|Loaded codec|Retry=' "$L" | cut -c1-400 | head -40 > "$out/log-key-lines.txt"
}

case $MODE in
  precheck)
    [ -e "$H" ] || { echo "+ cp -a hbase-2.6.7 -> $H"; cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; }
    "$H/bin/hbase" version 2>&1 | head -1
    ls "$H/lib" | grep -E 'zstd|compression'
    rm -rf "$CONF"; cp -r "$H/conf" "$CONF"
    cat >> "$CONF/hbase-env.sh" <<EOF
# stage 4 order 21 (B3a as amended A5)
export HBASE_HEAPSIZE=1g
export HBASE_PID_DIR=$P
export HBASE_MANAGES_ZK=true
EOF
    tail -4 "$CONF/hbase-env.sh"
    cp "$B/src/hbase-compression/hbase-compression-zstd/src/test/resources/zstd.test.dict" "$CONF/$DICT"
    head -c $(( DSIZE - 112640 )) /dev/urandom >> "$CONF/$DICT"
    stat -c '%n %s' "$CONF/$DICT"; od -A d -t x1 -N 8 "$CONF/$DICT"; md5sum "$CONF/$DICT"
    site 67108864
    cat "$HAR/seed.rb" "$HAR/count.rb"
    ports; javas; df -h /mydata | tail -1
    ;;
  run)
    [ "$(stat -c %s "$CONF/$DICT")" = $DSIZE ] || { echo "dictionary size wrong"; exit 4; }
    md5sum "$CONF/$DICT" "$HAR"/*
    # --- seed (B3e step 2), M = 64 MiB
    rm -rf "$D" "$SEED"; mkdir -p "$D"
    site 67108864
    start seed
    shell "$HAR/seed.rb" "$OUT/seed-shell.txt" 600; CRC=$?
    grep -E 'row\(s\)|ERROR|Took' "$OUT/seed-shell.txt" | grep -v '^Took' | tail -5
    echo "SEED loaded_D=$(grep -c "Loaded dictionary from resource://$DICT (size $DSIZE)" "$MLOG") toolarge=$(grep -c 'is too large' "$MLOG")"
    grep -E "Loaded dictionary|too large" "$MLOG" | cut -c1-300
    stop
    ls -la "$D"/root/data/default/dictcap/*/f/ 2>&1 | tee "$OUT/hfile-ls.txt"
    nh=$(ls "$D"/root/data/default/dictcap/*/f/ 2>/dev/null | wc -l)
    sl=$(grep -c "Loaded dictionary from resource://$DICT (size $DSIZE)" "$MLOG")
    sc=$(grep -oE '^[0-9]+ row\(s\)' "$OUT/seed-shell.txt" | tail -1)
    echo "SEEDCHECK hfiles=$nh loaded_D=$sl count=$sc"
    if [ "$nh" -lt 1 ] || [ "$sl" -lt 1 ] || [ "$sc" != "10000 row(s)" ]; then echo "SEED FAILED (setup error, B3g row 5)"; exit 6; fi
    cp -a "$D" "$SEED"; du -sh "$SEED"
    # --- measured runs (B3e step 3), each from the same seeded data (A6)
    for M in 50331647 50331648 unset 67108864; do
      rm -rf "$D"; cp -a "$SEED" "$D"
      site "$M"
      start "M$M"
      echo "+ sleep 90"; sleep 90
      shell "$HAR/count.rb" "$OUT/count.txt" 120; CRC=$?
      tail -3 "$OUT/count.txt"
      measure "M$M" "$M"
      stop
      [ -z "$(javas)" ] || { echo "JVM LEFT after M=$M"; javas; exit 7; }
    done
    echo "--- java left: $(javas | wc -l), ports: $(ports | wc -l)"
    ;;
esac
echo "=== cluster-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
