#!/usr/bin/env bash
# Cluster tier (B3, amended A1, A5-A7) for hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous.
# Runs ON the node pc99, pseudo-distributed (HQuorumPeer, HMaster, HRegionServer; each started with hbase-daemon.sh
# because ssh to localhost fails on these nodes), rootdir/WAL on the local filesystem of the run folder.
# Usage: cluster-run.sh all        (W, K1, K2, K3, K4, C, K5 in that order, then teardown; log $R/logs-cluster/all.log)
#        cluster-run.sh teardown   (stop anything this run started)
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS || true
R=/mydata/jingsong-s4-hbase/hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize-run1
H=$R/hbase
J=$JAVA_HOME/bin
export HBASE_CONF_DIR=$R/cconf HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids
export HBASE_HEAPSIZE=1G HBASE_MANAGES_ZK=true
L=$R/logs-cluster
OUTR=$R/runs
DICT=$R/dict/dict64M
SMALL=$R/dict/small
mkdir -p "$L" "$OUTR" "$R/dump"
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }

javapids() { ps -eo pid,comm,args | awk -v r="$R" '$2=="java" && index($0, r) {print $1}'; }
rspid() { ps -eo pid,comm,args | awk -v r="$R" '$2=="java" && index($0, r) && /-Dproc_regionserver/ {print $1}'; }
mpid() { ps -eo pid,comm,args | awk -v r="$R" '$2=="java" && index($0, r) && /-Dproc_master/ {print $1}'; }

write_site() { # $1 = knob value or "absent"
  mkdir -p "$R/cconf"
  cp "$H/conf/log4j2.properties" "$H/conf/hbase-env.sh" "$H/conf/hbase-policy.xml" "$H/conf/regionservers" "$R/cconf/" 2>/dev/null
  {
    echo '<?xml version="1.0"?>'; echo '<configuration>'
    p() { echo "  <property><name>$1</name><value>$2</value></property>"; }
    p hbase.cluster.distributed true
    p hbase.rootdir "file://$R/root"
    p hbase.wal.dir "file://$R/wal"
    p hbase.tmp.dir "$R/tmp"
    p hbase.zookeeper.property.dataDir "$R/zk"
    p hbase.unsafe.stream.capability.enforce false
    p hbase.wal.provider filesystem
    p hbase.io.compress.zstd.codec org.apache.hadoop.hbase.io.compress.zstd.ZstdCodec
    [ "$1" = absent ] || p hbase.io.compress.dictionary.max.size "$1"
    echo '</configuration>'
  } > "$R/cconf/hbase-site.xml"
  log "hbase-site.xml knob: $(grep -o 'dictionary.max.size</name><value>[0-9]*' "$R/cconf/hbase-site.xml" || echo 'absent (default 10485760)')"
}

start_all() {
  [ -z "$(javapids)" ] || { log "ERROR java already running: $(javapids)"; return 1; }
  [ -z "$(ls -A "$R/logs" 2>/dev/null)" ] || { log "ERROR $R/logs not empty"; return 1; }
  for d in zookeeper master regionserver; do "$H/bin/hbase-daemon.sh" start $d; done
  local t0=$(date +%s)
  until grep -q 'Master has completed initialization' "$R"/logs/hbase-*-master-*.log 2>/dev/null; do
    [ $(( $(date +%s) - t0 )) -lt 240 ] || { log "ERROR master not initialized in 240 s"; return 1; }
    sleep 2
  done
  log "master initialized after $(( $(date +%s) - t0 )) s; pids zk/master/rs: $(javapids | tr '\n' ' ') rs=$(rspid)"
}

stop_all() {
  log "stop: hbase master stop --shutDownCluster"
  timeout 180 "$H/bin/hbase" master stop --shutDownCluster > "$L/stop-$1.out" 2>&1
  log "master stop exit $?"
  local t0=$(date +%s)
  while [ -n "$(mpid)$(rspid)" ] && [ $(( $(date +%s) - t0 )) -lt 120 ]; do sleep 2; done
  "$H/bin/hbase-daemon.sh" stop zookeeper >> "$L/stop-$1.out" 2>&1
  t0=$(date +%s)
  while [ -n "$(javapids)" ] && [ $(( $(date +%s) - t0 )) -lt 120 ]; do sleep 2; done
  if [ -n "$(javapids)" ]; then
    log "WARN JVMs still alive after stop, kill -9: $(javapids | tr '\n' ' ')"
    for p in $(javapids); do kill -9 $p; done; sleep 2
  fi
  log "stopped; java left: [$(javapids | tr '\n' ' ')]"
}

save_logs() { # MOVE this lifetime's daemon logs out, so the next start writes fresh logs (log4j appends otherwise)
  mkdir -p "$OUTR/$1/logs"; mv "$R"/logs/* "$OUTR/$1/logs/" 2>/dev/null; true
}

readings() { # $1 = run name; (a)-(d) of B3d as amended (A5)
  local run=$1 o=$OUTR/$1 pid
  mkdir -p "$o"
  pid=$(rspid)
  log "readings $run: rs pid [$pid]"
  echo "RS_ALIVE $([ -n "$pid" ] && echo yes || echo no) pid=$pid" > "$o/rs-alive.txt"
  # (a) RS log lines
  grep -hE 'Loading file|Loaded dictionary|too large|Unable to load dictionary|FAILED_OPEN|ABORTING|DroppedSnapshot|Unable to load ZSTD' \
    "$R"/logs/hbase-*-regionserver-*.log 2>/dev/null | cut -c1-1000 > "$o/a-rs-log-lines.txt"
  grep -hE 'Loaded dictionary|too large|FAILED_OPEN|Failed open|dictcap.*(OPEN|failed)|Retry' "$R"/logs/hbase-*-master-*.log 2>/dev/null \
    | grep -i dictcap | cut -c1-400 | tail -50 > "$o/a-master-log-lines.txt"
  { echo "Loaded_size_67108864 $(grep -c 'Loaded dictionary from .*dict64M (size 67108864)' "$o/a-rs-log-lines.txt")"
    echo "Loaded_size_112640 $(grep -c 'Loaded dictionary from .*small (size 112640)' "$o/a-rs-log-lines.txt")"
    for m in 134217728 67108864 67108863 10485760; do echo "too_large_limit_$m $(grep -c "is too large, limit=$m\$\|is too large, limit=$m[^0-9]" "$o/a-rs-log-lines.txt")"; done
    echo "ABORTING $(grep -c 'ABORTING' "$o/a-rs-log-lines.txt")"
    echo "DroppedSnapshot $(grep -c 'DroppedSnapshot' "$o/a-rs-log-lines.txt")"
  } > "$o/a-counts.txt"
  cat "$o/a-counts.txt"
  [ -n "$pid" ] || { log "no RS pid: skip heap readings"; return 0; }
  # (d) RSS, indicative only
  grep -E 'VmRSS|VmHWM' /proc/$pid/status > "$o/d-rss.txt"
  $J/jcmd $pid VM.flags > "$o/vm-flags.txt" 2>&1
  # finalization + GC twice before the histogram (lesson order 3)
  $J/jcmd $pid GC.run_finalization > /dev/null 2>&1; $J/jcmd $pid GC.run > /dev/null 2>&1; $J/jcmd $pid GC.run > /dev/null 2>&1
  # (c) live histogram, full (keep its Total line)
  $J/jmap -histo:live $pid > "$o/c-histo-live.txt" 2>&1
  awk '$4=="[B"' "$o/c-histo-live.txt" > "$o/c-byte-arrays.txt"
  grep '^Total' "$o/c-histo-live.txt" >> "$o/c-byte-arrays.txt"
  cat "$o/c-byte-arrays.txt"
  # (b) live heap dump + jhat OQL (byte[] >= 8 MiB with referrer classes), dump deleted after reading
  $J/jcmd $pid GC.heap_dump "$R/dump/$run.hprof" > "$o/b-dump.txt" 2>&1
  ls -l "$R/dump/$run.hprof" >> "$o/b-dump.txt" 2>&1
  bash "$R/harness/jhat-oql.sh" "$R/dump/$run.hprof" "$o/b-oql.txt"
  rm -f "$R/dump/$run.hprof"
  echo "RS_ALIVE_AFTER $([ -d /proc/$pid ] && echo yes || echo no)" >> "$o/rs-alive.txt"
}

shell_count() { # $1 run; count with a 120 s timeout (B3e step 4)
  log "count 'dictcap' (timeout 120 s)"
  echo "count 'dictcap'" | timeout 120 "$H/bin/hbase" shell -n > "$OUTR/$1/e-count.out" 2>&1
  local rc=$?
  echo "COUNT_EXIT $rc ROWS $(grep -oE '^[0-9]+ row\(s\)' "$OUTR/$1/e-count.out" | tail -1)" | tee "$OUTR/$1/e-count.txt"
}

load() { # $1 run, $2 dictionary file; create/put/flush/count (B3c/B3e step 3)
  mkdir -p "$OUTR/$1"
  cat > "$OUTR/$1/load.rb" <<EOF
create 'dictcap', {NAME=>'f', COMPRESSION=>'ZSTD', CONFIGURATION=>{'hbase.io.compress.zstd.dictionary'=>'file://$2'}}
(0...5000).each { |i| put 'dictcap', format('r%06d', i), 'f:q', 'x' * 200 }
puts "PUTS_DONE"
flush 'dictcap'
puts "FLUSH_DONE"
count 'dictcap'
exit
EOF
  log "load: create/put/flush/count with $2"
  timeout 600 "$H/bin/hbase" shell -n "$OUTR/$1/load.rb" > "$OUTR/$1/load.out" 2>&1
  local rc=$?
  echo "LOAD_EXIT $rc ROWS $(grep -oE '^[0-9]+ row\(s\)' "$OUTR/$1/load.out" | tail -1) $(grep -c PUTS_DONE "$OUTR/$1/load.out") $(grep -c FLUSH_DONE "$OUTR/$1/load.out")" \
    | tee "$OUTR/$1/e-count.txt"
}

wipe() { log "wipe root/wal/zk/tmp"; rm -rf "$R/root" "$R/wal" "$R/zk" "$R/tmp"; }

run_W() {
  wipe; write_site 134217728; start_all || return 1
  load W "$DICT"; sleep 30; readings W; stop_all W; save_logs W
}
run_K() { # $1 name, $2 value
  write_site "$2"; start_all || return 1
  log "wait 60 s for the assignment to be attempted"; sleep 60
  mkdir -p "$OUTR/$1"; shell_count "$1"; sleep 30; readings "$1"; stop_all "$1"; save_logs "$1"
}
run_C() {
  wipe; write_site absent; start_all || return 1
  load C "$SMALL"; sleep 30; readings C; stop_all C; save_logs C
}
run_K5() {
  wipe; write_site absent; start_all || return 1
  load K5 "$DICT"; sleep 30
  mkdir -p "$OUTR/K5"
  grep -hE 'Loading file|Loaded dictionary|too large|ABORTING|DroppedSnapshot|Unable to load' "$R"/logs/hbase-*-regionserver-*.log | cut -c1-1000 > "$OUTR/K5/a-rs-log-lines.txt"
  echo "RS_ALIVE $([ -n "$(rspid)" ] && echo yes || echo no)" > "$OUTR/K5/rs-alive.txt"
  { echo "too_large_limit_10485760 $(grep -c 'is too large, limit=10485760' "$OUTR/K5/a-rs-log-lines.txt")"
    echo "ABORTING $(grep -c 'ABORTING' "$OUTR/K5/a-rs-log-lines.txt")"
    echo "DroppedSnapshot $(grep -c 'DroppedSnapshot' "$OUTR/K5/a-rs-log-lines.txt")"; } | tee "$OUTR/K5/a-counts.txt"
  stop_all K5; save_logs K5
}

case "${1:-}" in
all)
  exec > >(tee -a "$L/all.log") 2>&1
  log "cluster tier start on $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
  ss -ltn | grep -E ':(2181|16000|16010|16020|16030|7401) ' && { log "ERROR port busy"; exit 1; }
  mkdir -p "$R/logs"; [ -z "$(ls -A "$R/logs")" ] || { log "ERROR $R/logs not empty"; exit 1; }
  run_W  || { stop_all W-fail; save_logs W-fail; exit 1; }
  run_K K1 134217728 || { stop_all K1-fail; save_logs K1-fail; exit 1; }
  run_K K2 67108864  || { stop_all K2-fail; save_logs K2-fail; exit 1; }
  run_K K3 67108863  || { stop_all K3-fail; save_logs K3-fail; exit 1; }
  run_K K4 absent    || { stop_all K4-fail; save_logs K4-fail; exit 1; }
  run_C  || { stop_all C-fail; save_logs C-fail; exit 1; }
  run_K5 || { stop_all K5-fail; save_logs K5-fail; exit 1; }
  log "cluster tier done; java left: [$(javapids | tr '\n' ' ')]"
  ss -ltn | grep -E ':(2181|16000|16010|16020|16030|7401) ' || log "no HBase/jhat port listening"
  ;;
teardown) stop_all teardown ;;
*) echo "usage: $0 all|teardown" >&2; exit 2 ;;
esac
