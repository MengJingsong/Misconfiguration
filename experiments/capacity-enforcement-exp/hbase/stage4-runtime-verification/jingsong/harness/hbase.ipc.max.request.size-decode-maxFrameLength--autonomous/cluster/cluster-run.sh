#!/usr/bin/env bash
# Cluster tier (B3 as amended A3-A4), order 48, hbase.ipc.max.request.size-decode-maxFrameLength--autonomous.
# Runs ON the node (pc99). Pseudo-distributed HBase 2.6.7 (ZooKeeper, HMaster, one HRegionServer as separate JVMs,
# started with hbase-daemon.sh: ssh to localhost fails on these nodes). Usage:
#   cluster-run.sh precheck            copy the distribution, write conf + client conf, compile the tools, check ports
#   cluster-run.sh instcheck           pre-freeze: L=64 MiB; W2 F=48 MiB K=1 (accepted) and F=128 MiB K=1 (rejected), hold 30 s as in the run,
#                                      W1 n=2 (OK) and n=66 (rejected); then wipe the data dirs
#   cluster-run.sh run                 the frozen run: sessions L64, Ldef, L1G (B3e), each W2 F in {48,128,384} MiB, K=4,
#                                      hold 30 s, then W1; full stop between sessions
set -uo pipefail
MODE=${1:?precheck|instcheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS
JCMD=$JAVA_HOME/bin/jcmd
R=/mydata/jingsong-s4-hbase/hbase.ipc.max.request.size-decode-maxFrameLength-run1
HS=$R/harness/cluster; C=$R/cluster; H=$C/hbase; T=$C/tools
export HBASE_CONF_DIR=$C/conf HBASE_LOG_DIR=$C/logs HBASE_PID_DIR=$C/pids
CCONF=$C/client-conf
MIB=1048576
RSHOST=$(hostname -f)   # A3: the RegionServer binds its RPC port to the host address, not to localhost
mkdir -p "$C" "$C/out"
LOG=$C/cluster-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== cluster-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o48 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o48: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
ms() { date +%s%3N; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
nwarn() { local f n; f=$(rslog); n=0; [ -n "$f" ] && n=$(grep -c 'RPC data length of' "$f"); echo "${n:-0}"; }
rspid() { cat "$HBASE_PID_DIR"/hbase-$USER-regionserver.pid 2>/dev/null; }

site() {  # $1 = L in bytes or "default" (key absent)
  {
    echo '<?xml version="1.0"?>'; echo '<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>'; echo '<configuration>'
    p() { echo "  <property><name>$1</name><value>$2</value></property>"; }
    p hbase.cluster.distributed true
    p hbase.rootdir "file://$C/data/root"
    p hbase.wal.dir "file://$C/data/wal"
    p hbase.tmp.dir "$C/data/tmp"
    p hbase.zookeeper.property.dataDir "$C/data/zk"
    p hbase.unsafe.stream.capability.enforce false
    [ "$1" != default ] && p hbase.ipc.max.request.size "$1"
    echo '</configuration>'
  } > "$C/conf/hbase-site.xml"
  echo "hbase-site.xml for L=$1:"; grep -E 'max.request.size|distributed|rootdir' "$C/conf/hbase-site.xml"
}

start_cluster() {
  for d in zookeeper master regionserver; do run "$H/bin/hbase-daemon.sh" start $d; sleep 2; done
  local i
  for i in $(seq 1 90); do
    local st; st=$(echo "status" | "$H/bin/hbase" shell -n 2>/dev/null)   # no grep -q in the pipe (pipefail + SIGPIPE)
    if grep -q '1 active master, 0 backup masters, 1 servers' <<< "$st"; then
      echo "cluster up after $i status polls: $(date '+%T %Z')"; break; fi
    sleep 2
  done
  for i in $(seq 1 60); do curl -sf 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC' | grep -q receivedBytes && break; sleep 1; done
  RS=$(rspid); echo "RS pid=$RS"
  $JCMD "$RS" VM.flags | tr ' ' '\n' | grep -E 'MaxDirectMemorySize|MaxHeapSize|NativeMemoryTracking|UseConcMarkSweepGC'
  ps -o args= -p "$RS" | tr ' ' '\n' | grep -E '^-Xmx|MaxDirect|NativeMemory'
}

waitpid() { local p=$1 n=${2:-120} i; for i in $(seq 1 "$n"); do kill -0 "$p" 2>/dev/null || return 0; sleep 1; done; return 1; }
stop_cluster() {
  local rp mp zp
  rp=$(rspid); mp=$(cat "$HBASE_PID_DIR"/hbase-$USER-master.pid 2>/dev/null); zp=$(cat "$HBASE_PID_DIR"/hbase-$USER-zookeeper.pid 2>/dev/null)
  run "$H/bin/hbase" master stop --shutDownCluster
  [ -n "$rp" ] && { waitpid "$rp" 180 || { echo "RS $rp still up: kill"; kill "$rp"; waitpid "$rp" 30 || kill -9 "$rp"; }; }
  [ -n "$mp" ] && { waitpid "$mp" 120 || { echo "master $mp still up: kill"; kill "$mp"; waitpid "$mp" 30 || kill -9 "$mp"; }; }
  run "$H/bin/hbase-daemon.sh" stop zookeeper
  [ -n "$zp" ] && { waitpid "$zp" 60 || { kill "$zp"; waitpid "$zp" 30 || kill -9 "$zp"; }; }
  echo "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
  ss -ltn | grep -E ':(2181|16000|16010|16020|16030) ' || echo "no HBase port listening"
}

SAMPLER=
start_sampler() {  # $1 = session dir
  rm -f "$1/sampler.stop"
  setsid python3 "$HS/sampler.py" "$(rspid)" "$1/sampler.txt" "$1/sampler.stop" < /dev/null > "$1/sampler.err" 2>&1 &
  SAMPLER=$!; echo "sampler pid=$SAMPLER"
}
stop_sampler() { touch "$1/sampler.stop"; [ -n "$SAMPLER" ] && { waitpid "$SAMPLER" 20 || kill "$SAMPLER"; }; SAMPLER=; }

w2() {  # $1 = session dir, $2 = F bytes, $3 = K, $4 = hold s, $5 = run tag
  local O=$1/$5 F=$2 K=$3 HOLD=$4 RS n0 n1 sp i ok ready
  mkdir -p "$O"; RS=$(rspid)
  echo "--- W2 $5 F=$F K=$K hold=$HOLD start $(date '+%T %Z')"
  n0=$(nwarn); python3 "$HS/jmxread.py" > "$O/jmx-before.txt"; cat "$O/jmx-before.txt"
  $JCMD "$RS" VM.native_memory baseline > "$O/nmt-baseline.txt" 2>&1; echo "nmt baseline: $(tail -1 "$O/nmt-baseline.txt")"
  echo "t_start=$(ms)" > "$O/times.txt"
  java -cp "$T:$CP" SlowFrameSender "$RSHOST" 16020 ClientService "$F" "$K" "$HOLD" 200 $MIB > "$O/sender.out" 2>&1 &
  sp=$!
  ready=0
  for i in $(seq 1 3000); do   # every conn holding, or ended (write failed / closed / ended), <= 300 s
    ok=0
    for c in $(seq 0 $((K - 1))); do grep -qE "conn $c (sent .* holding|write failed|closed:|ended:)" "$O/sender.out" && ok=$((ok + 1)); done
    [ "$ok" -eq "$K" ] && { ready=1; break; }
    kill -0 $sp 2>/dev/null || break
    sleep 0.1
  done
  echo "t_ready=$(ms) ready=$ready" >> "$O/times.txt"
  sleep 15
  echo "t_diff=$(ms)" >> "$O/times.txt"
  $JCMD "$RS" VM.native_memory summary.diff scale=KB > "$O/nmt-diff.txt" 2>&1
  grep -E 'Total:|- +Internal' "$O/nmt-diff.txt"
  wait $sp; echo "t_sender_end=$(ms) rc=$?" >> "$O/times.txt"
  sleep 15
  python3 "$HS/jmxread.py" > "$O/jmx-after.txt"; cat "$O/jmx-after.txt"
  n1=$(nwarn); echo "warn lines n0=$n0 n1=$n1" >> "$O/times.txt"
  grep 'RPC data length of' "$(rslog)" | sed -n "$((n0 + 1)),${n1}p" > "$O/warn.txt"
  cat "$O/times.txt"; grep -vE 'O48-SEND [0-9]+ conn [0-9]+ header' "$O/sender.out" | cut -c1-300
  sleep 5
}

w1() {  # $1 = session dir, $2 = nCells, $3 = run tag
  local O=$1/$3 n0 n1
  mkdir -p "$O"
  echo "--- W1 $3 n=$2 start $(date '+%T %Z')"
  n0=$(nwarn); python3 "$HS/jmxread.py" > "$O/jmx-before.txt"; cat "$O/jmx-before.txt"
  echo "t_start=$(ms)" > "$O/times.txt"
  java -cp "$CCONF:$T:$CP" BigPut mr "$2" > "$O/put.out" 2>&1
  echo "t_end=$(ms) rc=$?" >> "$O/times.txt"
  grep -E '^O48-PUT' "$O/put.out" | cut -c1-600
  sleep 15
  python3 "$HS/jmxread.py" > "$O/jmx-after.txt"; cat "$O/jmx-after.txt"
  n1=$(nwarn); echo "warn lines n0=$n0 n1=$n1" >> "$O/times.txt"
  grep 'RPC data length of' "$(rslog)" | sed -n "$((n0 + 1)),${n1}p" > "$O/warn.txt"
  cut -c1-300 "$O/warn.txt"
  sleep 5
}

session() {  # $1 = tag, $2 = L ("default" or bytes), $3 = "create" or "", then W2 specs "F:K:HOLD:tag" and W1 specs "n:tag"
  local TAG=$1 S=$C/out/$1 L=$2 mk=$3; shift 3
  mkdir -p "$S"
  echo "=== session $TAG L=$L $(date '+%F %T %Z') epoch $(date +%s)"
  site "$L"; cp "$C/conf/hbase-site.xml" "$S/hbase-site.xml"
  start_cluster 2>&1 | tee "$S/start.txt"
  if [ "$mk" = create ]; then
    echo "create 'mr', {NAME => 'f'}, {SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}" | "$H/bin/hbase" shell -n 2>&1 | grep -vE '^\s*$|SLF4J' | tail -5
  fi
  echo "describe 'mr'" | "$H/bin/hbase" shell -n 2>&1 | grep -E 'SPLIT_POLICY|NAME' | head -3 | cut -c1-300
  start_sampler "$S"
  sleep 20
  local spec
  for spec in "$@"; do
    case $spec in
      W2:*) IFS=: read -r _ F K HOLD tag <<< "$spec"; w2 "$S" "$F" "$K" "$HOLD" "$tag" ;;
      W1:*) IFS=: read -r _ n tag <<< "$spec"; w1 "$S" "$n" "$tag" ;;
    esac
  done
  stop_sampler "$S"
  stop_cluster
  cp "$(rslog)" "$S/rs.log.copy"
  grep -hE 'RPC data length of|for buffer allocation|BigRequest header|RequestTooBig|OutOfDirect|OutOfMemory|caught unexpected' "$S/rs.log.copy" | cut -c1-400 > "$S/rs-log-excerpt.txt"
}

case $MODE in
  precheck)
    [ -e "$H" ] || run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"
    [ -e "$C/conf" ] || run cp -r "$H/conf" "$C/conf"
    cat >> "$C/conf/hbase-env.sh" <<ENV
# --- stage-4 o48 (B3a as amended A3) ---
export HBASE_HEAPSIZE=2G
export HBASE_OFFHEAPSIZE=6G
export HBASE_LOG_DIR=$C/logs
export HBASE_PID_DIR=$C/pids
export HBASE_MANAGES_ZK=true
export HBASE_REGIONSERVER_OPTS="\$HBASE_REGIONSERVER_OPTS -XX:NativeMemoryTracking=summary"
ENV
    grep -vE '^\s*#|^\s*$' "$C/conf/hbase-env.sh"
    site default
    mkdir -p "$CCONF"
    cat > "$CCONF/hbase-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
  <property><name>hbase.rpc.timeout</name><value>120000</value></property>
  <property><name>hbase.client.retries.number</name><value>3</value></property>
  <property><name>hbase.client.operation.timeout</name><value>300000</value></property>
</configuration>
XML
    mkdir -p "$T"
    CP0=$("$H/bin/hbase" --internal-classpath classpath)
    run javac -nowarn -cp "$CP0" -d "$T" "$HS/SlowFrameSender.java" "$HS/BigPut.java"
    ls -la "$T"
    "$H/bin/hbase" version 2>&1 | head -1
    ss -ltn | grep -E ':(2181|16000|16010|16020|16030) ' || echo "ports 2181/16000/16010/16020/16030 free"
    df -h /mydata | tail -1; free -g | head -2
    ;;
  instcheck|run)
    LJ=$(ls "$H"/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')
    CP="$LJ$("$H/bin/hbase" --internal-classpath classpath)"
    ss -ltn | grep -E ':(2181|16000|16010|16020|16030) ' && { echo "port busy"; exit 5; }
    if [ "$MODE" = instcheck ]; then
      session IC 67108864 create "W2:$((48 * MIB)):1:30:w2-F48-K1" "W2:$((128 * MIB)):1:30:w2-F128-K1" "W1:2:w1-n2" "W1:66:w1-n66"
      echo "wiping instcheck data dirs and logs (kept in out/IC)"
      rm -rf "${C:?}/data" "${C:?}/logs" "${C:?}/pids"
    else
      session L64 67108864 create "W2:$((48 * MIB)):4:30:w2-F48" "W2:$((128 * MIB)):4:30:w2-F128" "W2:$((384 * MIB)):4:30:w2-F384" "W1:62:w1-n62" "W1:66:w1-n66"
      session Ldef default "" "W2:$((48 * MIB)):4:30:w2-F48" "W2:$((128 * MIB)):4:30:w2-F128" "W2:$((384 * MIB)):4:30:w2-F384" "W1:254:w1-n254" "W1:258:w1-n258"
      session L1G 1073741824 "" "W2:$((48 * MIB)):4:30:w2-F48" "W2:$((128 * MIB)):4:30:w2-F128" "W2:$((384 * MIB)):4:30:w2-F384" "W1:258:w1-n258"
    fi
    ;;
esac
echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
echo "=== cluster-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
