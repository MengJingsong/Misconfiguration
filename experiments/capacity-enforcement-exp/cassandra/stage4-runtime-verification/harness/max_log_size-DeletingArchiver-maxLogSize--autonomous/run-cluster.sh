#!/usr/bin/env bash
# Stage-4 cluster tier (B3) for max_log_size-DeletingArchiver-maxLogSize--autonomous, order 57.
# Usage: run-cluster.sh <W> <RUNDIR> <harness-dir> [labels...]   (default labels: K1 K2 K3 K4)
# Reviewed 2026-11-25 (ms0640): disk guard (S4-A10). 2026-11-25 14:05 MST: tail -F kill order fixed (harness only).
# One node on 127.0.0.1. Logs every command and its output to $RUNDIR/cluster/command.log.
set -euo pipefail
W=${1:?W}; RUN=${2:?RUNDIR}; H=${3:?harness}; shift 3
LABELS=${*:-K1 K2 K3 K4}
C=$RUN/cluster; mkdir -p "$C"
exec > >(tee -a "$C/command.log") 2>&1
set -x
ROOT=$(dirname "$RUN")              # /mydata/jingsong-cass-s4/o57
N=$ROOT/node1; FQL=$ROOT/fql
NT="$W/bin/nodetool -h 127.0.0.1"
STRESS_CMD=( "$W/tools/bin/cassandra-stress" write duration=12m cl=ONE -pop seq=1..100000 -col 'size=FIXED(2048)' 'n=FIXED(1)' -rate threads=32 fixed=5000/s -mode native cql3 prepared -node 127.0.0.1 )
date -u +%FT%TZ; date +%s%3N; uname -a; java -version; df -B1 /mydata
ulimit -n 100000; ulimit -n

stop_node() {
  if [ -f "$C/node.pid" ]; then
    P=$(cat "$C/node.pid")
    $NT disablefullquerylog || true
    kill "$P" 2>/dev/null || true
    for i in $(seq 1 60); do kill -0 "$P" 2>/dev/null || break; sleep 2; done
    kill -9 "$P" 2>/dev/null || true
  fi
  ps -eo pid,cmd | grep '[C]assandraDaemon' || echo "no CassandraDaemon"
  ps -eo pid,cmd | grep '[S]tress' || echo "no stress"
}
# S4-A10 disk guard: every 5 s; below 3 GiB free -> mark ABORT and kill the stress client
( while true; do fr=$(df -B1 --output=avail /mydata | tail -1 | tr -d ' ')
    if [ "$fr" -lt 3221225472 ]; then echo "$(date +%s%3N) free=$fr" >> "$C/ABORT-DISK"
      for p in $(ps -u "$(id -un)" -o pid=,args= | awk '/org.apache.cassandra.stress.Stress/ && !/awk/ {print $1}'); do kill "$p"; done; fi
    sleep 5; done ) &
GUARD=$!
trap 'kill $GUARD 2>/dev/null || true; stop_node; kill $(jobs -p) 2>/dev/null || true' EXIT

setup_node() {
  if ps -eo cmd | grep -q '[C]assandraDaemon'; then echo "a CassandraDaemon is already running"; exit 1; fi
  for p in 7000 7199 9042; do ss -ltn | grep -q ":$p " && { echo "port $p busy"; exit 1; }; done
  rm -rf "$N"; mkdir -p "$N"/{data,commitlog,saved_caches,hints,logs}
  cp -r "$W/conf" "$N/conf"
  Y=$N/conf/cassandra.yaml
  sed -i "s#^cluster_name: .*#cluster_name: 's4-maxlogsize'#; s#^listen_address: .*#listen_address: 127.0.0.1#; s#^rpc_address: .*#rpc_address: 127.0.0.1#" "$Y"
  cat >> "$Y" <<EOF

# --- stage-4 o57 (B3a) ---
data_file_directories:
    - $N/data
commitlog_directory: $N/commitlog
saved_caches_directory: $N/saved_caches
hints_directory: $N/hints
commitlog_total_space: 1024MiB
full_query_logging_options:
  log_dir: $FQL
  roll_cycle: MINUTELY
  block: true
  max_queue_weight: 268435456
  max_log_size: 2147483648
EOF
  grep -n -E '^(cluster_name|listen_address|rpc_address|data_file_directories|commitlog_directory|saved_caches_directory|hints_directory|commitlog_total_space|full_query_logging_options)|^  (log_dir|roll_cycle|block|max_queue_weight|max_log_size|archive_command)|seeds:' "$Y"
}

start_node() {
  ( export CASSANDRA_CONF=$N/conf MAX_HEAP_SIZE=4G HEAP_NEWSIZE=800M CASSANDRA_LOG_DIR=$N/logs; "$W/bin/cassandra" -p "$N/pid" ) > "$C/cassandra-start.out" 2>&1
  for i in $(seq 1 120); do
    sleep 3
    P=$(cat "$N/pid" 2>/dev/null || true)
    [ -n "$P" ] && echo "$P" > "$C/node.pid"
    if [ -n "$P" ] && ! kill -0 "$P" 2>/dev/null; then echo "daemon died at start"; tail -50 "$N/logs/system.log"; exit 1; fi
    if $NT status 2>/dev/null | grep -q '^UN' && [ "$($NT statusbinary 2>/dev/null)" = running ]; then break; fi
  done
  $NT status; $NT statusbinary; $NT version
  $NT setlogginglevel org.apache.cassandra.utils.binlog.DeletingArchiver DEBUG
  $NT getlogginglevels | grep -i -E 'binlog|org.apache.cassandra ' || true
}

# one FQL period: label, M, clear(1/0), stress duration
period() {
  local L=$1 M=$2 CLEAR=$3 DUR=$4
  local K=$C/$L; mkdir -p "$K"
  date -u +%FT%TZ; df -B1 /mydata | tee "$K/df-before.txt"
  if [ "$CLEAR" = 1 ]; then rm -rf "$FQL" && mkdir -p "$FQL"; fi
  ls -l --time-style=+%s "$FQL" | tee "$K/ls-before.txt"
  ( tail -F -n0 "$N/logs/debug.log" 2>/dev/null | grep --line-buffered -E 'DeletingArchiver|bin log|BinLog|chronicle|Chronicle|FullQueryLogger' > "$K/archiver.log" ) &
  local TPID=$!
  sleep 1
  date +%s%3N > "$K/t-enable.txt"
  $NT enablefullquerylog --path "$FQL" --roll-cycle MINUTELY --blocking true --max-log-size "$M"
  $NT getfullquerylog | tee "$K/getfullquerylog.txt"
  bash "$H/fql-sampler.sh" "$FQL" "$K/fql.csv" &
  local SPID=$!
  local SC=( "${STRESS_CMD[@]}" ); SC[2]="duration=$DUR"
  date +%s%3N > "$K/t-stress-start.txt"
  "${SC[@]}" > "$K/stress-full.log" 2>&1 || echo "stress exit $?"
  date +%s%3N > "$K/t-stress-end.txt"
  if [ -f "$C/ABORT-DISK" ]; then echo "DISK GUARD fired: abort"; cat "$C/ABORT-DISK"; exit 1; fi
  $NT disablefullquerylog
  date +%s%3N > "$K/t-disable.txt"
  sleep 30
  kill $SPID; wait $SPID 2>/dev/null || true
  sleep 2; pkill -P $TPID 2>/dev/null || true; kill $TPID 2>/dev/null || true   # 2026-11-25 14:05 MST fix: children first (else tail -F is orphaned)
  ls -l --time-style=+%s "$FQL" | tee "$K/ls-after.txt"
  df -B1 /mydata | tee "$K/df-after.txt"
  # keep the stress header and results block only
  { head -40 "$K/stress-full.log"; echo '...'; sed -n '/^Results:/,$p' "$K/stress-full.log"; } > "$K/stress-summary.txt"
  grep -c -i error "$K/stress-full.log" > "$K/stress-errorlines.txt" || true
  gzip -f "$K/stress-full.log"
  grep -c 'rolled file size' "$K/archiver.log" || true
  grep -c 'Deleted chronicle store file' "$K/archiver.log" || true
}

setup_node
start_node
# instrument check: 15 s of the same stress with FQL off (throughput, syntax)
mkdir -p "$C/shakedown"
SC=( "${STRESS_CMD[@]}" ); SC[2]="duration=15s"
"${SC[@]}" > "$C/shakedown/stress.log" 2>&1 || { tail -30 "$C/shakedown/stress.log"; echo "stress shakedown FAILED"; exit 1; }
sed -n '/^Results:/,$p' "$C/shakedown/stress.log" | head -20

for L in $LABELS; do
  case $L in
    K1) period K1 2147483648 1 12m ;;
    K2) period K2 1099511627776 1 12m ;;
    K3) period K3 1073741824 1 12m ;;
    K4) period K4a 2147483648 1 12m
        period K4b 2147483648 0 6m ;;
  esac
done

$NT disablefullquerylog || true
stop_node
rm -f "$C/node.pid"
date -u +%FT%TZ
echo CLUSTER DONE
