#!/usr/bin/env bash
# Cluster tier (B3 as amended A3-A4), order 56, hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous.
# Runs ON the node (pc72). Pseudo-distributed HBase 2.6.7 from the node's built distribution (copied into the run
# folder): HQuorumPeer, HMaster, HRegionServer as separate JVMs, started with hbase-daemon.sh (ssh to localhost fails
# on these nodes), ports as filed (ZK 12181, master 17000/17010, RS 17020/17030). Usage:
#   cluster-run.sh precheck    copy the distribution, write conf, compile the sender, check ports (no reading)
#   cluster-run.sh instcheck   pre-freeze, values NOT in the run: session IC M=32 MiB (W2a, W2b, W2c, W1 n=24 x1 /
#                              n=40 x1) and session ICD (key absent) with a W2d-type frame L=48 MiB+1, B=48 MiB;
#                              then the data dirs are wiped
#   cluster-run.sh run         the frozen run: sessions M16, M64, M128 (W2a, W2b, W2c, then W1 3 x n_under,
#                              3 x n_over), then session Mdef (key absent) with W2d
set -uo pipefail
MODE=${1:?precheck|instcheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
JVM="python3 $LIB/jvm.py"
R=/mydata/jingsong-s4-hbase/hbase.ipc.max.request.size-decode-maxFrameLength-2-run1
HS=$R/harness/cluster; C=$R/cluster; HB=$C/hbase-2.6.7; T=$C/tool
export HBASE_CONF_DIR=$HB/conf
MIB=1048576
RSHOST=$(hostname -f)   # A3: the RegionServer binds its RPC port to the host address, not to localhost
PORTS='12181|17000|17010|17020|17030'
IPC='Hadoop:service=HBase,name=RegionServer,sub=IPC'
mkdir -p "$C" "$C/out"
LOG=$C/cluster-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== cluster-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o56 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o56: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
ms() { date +%s%3N; }
rslog() { ls "$C"/logs/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
nwarn() { local f n=0; f=$(rslog); [ -n "$f" ] && n=$(grep -c 'RPC data length of' "$f"); echo "${n:-0}"; }
rspid() { cat "$C"/pids/hbase-$USER-regionserver.pid 2>/dev/null; }
ipcjmx() { $JVM http-jmx "http://localhost:17030/jmx" "$IPC" 2>&1 | python3 -c '
import sys, json, time
try:
    b = json.load(sys.stdin)["beans"][0]
except Exception as e:
    b = {}
print("JMX ms=%d receivedBytes=%s requestTooBig=%s RequestSize_max=%s RequestSize_num_ops=%s nettyDirectMemoryUsage=%s numOpenConnections=%s" % (
    int(time.time() * 1000), b.get("receivedBytes", "NA"), b.get("exceptions.requestTooBig", "NA"),
    b.get("RequestSize_max", "NA"), b.get("RequestSize_num_ops", "NA"), b.get("nettyDirectMemoryUsage", "NA"),
    b.get("numOpenConnections", "NA")))'; }

site() {  # $1 = M in bytes or "default" (key absent); literal paths (B3a)
  {
    echo '<?xml version="1.0"?>'; echo '<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>'; echo '<configuration>'
    p() { echo "  <property><name>$1</name><value>$2</value></property>"; }
    p hbase.cluster.distributed true
    p hbase.rootdir "file://$C/root"
    p hbase.wal.dir "file://$C/wal"
    p hbase.tmp.dir "$C/tmp"
    p hbase.zookeeper.quorum localhost
    p hbase.zookeeper.property.clientPort 12181
    p hbase.zookeeper.property.dataDir "$C/zk"
    p hbase.unsafe.stream.capability.enforce false
    p hbase.master.port 17000
    p hbase.master.info.port 17010
    p hbase.regionserver.port 17020
    p hbase.regionserver.info.port 17030
    [ "$1" != default ] && p hbase.ipc.max.request.size "$1"
    echo '</configuration>'
  } > "$HB/conf/hbase-site.xml"
  echo "hbase-site.xml for M=$1:"; grep -E 'max.request.size|distributed|rootdir|port' "$HB/conf/hbase-site.xml"
}

start_cluster() {
  for d in zookeeper master regionserver; do run "$HB/bin/hbase-daemon.sh" start $d; sleep 2; done
  local i st
  for i in $(seq 1 90); do
    st=$(echo "status" | "$HB/bin/hbase" shell -n 2>/dev/null)   # no grep -q in a pipe (pipefail + SIGPIPE)
    if grep -q '1 active master, 0 backup masters, 1 servers' <<< "$st"; then
      echo "cluster up after $i status polls: $(date '+%T %Z')"; break; fi
    sleep 2
  done
  $JVM wait-port "$RSHOST" 17020 --timeout 60 | tr -d '\n'; echo
  RS=$(rspid); echo "RS pid=$RS"
  $JAVA_HOME/bin/jcmd "$RS" VM.flags | tr ' ' '\n' | grep -E 'MaxDirectMemorySize|MaxHeapSize|NativeMemoryTracking|UseConcMarkSweepGC|InitialHeapSize'
  ps -o args= -p "$RS" | tr ' ' '\n' | grep -E '^-Xm[sx]|MaxDirect|NativeMemory'
}

stop_cluster() {
  local rp mp zp
  rp=$(rspid); mp=$(cat "$C"/pids/hbase-$USER-master.pid 2>/dev/null); zp=$(cat "$C"/pids/hbase-$USER-zookeeper.pid 2>/dev/null)
  run "$HB/bin/hbase" master stop --shutDownCluster
  [ -n "$rp" ] && { $JVM wait-exit "$rp" --timeout 180 >/dev/null || { echo "RS $rp still up: kill"; kill "$rp"; $JVM wait-exit "$rp" --timeout 30 >/dev/null || kill -9 "$rp"; }; }
  [ -n "$mp" ] && { $JVM wait-exit "$mp" --timeout 120 >/dev/null || { echo "master $mp still up: kill"; kill "$mp"; $JVM wait-exit "$mp" --timeout 30 >/dev/null || kill -9 "$mp"; }; }
  run "$HB/bin/hbase-daemon.sh" stop zookeeper
  [ -n "$zp" ] && { $JVM wait-exit "$zp" --timeout 60 >/dev/null || { kill "$zp"; $JVM wait-exit "$zp" --timeout 30 >/dev/null || kill -9 "$zp"; }; }
  echo "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
  ss -ltn | grep -E ":($PORTS) " || echo "no HBase port listening"
}

POLL=
start_poll() {  # $1 = session dir; 1 s attach poll of the IPC bean for up to 1500 s (recorded only, A4)
  setsid $JVM poll "$(rspid)" 1000 1500 "$IPC#nettyDirectMemoryUsage" "$IPC#exceptions.requestTooBig" \
    "$IPC#RequestSize_max" "$IPC#RequestSize_num_ops" "$IPC#receivedBytes" "$IPC#numOpenConnections" \
    < /dev/null > "$1/poll.tsv" 2> "$1/poll.err" &
  POLL=$!; echo "poll pid=$POLL"
}
stop_poll() { [ -n "$POLL" ] && { kill "$POLL" 2>/dev/null; sleep 1; pkill -P "$POLL" 2>/dev/null; kill -9 "$POLL" 2>/dev/null; }; POLL=
  ps -u "$USER" -o pid,cmd | grep -E '[J]mxAttach|[j]vm.py poll' && { echo "poll leftovers: kill"; ps -u "$USER" -o pid,cmd | awk '/[J]mxAttach|[j]vm.py poll/{print $1}' | xargs -r kill; } ; true; }

reading() {  # $1 = file prefix; NMT/BufferPool via measure-lib direct, /proc via measure-lib proc
  local RS; RS=$(rspid)
  echo "t_ms=$(ms)" > "$1.time"
  $JVM direct "$RS" > "$1.direct.json" 2>&1
  $JVM proc "$RS" > "$1.proc.json" 2>&1
  python3 -c "import json,sys; d=json.load(open('$1.direct.json')); print('$(basename $1) Internal.committed=%s' % d['nmt']['Internal']['committed'])" 2>&1
}

w2() {  # $1 = session dir, $2 = tag, $3 = L, $4 = B, $5 = K, $6 = hold s
  local O=$1/$2 L=$3 B=$4 K=$5 HOLD=$6 n0 n1 sp
  mkdir -p "$O"
  echo "--- W2 $2 L=$L B=$B K=$K hold=$HOLD start $(date '+%T %Z')"
  n0=$(nwarn); ipcjmx > "$O/jmx-before.txt"
  reading "$O/base"
  echo "t_start=$(ms)" > "$O/times.txt"
  java -cp "$CP:$T" org.apache.hadoop.hbase.ipc.O56StallSender "$RSHOST" 17020 ClientService Get "$L" "$B" "$K" "$HOLD" \
    > "$O/sender.out" 2>&1 &
  sp=$!
  if [ "$HOLD" -ge 25 ]; then
    sleep 20
    echo "t_hold=$(ms)" >> "$O/times.txt"
    reading "$O/hold"
  fi
  wait $sp; echo "t_sender_end=$(ms) rc=$?" >> "$O/times.txt"
  sleep 10
  echo "t_after=$(ms)" >> "$O/times.txt"
  reading "$O/after"
  ipcjmx > "$O/jmx-after.txt"
  n1=$(nwarn); echo "warn lines n0=$n0 n1=$n1" >> "$O/times.txt"
  grep 'RPC data length of' "$(rslog)" | sed -n "$((n0 + 1)),${n1}p" > "$O/warn.txt"
  cat "$O/times.txt" "$O/jmx-before.txt" "$O/jmx-after.txt"; cut -c1-300 "$O/warn.txt"; tail -3 "$O/sender.out" | cut -c1-300
  grep -h WRITE_STOPPED "$O/sender.out" | cut -c1-200
  sleep 3
}

w1() {  # $1 = session dir, $2 = "n_under n_over", $3 = repetitions; B3c W1 through the hbase shell (Appendix C)
  local O=$1/w1 nu no rep i n0 n1 k=0
  read -r nu no <<< "$2"; rep=$3
  mkdir -p "$O"
  echo "--- W1 n_under=$nu n_over=$no x$rep start $(date '+%T %Z')"
  sleep 12   # JMX values are cached ~10 s: read the 'before' value after a quiet interval
  n0=$(nwarn); ipcjmx > "$O/jmx-before.txt"; cat "$O/jmx-before.txt"
  echo "t_start=$(ms)" > "$O/times.txt"
  for n in $nu $no; do
    for i in $(seq 1 "$rep"); do
      k=$((k + 1))
      echo "t_put${k}_start=$(ms) n=$n" >> "$O/times.txt"
      (cd "$O" && NCELLS=$n "$HB/bin/hbase" shell -n "$HS/put_big.rb" > "$O/put-$k-n$n.out" 2>&1)
      echo "t_put${k}_end=$(ms) rc=$?" >> "$O/times.txt"
      grep -h '^RESULT' "$O/put-$k-n$n.out" | cut -c1-400
    done
  done
  echo "t_end=$(ms)" >> "$O/times.txt"
  sleep 25
  ipcjmx > "$O/jmx-after.txt"; cat "$O/jmx-after.txt"
  n1=$(nwarn); echo "warn lines n0=$n0 n1=$n1" >> "$O/times.txt"
  grep 'RPC data length of' "$(rslog)" | sed -n "$((n0 + 1)),${n1}p" > "$O/warn.txt"
  cut -c1-300 "$O/warn.txt"
}

session() {  # $1 = tag, $2 = M ("default" or bytes), $3 = "create" or "", $4 = warm-up L, then specs:
             #   W2:tag:L:B:K:hold   W1:n_under:n_over:rep
  local TAG=$1 S=$C/out/$1 M=$2 mk=$3 WL=$4 spec; shift 4
  mkdir -p "$S"
  echo "=== session $TAG M=$M $(date '+%F %T %Z') epoch $(date +%s)"
  site "$M"; cp "$HB/conf/hbase-site.xml" "$S/hbase-site.xml"
  ss -ltn | grep -E ":($PORTS) " && { echo "port busy"; exit 5; }
  start_cluster 2>&1 | tee "$S/start.txt"
  if [ "$mk" = create ]; then   # A3: one region, no compactions (quiet server during W2, B3h)
    echo "create 'o56', {NAME => 'f'}, {SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy', COMPACTION_ENABLED => false}" \
      | "$HB/bin/hbase" shell -n 2>&1 | grep -vE '^\s*$|SLF4J' | tail -3
  fi
  echo "describe 'o56'" | "$HB/bin/hbase" shell -n 2>&1 | grep -E 'SPLIT_POLICY|COMPACTION|NAME =>' | head -3 | cut -c1-300 | tee "$S/describe.txt"
  $JVM direct "$(rspid)" > "$S/agent-start.json" 2>&1   # starts the RS local JMX agent before any baseline
  start_poll "$S"
  sleep 20
  echo "--- warm-up (W2b-type, hold 5 s, discarded)"
  w2 "$S" warmup "$WL" "$((WL - 1))" 1 5
  for spec in "$@"; do
    case $spec in
      W2:*) IFS=: read -r _ tag L B K HOLD <<< "$spec"; w2 "$S" "$tag" "$L" "$B" "$K" "$HOLD" ;;
      W1:*) IFS=: read -r _ nu no rep <<< "$spec"; w1 "$S" "$nu $no" "$rep" ;;
    esac
  done
  stop_poll
  stop_cluster
  cp "$(rslog)" "$S/rs.log.copy"
  grep -hE 'RPC data length of|for buffer allocation|BigRequest header|RequestTooBig|OutOfDirect|OutOfMemory|caught unexpected|ERROR' "$S/rs.log.copy" | cut -c1-400 > "$S/rs-log-excerpt.txt"
  mkdir -p "$S/logs"; mv "$C"/logs/* "$S/logs/" 2>/dev/null
}

case $MODE in
  a6)
    # A6 (2026-12-08, after the freeze): RegionServer heap 2g -> 8g on the existing distribution copy
    run sed -i 's/^export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g /export HBASE_REGIONSERVER_OPTS="-Xms8g -Xmx8g /' "$HB/conf/hbase-env.sh"
    grep -vE '^\s*#|^\s*$' "$HB/conf/hbase-env.sh"
    ;;
  precheck)
    [ -e "$HB" ] || run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$HB"
    cat >> "$HB/conf/hbase-env.sh" <<ENV
# --- stage-4 o56 (B3a as filed) ---
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_LOG_DIR=$C/logs
export HBASE_PID_DIR=$C/pids
export HBASE_HEAPSIZE=1G
export HBASE_REGIONSERVER_OPTS="-Xms8g -Xmx8g -XX:MaxDirectMemorySize=1536m -XX:NativeMemoryTracking=summary"
ENV
    grep -vE '^\s*#|^\s*$' "$HB/conf/hbase-env.sh"
    site default
    mkdir -p "$T" "$C"/{root,wal,tmp,zk,logs,pids}
    CP0=$("$HB/bin/hbase" --internal-classpath classpath)
    run javac -nowarn -cp "$CP0" -d "$T" "$HS/O56StallSender.java"
    find "$T" -name '*.class' | head
    "$HB/bin/hbase" version 2>&1 | head -1
    ss -ltn | grep -E ":($PORTS) " || echo "ports $PORTS free"
    $JVM version > "$C/measure-lib.version"; cat "$C/measure-lib.version"
    df -h /mydata | tail -1; free -g | head -2
    ;;
  instcheck|run)
    LJ=$(ls "$HB"/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')
    CP="$LJ$("$HB/bin/hbase" --internal-classpath classpath)"
    if [ "$MODE" = instcheck ]; then
      M=$((32 * MIB))
      session IC $M create $((M + 1)) "W2:w2a:$M:$((M - 1)):1:30" "W2:w2b:$((M + 1)):$M:1:30" "W2:w2c:$M:$((M - 1)):4:30" "W1:24:40:1"
      session ICD default "" $((256 * MIB + 1)) "W2:w2d:$((48 * MIB + 1)):$((48 * MIB)):1:30"
      echo "wiping instcheck data dirs (logs kept in out/IC*)"
      rm -rf "${C:?}/root" "${C:?}/wal" "${C:?}/tmp" "${C:?}/zk" "${C:?}/pids"; mkdir -p "$C"/{root,wal,tmp,zk,logs,pids}
    else
      for MM in 16 64 128; do
        M=$((MM * MIB)); mk=""; [ "$MM" = 16 ] && mk=create
        session M$MM $M "$mk" $((M + 1)) "W2:w2a:$M:$((M - 1)):1:30" "W2:w2b:$((M + 1)):$M:1:30" "W2:w2c:$M:$((M - 1)):4:30" \
          "W1:$((MM * 3 / 4)):$((MM * 5 / 4)):3"
      done
      session Mdef default "" $((256 * MIB + 1)) "W2:w2d:67108865:67108864:1:30"
    fi
    ;;
esac
echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
echo "=== cluster-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
