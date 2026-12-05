#!/usr/bin/env bash
# Stage-4 cluster tier (B3 + A6-A9 of 2026-12-05) for order 58 on pc82: pseudo-distributed YARN (RM + NM), file:/// FS,
# FileSystemRMStateStore, unmanaged AMs (BigDiagAM). Usage: cluster-run.sh [--setup-only]
set -uo pipefail
R=/mydata/jingsong-s4/yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit-run1
BASE=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
H=$R/hadoop; C=$R/conf; L=$R/logs/cluster; D=$R/logs/daemons; ST=$R/rmstore
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$H HADOOP_CONF_DIR=$C HADOOP_LOG_DIR=$D HADOOP_PID_DIR=$R/pids
export PATH=$JAVA_HOME/bin:$H/bin:$PATH
LJ=$H/share/hadoop/yarn/hadoop-yarn-applications-unmanaged-am-launcher-3.4.2.jar
ME=$(id -un)
mkdir -p "$L/apps" "$D" "$R/pids" "$R/tmp" "$R/am"
exec > >(tee -a "$L/cluster-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') / $(date -u '+%T UTC')] $*"; }

rm_pid() { jps | awk '$2=="ResourceManager"{print $1}'; }
nm_pid() { jps | awk '$2=="NodeManager"{print $1}'; }
stop_all() {
  log "stopping all daemons"
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager
  sleep 5
  ps -u "$ME" -o pid=,args= | awk '/java/ && /checkAndCut-limit-run1/ && !/awk/' > "$L/leftover-after-stop.txt"
  if [ -s "$L/leftover-after-stop.txt" ]; then
    log "leftovers, kill -9:"; cut -c1-200 "$L/leftover-after-stop.txt"; awk '{print $1}' "$L/leftover-after-stop.txt" | xargs -r kill -9; sleep 2
  fi
  log "java processes with the run folder in their args now: $(ps -u "$ME" -o args= | grep -c '[c]heckAndCut-limit-run1')"
}

set_L() {
  cat > "$C/yarn-site.xml" <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>yarn.resourcemanager.recovery.enabled</name><value>true</value></property>
  <property><name>yarn.resourcemanager.store.class</name><value>org.apache.hadoop.yarn.server.resourcemanager.recovery.FileSystemRMStateStore</value></property>
  <property><name>yarn.resourcemanager.fs.state-store.uri</name><value>file://$ST</value></property>
  <property><name>yarn.nodemanager.local-dirs</name><value>$R/nm-local</value></property>
  <property><name>yarn.nodemanager.log-dirs</name><value>$R/nm-logs</value></property>
  <property><name>yarn.nodemanager.resource.memory-mb</name><value>4096</value></property>
  <property><name>yarn.nodemanager.vmem-check-enabled</name><value>false</value></property>
  <property><name>yarn.app.attempt.diagnostics.limit.kc</name><value>$1</value></property>
</configuration>
EOT
  log "yarn-site: limit.kc=$(grep -o 'limit.kc</name><value>[0-9]*' "$C/yarn-site.xml" | grep -o '[0-9]*$')"
}

wait_ready() {  # wait <=120 s for RM REST and one RUNNING node
  local i n=0
  for i in $(seq 1 60); do
    n=$(curl -s --max-time 5 'http://localhost:8088/ws/v1/cluster/nodes?states=RUNNING' | python3 -I -c 'import json,sys
try:
  d=json.load(sys.stdin); print(len((d.get("nodes") or {}).get("node") or []))
except Exception: print(0)')
    [ "$n" = 1 ] && break; sleep 2
  done
  log "RM pid $(rm_pid), NM pid $(nm_pid), RUNNING nodes $n after ~$((i*2)) s"
  [ "$n" = 1 ] || { log "FAIL: RM/NM not ready in 120 s (K0)"; return 1; }
}
start_rm() {
  yarn --daemon start resourcemanager
  sleep 3
  jcmd "$(rm_pid)" VM.flags | tr ' ' '\n' | grep -E 'MaxHeapSize|InitialHeapSize|UseSerialGC' | tr '\n' ' ' | sed 's/^/  RM flags: /'; echo
}
restart_rm() {  # $1 L, $2 clean|keep
  yarn --daemon stop resourcemanager
  local i; for i in $(seq 1 30); do [ -z "$(rm_pid)" ] && break; sleep 2; done
  [ -n "$(rm_pid)" ] && { log "RM still up; kill -9"; kill -9 $(rm_pid); sleep 2; }
  [ "$2" = clean ] && { rm -rf "$ST"; log "rmstore removed"; }
  set_L "$1"; start_rm; wait_ready
}

app_id_of() { local a=${1#appattempt_}; echo "application_${a%_*}"; }
run_app() {  # $1 name, $2 M -> prints "appId attemptId endState"
  local name=$1 m=$2 f="$L/apps/$1.log" att st
  timeout 300 yarn jar "$LJ" -appname "$name" -classpath "$CP" \
    -cmd "$JAVA_HOME/bin/java -Xmx512m -cp $CP BigDiagAM $m" 2>&1 | cut -c1-1500 > "$f"
  att=$(grep -o 'Launching AM with application attempt id appattempt_[0-9_]*' "$f" | awk '{print $NF}' | tail -1)
  st=$(grep -o 'App ended with state: [A-Z]* and status: [A-Z]*' "$f" | awk '{print $5"/"$8}' | tail -1)
  echo "$(app_id_of "$att")" "${att:-NONE}" "${st:-NONE}"
}

histo() {  # $1 label -> one CSV row in heap.csv, top rows kept
  local p=$(rm_pid) f="$L/histo-$1.txt"
  jmap -histo:live "$p" > "$f"
  jcmd "$p" GC.heap_info > "$L/heapinfo-$1.txt"
  awk -v lab="$1" '
    $4=="[C"{c=$3} $1=="Total"{t=$3}
    $4=="org.apache.hadoop.yarn.server.resourcemanager.rmapp.RMAppImpl"{a=$2}
    $4=="org.apache.hadoop.yarn.server.resourcemanager.rmapp.attempt.RMAppAttemptImpl"{b=$2}
    $4=="org.apache.hadoop.yarn.util.BoundedAppender"{ba=$2}
    $4=="org.apache.hadoop.yarn.server.resourcemanager.rmapp.attempt.event.RMAppAttemptUnregistrationEvent"{ev=$2}
    END{printf "%s,%d,%d,%d,%d,%d,%d\n", lab, c, t, a, b, ba, ev}' "$f" | tee -a "$L/heap.csv"
  head -25 "$f" > "$L/histo-$1.top.txt"; gzip -f "$f"
}

# ---------- setup ----------
log "cluster-run start; host $(hostname); $(java -version 2>&1 | head -1)"
if [ ! -d "$H" ]; then cp -a "$BASE" "$H"; log "distribution copied: $($H/bin/hadoop version | head -1)"; fi
if [ ! -d "$C" ]; then
  cp -r "$H/etc/hadoop" "$C"
  echo "export JAVA_HOME=$JAVA_HOME" >> "$C/hadoop-env.sh"
  echo 'export YARN_RESOURCEMANAGER_OPTS="-Xms2g -Xmx2g -XX:+UseSerialGC"' >> "$C/yarn-env.sh"
  cat > "$C/core-site.xml" <<EOT
<?xml version="1.0"?>
<configuration>
  <property><name>fs.defaultFS</name><value>file:///</value></property>
  <property><name>hadoop.tmp.dir</name><value>$R/tmp</value></property>
</configuration>
EOT
fi
CP="$R/am:$(yarn classpath)"
log "CP length ${#CP} chars"
javac -cp "$CP" -d "$R/am" "$R/harness/BigDiagAM.java" && log "BigDiagAM compiled ($(md5sum $R/harness/BigDiagAM.java | cut -c1-8))" || { log "FAIL: javac"; exit 2; }
busy=$(ss -ltn | awk '{print $4}' | grep -E ':(8088|803[0-3]|804[0-2])$' | tr '\n' ' ')
[ -n "$busy" ] && { log "FAIL: ports busy: $busy"; exit 2; }
[ "${1:-}" = "--setup-only" ] && { log "setup only: done"; exit 0; }
trap stop_all EXIT

# ---------- disk part (claim i) ----------
echo "L,M,appId,attemptId,end,S,tailCount,header,restDiagLen" > "$L/disk.csv"
rm -rf "$ST"; set_L 64; start_rm; yarn --daemon start nodemanager; wait_ready || exit 3
first=1
for LV in 64 1 1024 16384; do
  [ $first = 1 ] || restart_rm $LV keep || exit 3
  first=0
  for M in 0 32768 1048576 8388608; do
    read -r app att end <<< "$(run_app diag-L$LV-M$M $M)"
    rec="$ST/FSRMStateRoot/RMAppRoot/$app/$att"
    S=$(stat -c %s "$rec" 2>/dev/null || echo MISSING)
    tc=$(grep -ac TAIL-END "$rec" 2>/dev/null || echo 0)
    hd=$(grep -ao 'showing last [0-9]* chars out of [0-9]*' "$rec" 2>/dev/null | head -1 | tr ' ' '_')
    rl=$(curl -s --max-time 60 "http://localhost:8088/ws/v1/cluster/apps/$app" | python3 -I -c 'import json,sys
try: print(len(json.load(sys.stdin)["app"]["diagnostics"] or ""))
except Exception as e: print("ERR")')
    echo "$LV,$M,$app,$att,$end,$S,$tc,${hd:-none},$rl" | tee -a "$L/disk.csv"
  done
  ls -la "$ST/FSRMStateRoot/RMAppRoot" | tail -n +2 | wc -l | sed "s/^/  apps in store after L=$LV: /"
done

# ---------- heap part (claim ii) ----------
echo "label,charBytes,total,RMAppImpl,RMAppAttemptImpl,BoundedAppender,UnregEvent" > "$L/heap.csv"
for arm in A:1:1048576 B:16384:1048576 C:1:1024; do
  IFS=: read -r a LV M <<< "$arm"
  log "heap arm $a: L=$LV M=$M"
  restart_rm $LV clean || exit 3
  sleep 30
  histo "$a-H0"
  ok=0
  for i in $(seq 1 40); do
    read -r app att end <<< "$(run_app heap-$a-$i $M)"
    [ "$end" = FINISHED/SUCCEEDED ] && ok=$((ok+1)) || log "  heap-$a-$i: $app $end"
  done
  log "heap arm $a: $ok of 40 FINISHED/SUCCEEDED"
  sleep 10
  histo "$a-H1"
done
log "cluster-run end (stop_all follows)"
