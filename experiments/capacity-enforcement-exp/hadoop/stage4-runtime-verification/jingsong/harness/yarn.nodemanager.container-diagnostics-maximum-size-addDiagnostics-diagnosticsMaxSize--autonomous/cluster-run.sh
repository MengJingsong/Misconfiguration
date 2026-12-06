#!/usr/bin/env bash
# Stage-4 cluster tier (B3 + A5-A8 of 2026-12-05) for order 62 on pc82: one RM + one NM (no HDFS, fs.defaultFS=file:///),
# distributed shell (A10: -shell_command "bash fail70k.sh") with 8 retry-forever containers that fail with 70,000 bytes of stderr; key = 10000 / 1000000 / 10000000.
# Usage: cluster-run.sh [M ...]   (default: 10000 1000000 10000000)
set -uo pipefail
R=/mydata/jingsong-s4/yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize-run1
BASE=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
H=$R/hadoop; C=$R/conf; L=$R/logs/cluster; D=$R/logs/daemons; HS=$R/harness
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$H HADOOP_CONF_DIR=$C HADOOP_LOG_DIR=$D HADOOP_PID_DIR=$R/pids
export PATH=$JAVA_HOME/bin:$H/bin:$PATH
export HADOOP_CLIENT_OPTS="-Duser.home=$R/dshome"
DS=$H/share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar
ME=$(id -un)
T_ARM=${T_ARM:-900}           # A6: 15 min per arm from submission
HEAP_AT="300 600 900"         # A6: heap readings at t = 5, 10, 15 min
ARMS=${*:-10000 1000000 10000000}
mkdir -p "$L/histo" "$D" "$R/pids" "$R/tmp" "$R/dshome" "$R/dump"
exec > >(tee -a "$L/cluster-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') / $(date -u '+%T UTC')] $*"; }

nm_pid() { cat "$R/pids/hadoop-$ME-nodemanager.pid" 2>/dev/null; }
rm_pid() { cat "$R/pids/hadoop-$ME-resourcemanager.pid" 2>/dev/null; }
alive() { [ -n "${1:-}" ] && kill -0 "$1" 2>/dev/null; }

stop_nm() {
  local p; p=$(nm_pid)
  alive "$p" || return 0
  yarn --daemon stop nodemanager
  local i; for i in $(seq 1 30); do alive "$p" || break; sleep 2; done
  alive "$p" && { log "NM $p still up after 60 s; kill -9"; kill -9 "$p"; sleep 2; }
  log "NM stopped"
}
stop_all() {
  log "stopping all"
  for a in $(yarn application -list 2>/dev/null | grep -o 'application_[0-9]*_[0-9]*'); do yarn application -kill "$a"; done
  stop_nm
  yarn --daemon stop resourcemanager; sleep 5
  ps -u "$ME" -o pid=,args= | awk '/java/ && /diagnosticsMaxSize-run1/ && !/awk/ && !/jhat/' > "$L/leftover-after-stop.txt"
  if [ -s "$L/leftover-after-stop.txt" ]; then
    log "leftovers, kill -9:"; cut -c1-200 "$L/leftover-after-stop.txt"; awk '{print $1}' "$L/leftover-after-stop.txt" | xargs -r kill -9; sleep 2
  fi
  pkill -u "$ME" -f "$HS/fail70k.sh" 2>/dev/null
  log "java processes with the run folder in their args now: $(ps -u "$ME" -o args= | grep -c '[d]iagnosticsMaxSize-run1/hadoop')"
}
trap stop_all EXIT

prop() { echo "  <property><name>$1</name><value>$2</value></property>"; }
write_conf() {  # $1 = M
  { echo '<?xml version="1.0"?>'; echo '<configuration>'
    prop fs.defaultFS 'file:///'; prop hadoop.tmp.dir "$R/tmp"; echo '</configuration>'; } > "$C/core-site.xml"
  { echo '<?xml version="1.0"?>'; echo '<configuration>'
    prop yarn.resourcemanager.hostname localhost
    prop yarn.nodemanager.resource.memory-mb 16384
    prop yarn.nodemanager.resource.cpu-vcores 16
    prop yarn.nodemanager.vmem-check-enabled false
    prop yarn.nodemanager.container-retry-minimum-interval-ms 1000
    prop yarn.nodemanager.container.stderr.tail.bytes 65536
    prop yarn.nodemanager.recovery.enabled true
    prop yarn.nodemanager.recovery.dir "$R/nm-recovery"
    prop yarn.nodemanager.address 0.0.0.0:45454
    prop yarn.nodemanager.local-dirs "$R/nm-local"
    prop yarn.nodemanager.log-dirs "$R/nm-logs"
    prop yarn.log-aggregation-enable false
    prop yarn.nodemanager.delete.debug-delay-sec 0
    prop yarn.nodemanager.container-diagnostics-maximum-size "$1"
    echo '</configuration>'; } > "$C/yarn-site.xml"
  log "yarn-site: container-diagnostics-maximum-size=$(grep -o 'maximum-size</name><value>[0-9]*' "$C/yarn-site.xml" | grep -o '[0-9]*$')"
}

histo() {  # $1 label, $2 count -> appends label,i,Cbytes,Ccount,Total to histo.csv; prints min Cbytes
  local lab=$1 n=$2 i f p; p=$(nm_pid)
  for i in $(seq 1 "$n"); do
    f="$L/histo/$lab.$i.txt"
    jcmd "$p" GC.class_histogram > "$f" 2>&1
    awk -v lab="$lab" -v i="$i" '$4=="[C"{cb=$3; cn=$2} $1=="Total"{t=$3} END{print lab","i","cb","cn","t}' "$f" >> "$L/histo.csv"
    head -12 "$f" > "$f.top"; gzip -f "$f"
  done
  awk -F, -v lab="$lab" '$1==lab{ if (m=="" || $3<m) m=$3 } END{print m}' "$L/histo.csv"
}

sample() {  # $1 label (M), $2 t
  local f="$R/tmp/containers.json"
  curl -s --max-time 120 http://localhost:8042/ws/v1/node/containers -o "$f"
  python3 -I "$HS/parse_containers.py" "$f" "$1" "$2" >> "$L/samples.csv"
  : > "$f"
  echo "$1,$2,$(du -sb "$R/nm-recovery" | cut -f1),$(grep -c 'Relaunching Container' "$D/hadoop-$ME-nodemanager-$(hostname).log" 2>/dev/null)" >> "$L/disk-relaunch.csv"
}

# ---------- setup ----------
[ -d "$H" ] || { cp -a "$BASE" "$H"; log "distribution copied"; }
[ -d "$C" ] || { cp -r "$H/etc/hadoop" "$C"; log "conf copied"; }
grep -q 'order 62' "$C/yarn-env.sh" || cat >> "$C/yarn-env.sh" <<'EOT'
# order 62 stage 4 (A5): fixed NM heap, ParallelGC
export YARN_NODEMANAGER_OPTS="-Xms2g -Xmx2g -XX:+UseParallelGC"
EOT
ulimit -n 4096 2>/dev/null; log "ulimit -n $(ulimit -n)"
write_conf "${ARMS%% *}"
yarn --daemon start resourcemanager
for i in $(seq 1 60); do [ "$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8088/ws/v1/cluster/info)" = 200 ] && break; sleep 2; done
log "RM pid $(rm_pid) up (http $(curl -s -o /dev/null -w '%{http_code}' http://localhost:8088/ws/v1/cluster/info))"
echo "label,i,Cbytes,Ccount,Total" > "$L/histo.csv.hdr"

for M in $ARMS; do
  log "===== arm M=$M ====="
  stop_nm
  rm -rf "$R/nm-recovery" "$R/nm-local" "$R/nm-logs"
  write_conf "$M"
  mv "$D/hadoop-$ME-nodemanager-$(hostname).log" "$D/nm-before-$M.log" 2>/dev/null
  yarn --daemon start nodemanager
  for i in $(seq 1 90); do
    [ "$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8042/ws/v1/node/info)" = 200 ] && \
      yarn node -list 2>/dev/null | grep -q RUNNING && break
    sleep 2
  done
  P=$(nm_pid)
  alive "$P" || { log "FAIL: NM did not start (K0)"; exit 3; }
  log "M=$M: NM pid $P; node list: $(yarn node -list 2>/dev/null | grep RUNNING | tr -s ' ')"
  log "M=$M: NM command line: $(jcmd "$P" VM.command_line | grep -o 'org.apache.hadoop.yarn.server.nodemanager.NodeManager' | head -1)"
  log "M=$M: NM flags: $(jcmd "$P" VM.flags | tr ' ' '\n' | grep -E 'MaxHeapSize|InitialHeapSize|UseParallelGC' | tr '\n' ' ')"
  EFF=$(curl -s http://localhost:8042/conf | python3 -I -c 'import sys,re
t=sys.stdin.read(); m=re.search(r"<name>yarn.nodemanager.container-diagnostics-maximum-size</name>\s*<value>([^<]*)</value>", t); print(m.group(1) if m else "MISSING")')
  log "M=$M: effective key at :8042/conf = $EFF"
  [ "$EFF" = "$M" ] || { log "FAIL: effective key $EFF != $M (K0)"; exit 4; }
  sleep 60
  B=$(histo "M$M-baseline" 3); log "M=$M: baseline min [C bytes $B"

  T0=$(date +%s)
  yarn jar "$DS" org.apache.hadoop.yarn.applications.distributedshell.Client -jar "$DS" \
    -shell_command "bash $HS/fail70k.sh" -num_containers 8 -container_memory 256 -master_memory 512 \
    -container_retry_policy 1 -container_max_retries -1 -container_retry_interval 1000 -timeout 7200000 \
    > "$L/client-M$M.log" 2>&1 &
  CL=$!
  log "M=$M: client pid $CL submitted at $(date -d @$T0 '+%T %Z')"
  APP=""
  for i in $(seq 1 60); do APP=$(grep -o 'application_[0-9]*_[0-9]*' "$L/client-M$M.log" | head -1); [ -n "$APP" ] && break; sleep 2; done
  log "M=$M: app $APP"
  [ -n "$APP" ] || { log "FAIL: no application id (K0)"; exit 5; }
  NEXT=0
  while :; do
    NOW=$(( $(date +%s) - T0 ))
    [ "$NOW" -ge "$NEXT" ] && { sample "M$M" "$NOW"; NEXT=$(( NEXT + 30 )); }
    for h in $HEAP_AT; do
      if [ "$NOW" -ge "$h" ] && ! grep -q "^M$M-t$h," "$L/histo.csv" 2>/dev/null; then
        sample "M$M" "$NOW"
        V=$(histo "M$M-t$h" 5); log "M=$M: t=$h s (actual $NOW s) min [C bytes $V; D = $(( V - B ))"
      fi
    done
    alive "$P" || { log "FAIL: NM died (K0)"; exit 6; }
    [ "$NOW" -ge "$T_ARM" ] && grep -q "^M$M-t$T_ARM," "$L/histo.csv" && break
    sleep 5
  done
  log "M=$M: relaunches in NM log: $(grep -c 'Relaunching Container' "$D/hadoop-$ME-nodemanager-$(hostname).log")"
  jmap -dump:live,format=b,file="$R/dump/nm-M$M.hprof" "$P" > "$L/jmap-M$M.log" 2>&1
  log "M=$M: dump $(ls -l "$R/dump/nm-M$M.hprof" | awk '{print $5}') B; $(tail -1 "$L/jmap-M$M.log")"
  yarn application -kill "$APP" > "$L/kill-M$M.log" 2>&1
  for i in $(seq 1 60); do alive "$CL" || break; sleep 2; done
  alive "$CL" && { log "client still up; kill"; kill "$CL"; }
  log "M=$M: app state $(yarn application -status "$APP" 2>/dev/null | grep -E 'State' | tr -s ' ' | tr '\n' ' ')"
  sleep 60
  sample "M$M-afterkill" "$(( $(date +%s) - T0 ))"
  V=$(histo "M$M-afterkill" 3); log "M=$M: after kill min [C bytes $V; D = $(( V - B ))"
  grep -c 'OutOfMemoryError' "$D"/hadoop-"$ME"-nodemanager-*.out "$D/hadoop-$ME-nodemanager-$(hostname).log" | sed "s/^/  OOM count /"
  grep -m3 'Relaunching Container\|Container launch failed' "$D/hadoop-$ME-nodemanager-$(hostname).log" | cut -c1-250 > "$L/nm-M$M.excerpt.txt"
  cp "$D/hadoop-$ME-nodemanager-$(hostname).log" "$L/nm-M$M.log"
done
stop_all
trap - EXIT
log "daemons stopped; jhat analysis"
for M in $ARMS; do
  bash "$HS/jhat-query.sh" "$R/dump/nm-M$M.hprof" "$L/jhat-M$M" 7001 | sed "s/^/  M=$M jhat: /"
done
log "cluster-run end"
