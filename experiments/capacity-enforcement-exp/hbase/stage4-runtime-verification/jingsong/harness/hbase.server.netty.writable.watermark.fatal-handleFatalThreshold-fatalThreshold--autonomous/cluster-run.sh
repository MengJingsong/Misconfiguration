#!/usr/bin/env bash
# Cluster tier (B3 as amended A1, A7-A10), order 49. Runs ON the node (pc75).
# Usage: cluster-run.sh setup | start | instcheck | run | stop | wipe
#   setup:     copy the node's built distribution into the run folder, write conf (B3a), compile the client (B3c).
#   start:     start ZooKeeper, master, regionserver with hbase-daemon.sh; create t49 with one 1 MiB cell; flush.
#   instcheck: pre-freeze instrument check: arms F=0 and F=16 MiB with K=48, 8 s run, 20 s hold, histogram at +12 s.
#   run:       discarded warm-up (F=0, K=256, 10 s), then arms F=0, 32 MiB, 128 MiB, 512 MiB (K=256, 10 s, hold 60 s,
#              readings at STOP+45 s), each F applied online (update_all_config) and confirmed in the RS log.
#   stop:      stop regionserver/master (master stop --shutDownCluster) and ZooKeeper; wait for every JVM to exit.
set -uo pipefail
MODE=${1:?setup|start|instcheck|run|stop|wipe}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS
R=/mydata/jingsong-s4-hbase/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-run1
HS=$R/harness; H=$R/hbase; C=$R/conf; CL=$R/client; D=$R/cluster
export HBASE_CONF_DIR=$C HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids
JCMD=$JAVA_HOME/bin/jcmd
mkdir -p "$D"
LOG=$D/cluster-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== cluster-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o49 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o49: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
rspid() { cat "$HBASE_PID_DIR"/hbase-*-regionserver.pid 2>/dev/null; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
JP=""; CPID=""
cleanup() {
  [ -n "$JP" ] && kill "$JP" 2>/dev/null
  if [ -n "$CPID" ] && kill -0 "$CPID" 2>/dev/null; then kill -CONT "$CPID"; kill "$CPID"; sleep 2; kill -9 "$CPID" 2>/dev/null; fi
}
trap cleanup EXIT
setf() {   # set fatal in hbase-site.xml
  sed -i "/<name>hbase.server.netty.writable.watermark.fatal<\/name>/{n;s#<value>[^<]*</value>#<value>$1</value>#}" "$C/hbase-site.xml"
  grep -A1 'watermark.fatal' "$C/hbase-site.xml" | tr -d ' \n'; echo
}
applyf() { # $1 = F ; apply online and confirm in the RS log
  local F=$1 L0; L0=$(wc -l < "$(rslog)")
  setf "$F"
  echo "update_all_config" | run "$H/bin/hbase" shell -n > "$2/update-config.out" 2>&1
  local want; if [ "$F" -le 0 ]; then want='fatal=disabled'; else want="fatal=$F"; fi
  for i in $(seq 1 60); do
    if tail -n +$((L0+1)) "$(rslog)" | grep -q "Updated netty outbound write buffer watermarks: .*$want\$"; then
      echo "CONFIRMED $want after ${i}s"; tail -n +$((L0+1)) "$(rslog)" | grep 'Updated netty outbound' | tee "$2/confirm.txt"; return 0; fi
    sleep 1
  done
  echo "NOT CONFIRMED $want"; return 1
}
hist() {   # $1 = out file: GC + finalization + live histogram (forced full GC); keep the needed rows and Total
  local P; P=$(rspid)
  $JCMD "$P" GC.run > /dev/null; $JCMD "$P" GC.run_finalization > /dev/null; $JCMD "$P" GC.run > /dev/null
  echo "epoch $(date +%s.%N)" > "$1"
  $JCMD "$P" GC.class_histogram > "$1.full"
  grep -E ' \[B$| org\.apache\.hadoop\.hbase\.ipc\.NettyServerCall$| java\.nio\.DirectByteBuffer$| java\.nio\.HeapByteBuffer$|^Total ' "$1.full" >> "$1"
  gzip -f "$1.full"
  cat "$1"
}
arm() {   # $1 label  $2 F  $3 K  $4 run_s  $5 hold_s  $6 read_at_s  $7 apply(1/0)
  local L=$1 F=$2 K=$3 RS=$4 HOLD=$5 AT=$6 AP=$7 A=$D/$1; mkdir -p "$A"
  echo "##### arm $L F=$F K=$K run=$RS hold=$HOLD read_at=$AT epoch $(date +%s)"
  { echo "label=$L"; echo "F=$F"; echo "K=$K"; echo "run_s=$RS"; echo "hold_s=$HOLD"; echo "read_at_s=$AT"; } > "$A/meta.txt"
  if [ "$AP" = 1 ]; then applyf "$F" "$A" || { echo "config_confirmed=0" >> "$A/meta.txt"; return 1; }; echo "config_confirmed=1" >> "$A/meta.txt"
  else curl -s http://localhost:16030/conf | grep -o '<name>hbase.server.netty.writable.watermark.fatal</name><value>[^<]*</value>' | tee "$A/conf-check.txt"
       grep -q "<value>$F</value>" "$A/conf-check.txt" && echo "config_confirmed=1" >> "$A/meta.txt" || echo "config_confirmed=0" >> "$A/meta.txt"; fi
  echo "logl0=$(wc -l < "$(rslog)")" >> "$A/meta.txt"
  hist "$A/hist-base.txt"
  python3 "$HS/jmxpoll.py" "$A/jmx-base.jsonl" once
  python3 "$HS/jmxpoll.py" "$A/jmx.jsonl" & JP=$!
  echo "client_start=$(date +%s.%N)" >> "$A/meta.txt"
  nohup java -Xmx1g -cp "$CP" SlowReaderGets t49 "$K" > "$A/client.out" 2> "$A/client.err" < /dev/null & CPID=$!
  echo "client_pid=$CPID" >> "$A/meta.txt"
  sleep "$RS"
  echo "stop=$(date +%s.%N)" >> "$A/meta.txt"
  kill -STOP "$CPID"; ps -o pid,stat,cmd -p "$CPID" | cut -c1-80
  echo "client_state=$(ps -o stat= -p "$CPID")" >> "$A/meta.txt"
  sleep "$AT"
  echo "read=$(date +%s.%N)" >> "$A/meta.txt"
  python3 "$HS/jmxpoll.py" "$A/jmx-read.jsonl" once
  ss -tn "sport = :16020" > "$A/ss-read.txt" 2>&1
  hist "$A/hist-read.txt"
  python3 "$HS/jmxpoll.py" "$A/jmx-read.jsonl" once
  local now; now=$(date +%s); local endt; endt=$(python3 -c "print(int(float('$(grep ^stop= "$A/meta.txt" | cut -d= -f2)')+$HOLD))")
  [ "$endt" -gt "$now" ] && sleep $((endt-now))
  echo "cont=$(date +%s.%N)" >> "$A/meta.txt"
  kill -CONT "$CPID"; sleep 2; kill "$CPID"
  for i in $(seq 1 30); do kill -0 "$CPID" 2>/dev/null || break; sleep 1; done
  kill -0 "$CPID" 2>/dev/null && { kill -9 "$CPID"; echo "client killed -9"; }
  wait "$CPID" 2>/dev/null; CPID=""
  sleep 15
  kill "$JP" 2>/dev/null; wait "$JP" 2>/dev/null; JP=""
  python3 "$HS/jmxpoll.py" "$A/jmx-after.jsonl" once
  echo "logl1=$(wc -l < "$(rslog)")" >> "$A/meta.txt"
  local l0 l1; l0=$(grep ^logl0= "$A/meta.txt" | cut -d= -f2); l1=$(grep ^logl1= "$A/meta.txt" | cut -d= -f2)
  sed -n "$((l0+1)),${l1}p" "$(rslog)" > "$A/rs-log-slice.full"
  grep -E 'Closing connection because outbound buffer size|Updated netty outbound|Pool already reached|ERROR|Exception' "$A/rs-log-slice.full" | cut -c1-400 > "$A/rs-log-slice.txt"
  gzip -f "$A/rs-log-slice.full"
  echo "warn_lines=$(grep -c 'Closing connection because outbound buffer size' "$A/rs-log-slice.txt")"
  tail -3 "$A/client.out"; tail -3 "$A/client.err" | cut -c1-300
  tail -1 "$A/jmx-after.jsonl"
  echo "##### arm $L end epoch $(date +%s)"
}
CP="$CL:$(ls "$H"/lib/client-facing-thirdparty/log4j*.jar 2>/dev/null | tr '\n' ':')$( [ -x "$H/bin/hbase" ] && "$H/bin/hbase" classpath 2>/dev/null)"
case $MODE in
  setup)
    [ -e "$H" ] || run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"
    rm -rf "$C"; cp -r "$H/conf" "$C"
    cat > "$C/hbase-site.xml" <<XML
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
  <property>
    <name>hbase.cluster.distributed</name>
    <value>true</value>
  </property>
  <property>
    <name>hbase.rootdir</name>
    <value>file://$R/data/hbase</value>
  </property>
  <property>
    <name>hbase.tmp.dir</name>
    <value>$R/tmp</value>
  </property>
  <property>
    <name>hbase.zookeeper.property.dataDir</name>
    <value>$R/zk</value>
  </property>
  <property>
    <name>hbase.unsafe.stream.capability.enforce</name>
    <value>false</value>
  </property>
  <property>
    <name>hbase.server.netty.writable.watermark.fatal</name>
    <value>0</value>
  </property>
</configuration>
XML
    cat >> "$C/hbase-env.sh" <<ENV
# order 49 (B3a as filed; directories in the run folder)
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_HEAPSIZE=2G
export HBASE_OFFHEAPSIZE=1G
export HBASE_LOG_DIR=$R/logs
export HBASE_PID_DIR=$R/pids
export HBASE_MANAGES_ZK=true
ENV
    mkdir -p "$CL"; cp "$HS/SlowReaderGets.java" "$CL/"
    CPC="$("$H/bin/hbase" classpath)"
    run javac -cp "$CPC" -d "$CL" "$CL/SlowReaderGets.java"
    ls -la "$CL"; "$H/bin/hbase" version 2>&1 | head -1; diff <(tail -8 "$C/hbase-env.sh") /dev/null | head -10
    ;;
  start)
    ss -ltn | grep -E ':(2181|16000|16010|16020|16030) ' && { echo "port busy"; exit 5; }
    # defect D2 (2026-12-08): the instcheck's last online change (16 MiB) stayed in conf/hbase-site.xml; reset to B3a's 0
    setf 0
    for d in zookeeper master regionserver; do run "$H/bin/hbase-daemon.sh" --config "$C" start $d; sleep 3; done
    for i in $(seq 1 120); do grep -q 'Master has completed initialization' "$HBASE_LOG_DIR"/hbase-*-master-*.log 2>/dev/null && break; sleep 1; done
    echo "master initialized after ~${i}s"
    ps -eo pid,args | awk '/[j]ava/ {print $1, $NF}'
    for p in "$HBASE_PID_DIR"/*.pid; do P=$(cat "$p"); echo "$p $P $($JCMD "$P" VM.flags 2>/dev/null | tr ' ' '\n' | grep -E 'MaxHeapSize|MaxDirectMemorySize|UseConcMarkSweepGC|UseG1GC' | tr '\n' ' ')"; done
    cat > "$D/setup.rb" <<'RB'
create 't49', 'f'
put 't49', 'r', 'f:q', 'x' * 1048576
flush 't49'
puts "VALUELEN=" + get_table('t49').table.get(org.apache.hadoop.hbase.client.Get.new('r'.to_java_bytes)).getValue('f'.to_java_bytes, 'q'.to_java_bytes).length.to_s
exit
RB
    run "$H/bin/hbase" shell -n "$D/setup.rb" > "$D/setup-shell.out" 2>&1; grep -E 'VALUELEN|ERROR|rror' "$D/setup-shell.out" | head
    ls -la "$R"/data/hbase/data/default/t49/*/f/ 2>/dev/null
    ;;
  instcheck)
    arm ic-F0 0 48 8 20 12 0
    arm ic-F16m 16777216 48 8 20 12 1
    ;;
  run)
    arm warmup 0 256 10 20 12 0
    arm F0 0 256 10 60 45 0
    arm F32m 33554432 256 10 60 45 1
    arm F128m 134217728 256 10 60 45 1
    arm F512m 536870912 256 10 60 45 1
    ;;
  stop)
    run "$H/bin/hbase" master stop --shutDownCluster
    for p in "$HBASE_PID_DIR"/hbase-*-regionserver.pid "$HBASE_PID_DIR"/hbase-*-master.pid; do
      P=$(cat "$p" 2>/dev/null) || continue; for i in $(seq 1 90); do kill -0 "$P" 2>/dev/null || break; sleep 1; done; done
    run "$H/bin/hbase-daemon.sh" --config "$C" stop zookeeper
    sleep 3
    for P in $(ps -eo user,pid,comm | awk -v u="$(id -un)" '$1==u && $3=="java"{print $2}'); do echo "left java $P: $(ps -o args= -p $P | cut -c1-150)"; done
    ;;
  wipe)
    rm -rf "${R:?}/data" "${R:?}/zk" "${R:?}/tmp" "${R:?}/pids"
    ;;
esac
echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l); listeners: $(ss -ltn | grep -cE ':(2181|16000|16010|16020|16030) ')"
echo "=== cluster-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
