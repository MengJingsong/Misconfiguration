#!/usr/bin/env bash
# Cluster tier (B3, as amended A5-A7) for FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous, order 18.
# Runs ON the node (pc99). Usage: cluster-run.sh precheck|variants|run
#   precheck: distribution copy, conf, compile PeerProbe and JfrExtract (no daemon, no reading)
#   variants: build hbase-replication jars with MAX_FILE_SIZE = 64 MiB (A) and Long.MAX_VALUE (U) from the per-case
#             source copy (mvn package, online, no install), restore the source, javap every jar
#   run:      for jar in stock A U: fresh data dirs, install jar, start standalone HBase (2 GiB heap, JFR, GC log),
#             baseline add p0, then for each L: craft peers/pL/peer_config-0 (4-byte header L), add pL (60 s),
#             unblock (rm -rf the crafted dir), remove pL, JFR dump + extract, master-log grep; stop and wait for the
#             JVM pid. Stock only, at the end (recorded only): addbig + restart.
set -uo pipefail
MODE=${1:?precheck|variants|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize-run1
H=$R/harness; D=$R/cluster; HB=$D/hbase; CONF=$D/conf; JARS=$D/jars; RUN=$D/hb-run; OUT=$D/out; PROBE=$D/probe
mkdir -p "$D" "$OUT"
LOG=$D/cluster-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s)"; }
echo "=== cluster-run.sh $MODE start $(ts) host $(hostname -s)"
grep -q 'o18' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o18: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
jcheck() { echo "javap $1: $(javap -constants -p -cp "$1" org.apache.hadoop.hbase.replication.FSReplicationPeerStorage | grep MAX_FILE_SIZE)"; md5sum "$1"; }
J8=$JAVA_HOME/bin

case $MODE in
precheck)
  [ -d "$HB" ] || run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$HB"
  "$HB/bin/hbase" version 2>&1 | head -1
  mkdir -p "$JARS" "$PROBE"
  [ -f "$JARS/hbase-replication-stock.jar" ] || run cp "$HB/lib/hbase-replication-2.6.7.jar" "$JARS/hbase-replication-stock.jar"
  jcheck "$JARS/hbase-replication-stock.jar"
  echo "jars containing FSReplicationPeerStorage in lib/:"
  for j in $(find "$HB/lib" -name '*.jar'); do unzip -l "$j" 2>/dev/null | grep -q 'replication/FSReplicationPeerStorage.class' && echo "  $j"; done
  # conf: the shipped conf/ plus the case's B3a properties (A5)
  rm -rf "$CONF"; cp -r "$HB/conf" "$CONF"
  python3 - "$CONF/hbase-site.xml" "$RUN" <<'EOF'
import sys
p, run = sys.argv[1], sys.argv[2]
props = [("hbase.cluster.distributed", "false"), ("hbase.rootdir", "file://%s/root" % run),
         ("hbase.wal.dir", "file://%s/wal" % run), ("hbase.tmp.dir", "%s/tmp" % run),
         ("hbase.zookeeper.property.dataDir", "%s/zk" % run),
         ("hbase.unsafe.stream.capability.enforce", "false"),
         ("hbase.replication.peer.storage.impl", "filesystem"),
         ("hbase.procedure.retry.max.sleep.time.ms", "5000")]
body = "".join("  <property>\n    <name>%s</name>\n    <value>%s</value>\n  </property>\n" % kv for kv in props)
open(p, "w").write('<?xml version="1.0"?>\n<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>\n'
                   '<configuration>\n' + body + '</configuration>\n')
EOF
  cat "$CONF/hbase-site.xml"
  cat >> "$CONF/hbase-env.sh" <<EOF
# --- stage-4 order 18 (A5): explicit 2 GiB heap; log/pid dirs in the run folder. JFR/GC flags come from the
# per-jar HBASE_MASTER_OPTS that cluster-run.sh exports before each start.
export HBASE_HEAPSIZE=2g
export HBASE_LOG_DIR=$RUN/logs
export HBASE_PID_DIR=$RUN/pids
EOF
  tail -5 "$CONF/hbase-env.sh"
  export HBASE_CONF_DIR=$CONF
  "$HB/bin/hbase" classpath > "$PROBE/hbase.classpath"
  CP="$(ls "$HB"/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')$(cat "$PROBE/hbase.classpath")"
  echo "$CP" > "$PROBE/probe.classpath"
  cp "$H/PeerProbe.java" "$H/JfrExtract.java" "$PROBE/"
  (cd "$PROBE" && run javac -cp "$CP" PeerProbe.java && run javac JfrExtract.java)
  ls -la "$PROBE"
  ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b' && echo "PORTS BUSY" || echo "ports free"
  ;;

variants)
  cd "$R/src" || exit 1
  F=hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/FSReplicationPeerStorage.java
  sed -n 221p "$F"
  for v in A U; do
    case $v in A) val='64 * 1024 * 1024';; U) val='Long.MAX_VALUE';; esac
    sed -i "221s#= 16 \* 1024 \* 1024;#= $val;#" "$F"
    sed -n 221p "$F"; git diff --stat
    run mvn -B -pl hbase-replication package -DskipTests -Dhadoop.profile=3.0 > "$D/variant-$v-mvn.log" 2>&1
    grep -E 'BUILD|ERROR' "$D/variant-$v-mvn.log" | head -5
    run cp hbase-replication/target/hbase-replication-2.6.7.jar "$JARS/hbase-replication-$v.jar"
    git checkout -- "$F"; sed -n 221p "$F"
  done
  run mvn -B -q -pl hbase-replication clean -Dhadoop.profile=3.0
  echo "git status after variants:"; git status --short
  for v in stock A U; do jcheck "$JARS/hbase-replication-$v.jar"; done
  ;;

run)
  export HBASE_CONF_DIR=$CONF
  CP=$(cat "$PROBE/probe.classpath")
  probe() { (cd "$PROBE" && java -Dlog4j2.level=WARN -cp "$CP:." PeerProbe "$@" 2>>"$OUT/probe-stderr.log"); }
  waitpid() { for i in $(seq 1 ${2:-120}); do kill -0 "$1" 2>/dev/null || return 0; sleep 1; done; return 1; }
  MLOG() { ls "$RUN"/logs/hbase-*-master-*.log 2>/dev/null | head -1; }
  start_hbase() {  # $1 = tag
    local tag=$1
    if ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; then echo "PORTS BUSY"; exit 5; fi
    mkdir -p "$OUT/$tag/jfr-repo"
    export HBASE_MASTER_OPTS="-XX:FlightRecorderOptions=repository=$OUT/$tag/jfr-repo -XX:StartFlightRecording=name=cap,settings=profile,disk=true,dumponexit=true,filename=$OUT/$tag/cap-exit.jfr -Xloggc:$OUT/$tag/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCTimeStamps"
    local t0=$(date +%s)
    "$HB/bin/start-hbase.sh"
    PID=$(cat "$RUN/pids/hbase-$USER-master.pid")
    for i in $(seq 1 150); do
      grep -q 'Master has completed initialization' "$(MLOG)" 2>/dev/null && break
      kill -0 "$PID" 2>/dev/null || break
      sleep 1
    done
    if grep -q 'Master has completed initialization' "$(MLOG)" 2>/dev/null; then
      echo "START $tag pid=$PID initialised after $(( $(date +%s) - t0 )) s"
    else
      echo "START $tag pid=$PID NOT initialised after $(( $(date +%s) - t0 )) s (alive: $(kill -0 $PID 2>/dev/null && echo yes || echo no))"
    fi
    ps -o args= -p "$PID" | tr ' ' '\n' | grep -E '^-Xm|^-XX:\+Use.*GC|StartFlight|loggc' | sed 's/^/  cmdline: /'
    $J8/jinfo -flag MaxHeapSize "$PID" 2>&1 | sed 's/^/  /'
    $J8/jcmd "$PID" JFR.check 2>&1 | tail -n +2 | sed 's/^/  /'
  }
  stop_hbase() {  # $1 = tag
    local tag=$1
    timeout 120 "$HB/bin/stop-hbase.sh" > "$OUT/$tag/stop.out" 2>&1
    if ! waitpid "$PID" 120; then echo "STOP $tag pid $PID still alive after stop; TERM"; kill "$PID"; waitpid "$PID" 60 || { echo "KILL -9"; kill -9 "$PID"; waitpid "$PID" 10; }; fi
    echo "STOP $tag pid $PID gone: $(kill -0 $PID 2>/dev/null && echo no || echo yes) $(ts)"
    cp "$RUN"/logs/*.log "$RUN"/logs/*.out "$OUT/$tag/" 2>/dev/null
  }
  one_case() {  # $1 = tag(jar)  $2 = L or 0 for the baseline  $3 = cap
    local tag=$1 L=$2 cap=$3 id
    if [ "$L" = 0 ]; then id=p0; else id=p$L; fi
    local pd=$RUN/root/peers/$id
    local t0=$(date +%s%3N)
    echo "--- CASE $tag L=$L id=$id start t0=$t0 $(date -u '+%T.%3N UTC')"
    if [ "$L" != 0 ]; then
      mkdir -p "$pd"
      python3 -c "import struct,sys; sys.stdout.buffer.write(struct.pack('>i', $L))" > "$pd/peer_config-0"
      echo "  crafted: $(stat -c '%s bytes' "$pd/peer_config-0") hex=$(od -An -tx1 "$pd/peer_config-0" | tr -d ' ')"
    fi
    $J8/jstat -gc "$PID" 1000 120 > "$OUT/$tag/jstat-$id.txt" 2>&1 &
    local jsp=$!
    local addres=$(probe add "$id" 60)
    echo "  $addres"
    local tu=$(date +%s%3N)
    if [ "$L" != 0 ] && [ -d "$pd" ] && [ "$(echo $addres | awk '{print $4}')" != OK ]; then   # A9: unblock only a blocked add
      echo "  peer dir after add: $(ls -la "$pd" | tail -n +2 | awk '{print $5, $9}' | tr '\n' ';')"
      rm -rf "$pd"; echo "  unblocked (rm -rf $pd) at $tu"
    fi
    [ "$L" != 0 ] && [ -d "$pd" ] && echo "  peer dir kept (add OK): $(ls -la "$pd" | tail -n +2 | awk '{print $5, $9}' | tr '\n' ';')"
    local remres=$(probe remove "$id")
    echo "  $remres"
    sleep 2
    local t1=$(date +%s%3N)
    kill "$jsp" 2>/dev/null; wait "$jsp" 2>/dev/null
    $J8/jcmd "$PID" JFR.dump name=cap filename="$OUT/$tag/cap-$id.jfr" > /dev/null 2>&1
    (cd "$PROBE" && java JfrExtract "$OUT/$tag/cap-$id.jfr" "$t0" "$t1" "$tag-$id") > "$OUT/$tag/jfr-$id.txt" 2>&1
    grep -E '^(ALLOC|SUMMARY)' "$OUT/$tag/jfr-$id.txt" | sed 's/^/  /' | cut -c1-400
    rm -f "$OUT/$tag/cap-$id.jfr"   # dumps are cumulative; the last one (cap-exit.jfr) is kept
    local nInv=0 nUpd=0
    if [ "$L" != 0 ]; then
      nInv=$(grep -c "Invalid file length $L, either less than 0 or greater then max allowed size $cap" "$(MLOG)")
      nUpd=$(grep -c "update peer storage for peer $id failed" "$(MLOG)")
      grep -E "Invalid file length $L,|update peer storage for peer $id failed" "$(MLOG)" | head -2 | cut -c1-300 | sed 's/^/  log: /'
    fi
    echo "CASE $tag cap=$cap L=$L id=$id add=[$(echo $addres | awk '{print $4}')] remove=[$(echo $remres | awk '{print $4}')] invalidLines=$nInv updateFailedLines=$nUpd t0=$t0 tunblock=$tu t1=$t1"
  }
  # cap per jar, for the log grep
  declare -A CAP=([stock]=16777216 [A]=67108864 [U]=9223372036854775807)
  for tag in stock A U; do
    mkdir -p "$OUT/$tag"
    echo "===== JAR $tag $(ts)"
    rm -rf "$RUN/root" "$RUN/wal" "$RUN/tmp" "$RUN/zk" "$RUN/logs" "$RUN/pids"
    cp "$JARS/hbase-replication-$tag.jar" "$HB/lib/hbase-replication-2.6.7.jar"
    jcheck "$HB/lib/hbase-replication-2.6.7.jar"
    start_hbase "$tag"
    one_case "$tag" 0 "${CAP[$tag]}"
    for L in 16777215 16777217 50331648 536870912; do one_case "$tag" "$L" "${CAP[$tag]}"; done
    echo "  peers dir now: $(ls "$RUN/root/peers" 2>&1 | tr '\n' ' ')"
    if [ "$tag" = stock ] && [ "${SKIP_ADDBIG:-0}" != 1 ]; then
      echo "--- ADDBIG (recorded only) $(ts)"
      tb0=$(date +%s%3N)
      echo "  $(probe addbig big 60)"
      echo "  peer dir: $(ls -la "$RUN/root/peers/big" 2>&1 | tail -n +2 | awk '{print $5, $9}' | tr '\n' ';')"
      tb1=$(date +%s%3N)
      $J8/jcmd "$PID" JFR.dump name=cap filename="$OUT/$tag/cap-big.jfr" > /dev/null 2>&1
      (cd "$PROBE" && java JfrExtract "$OUT/$tag/cap-big.jfr" "$tb0" "$tb1" "stock-big") > "$OUT/$tag/jfr-big.txt" 2>&1
      grep -E '^SUMMARY' "$OUT/$tag/jfr-big.txt" | sed 's/^/  /'; rm -f "$OUT/$tag/cap-big.jfr"
      grep -E "Invalid file length 167772|big" "$(MLOG)" | grep -E "Invalid|WARN|ERROR" | head -4 | cut -c1-300 | sed 's/^/  log: /'
      stop_hbase "$tag"
      mkdir -p "$OUT/stock-restart"; mv "$RUN/logs" "$OUT/stock-restart/logs-before"
      echo "--- ADDBIG restart $(ts)"
      tag2=stock-restart
      export HBASE_MASTER_OPTS="-Xloggc:$OUT/$tag2/gc.log -XX:+PrintGCDetails"
      t0=$(date +%s); "$HB/bin/start-hbase.sh"; PID=$(cat "$RUN/pids/hbase-$USER-master.pid")
      for i in $(seq 1 120); do
        L2=$(ls "$RUN"/logs/hbase-*-master-*.log 2>/dev/null | head -1)
        grep -qE 'Master has completed initialization|Invalid file length|ABORTING|Failed to become active' "$L2" 2>/dev/null && break
        kill -0 "$PID" 2>/dev/null || break; sleep 1
      done
      sleep 5
      L2=$(ls "$RUN"/logs/hbase-*-master-*.log 2>/dev/null | head -1)
      echo "  restart after $(( $(date +%s) - t0 )) s: initialised=$(grep -c 'Master has completed initialization' "$L2") invalid=$(grep -c 'Invalid file length' "$L2") alive=$(kill -0 $PID 2>/dev/null && echo yes || echo no)"
      grep -E 'Invalid file length|ABORTING|Cannot get the list of peers|Failed to become active' "$L2" | head -5 | cut -c1-300 | sed 's/^/  log: /'
      if kill -0 "$PID" 2>/dev/null; then stop_hbase "$tag2"; else cp "$RUN"/logs/* "$OUT/$tag2/" 2>/dev/null; echo "STOP $tag2 JVM already gone"; fi
    else
      stop_hbase "$tag"
    fi
  done
  cp "$JARS/hbase-replication-stock.jar" "$HB/lib/hbase-replication-2.6.7.jar"; jcheck "$HB/lib/hbase-replication-2.6.7.jar"
  echo "--- summary"; grep -h '^CASE' "$LOG"
  echo "--- after: java $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l); ports $(ss -ltn | grep -cE ':(2181|16000|16010|16020|16030)\b')"
  ;;
esac
echo "=== cluster-run.sh $MODE end $(ts)"
