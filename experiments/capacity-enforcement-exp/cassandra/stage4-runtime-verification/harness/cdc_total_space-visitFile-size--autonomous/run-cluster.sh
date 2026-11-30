#!/usr/bin/env bash
# o202 stage 4 run 1, cluster tier (B3e with S4-A6..A8). Usage: run-cluster.sh <label>... | all
# labels: b64 b128 b256 (blocking) u4096 (uncapped) nb64 (non-blocking) sp128 (blocking + 1 GiB sparse file)
set -Euo pipefail
W=/mydata/jingsong-cass-s4/o202
H=$W/harness
R=$W/vol/cl
C=$R/cassandra
LB=$W/logs/cluster
export MAX_HEAP_SIZE=2G HEAP_NEWSIZE=400M
SAMPLER_PID=""; STRESS_PID=""
log() { echo "[$(date '+%F %T') $(date +%s%3N)] $*"; }
now() { date +%s%3N; }
daemon_up() { pgrep -f '[o]rg.apache.cassandra.service.CassandraDaemon' > /dev/null; }
nt() { (cd $C && bin/nodetool "$@" 2>&1); }
stop_node() {
  if daemon_up; then
    [ -s $R/pid ] && kill "$(cat $R/pid)" 2>/dev/null || true
    for _ in $(seq 90); do daemon_up || break; sleep 1; done
    daemon_up && { log "kill -9 daemon"; pkill -9 -f '[o]rg.apache.cassandra.service.CassandraDaemon'; sleep 2; }
  fi
}
cleanup() {
  local rc=$?; trap - EXIT
  [ -n "$STRESS_PID" ] && kill "$STRESS_PID" 2>/dev/null || true
  pkill -f '[o]rg.apache.cassandra.stress.Stress' 2>/dev/null || true
  [ -n "$SAMPLER_PID" ] && kill -TERM "$SAMPLER_PID" 2>/dev/null || true
  pkill -f "[c]dc-sampler202.py" 2>/dev/null || true
  stop_node
  exit $rc
}
trap cleanup EXIT

run() {
  local label=$1 T mode=blocking sparse=no
  case $label in
    b64) T=64;; b128) T=128;; b256) T=256;; u4096) T=4096;;
    nb64) T=64; mode=nonblocking;; sp128) T=128; sparse=yes;;
    *) echo "bad label $label"; return 2;;
  esac
  local D=$LB/$label; mkdir -p $D
  exec > >(tee -a $D/session.log) 2>&1
  log "== $label T=${T}MiB mode=$mode sparse=$sparse"
  daemon_up && { log "FAIL: a CassandraDaemon is running"; return 1; }
  ss -ltn | grep -qE ':(7000|7199|9042)\b' && { log "FAIL: port busy"; ss -ltn | grep -E ':(7000|7199|9042)\b'; return 1; }
  # 1. wipe
  set -x
  rm -rf $R/data $R/commitlog $R/cdc_raw $R/hints $R/saved_caches $R/pid $R/stress-*.log $R/stress-*.out
  mkdir -p $R/data $R/commitlog $R/cdc_raw $R/hints $R/saved_caches
  [ $sparse = yes ] && truncate -s 1G $R/cdc_raw/sparse.bin
  ls -ls $R/cdc_raw
  # 2. yaml
  cp $C/conf/cassandra.yaml.orig $C/conf/cassandra.yaml
  sed -i 's/^cdc_enabled: false$/cdc_enabled: true/; s/^commitlog_segment_size: 32MiB$/commitlog_segment_size: 8MiB/' $C/conf/cassandra.yaml
  cat >> $C/conf/cassandra.yaml <<YAML
cdc_block_writes: $([ $mode = blocking ] && echo true || echo false)
cdc_total_space: ${T}MiB
cdc_free_space_check_interval: 250ms
commitlog_total_space: 2048MiB
cdc_raw_directory: $R/cdc_raw
commitlog_directory: $R/commitlog
data_file_directories: [$R/data]
hints_directory: $R/hints
saved_caches_directory: $R/saved_caches
YAML
  diff $C/conf/cassandra.yaml.orig $C/conf/cassandra.yaml > $D/yaml.diff
  set +x
  cat $D/yaml.diff
  [ -d $C/logs ] && [ -n "$(ls -A $C/logs 2>/dev/null)" ] && rm -rf $C/logs
  mkdir -p $C/logs
  ulimit -n 100000
  log "start node"
  (cd $C && bin/cassandra -p $R/pid > $D/stdout.txt 2>&1)
  local i=0
  until [ -s $R/pid ] && [ "$(nt statusbinary)" = running ] && nt status | grep -q '^UN'; do
    sleep 1; i=$((i+1)); daemon_up || { log "FAIL: daemon died at start"; tail -30 $C/logs/system.log; return 1; }
    [ $i -ge 240 ] && { log "FAIL: start timeout"; return 1; }
  done
  log "node up after ${i}s; pid $(cat $R/pid)"
  grep 'cdc_enabled is true' $C/logs/system.log | head -2
  (cd $C && timeout 60 bin/cqlsh -f $H/schema.cql) 2>&1 | tee $D/schema.txt
  (cd $C && timeout 60 bin/cqlsh -e "SELECT name, value FROM system_views.settings WHERE name IN ('cdc_enabled','cdc_total_space','cdc_block_writes','commitlog_segment_size','commitlog_total_space','cdc_raw_directory','cdc_free_space_check_interval','max_mutation_size','commitlog_disk_access_mode')") 2>&1 | tee $D/settings.txt
  # 4. sampler
  python3 $H/cdc-sampler202.py $R $C $D/samples-$T.csv 2 > $D/sampler.err 2>&1 &
  SAMPLER_PID=$!
  sleep 6; tail -2 $D/samples-$T.csv
  # 5. stress
  echo "$(now),stress_start" >> $D/phases.csv; log "stress start"
  (cd $C && tools/bin/cassandra-stress user profile=$H/cdc-profile.yaml "ops(insert=1)" n=300000 no-warmup -rate threads=16 -errors ignore retries=0 -node 127.0.0.1 -log interval=2 file=$R/stress-$T.log) > $R/stress-$T.out 2>&1 &
  STRESS_PID=$!
  local s0; s0=$(now)
  while kill -0 $STRESS_PID 2>/dev/null; do sleep 2; [ $(( $(now) - s0 )) -gt 900000 ] && { log "stress >900 s: killed"; kill $STRESS_PID; break; }; done
  wait $STRESS_PID 2>/dev/null; STRESS_PID=""
  echo "$(now),stress_end" >> $D/phases.csv; log "stress end after $(( ($(now)-s0)/1000 )) s"
  grep -E 'Op rate|Partition rate|Row rate|Total partitions|Total errors|Total operation time|Latency mean' $R/stress-$T.out | tee $D/stress-summary.txt
  head -40 $R/stress-$T.out > $D/stress-head.txt
  grep -v -iE 'exception|error|at |rejecting|^\s*$' $R/stress-$T.log | head -200 > $D/stress-intervals.txt || true
  cp $R/stress-$T.log $D/stress-$T.interval.log 2>/dev/null; gzip -f $D/stress-$T.interval.log 2>/dev/null || true
  # 6. 30 s, flush, 60 s
  sleep 30
  echo "$(now),flush" >> $D/phases.csv; log "flush"; nt flush; log "flush done"
  sleep 60
  echo "$(now),post_flush_end" >> $D/phases.csv
  ls -ls $R/cdc_raw > $D/cdc_raw-after-flush.txt
  # 7. release control (capped blocking runs)
  if [ $mode = blocking ] && [ $T -lt 4096 ] && [ $sparse = no ]; then
    echo "$(now),release" >> $D/phases.csv; log "release: delete *.log and *_cdc.idx in cdc_raw"
    rm -f $R/cdc_raw/*.log $R/cdc_raw/*_cdc.idx
    python3 $H/release-probe.py $C 2>&1 | tee $D/release.txt
    echo "$(now),release_end" >> $D/phases.csv
    sleep 4
  fi
  # 8. stop
  echo "$(now),stop" >> $D/phases.csv
  kill -TERM $SAMPLER_PID 2>/dev/null; wait $SAMPLER_PID 2>/dev/null; SAMPLER_PID=""
  log "stop node"; stop_node
  daemon_up && log "FAIL: daemon still up" || log "daemon gone"
  pgrep -af 'CassandraDaemon|cassandra-stress|stress.Stress' || log "no Cassandra/stress process"
  cp $C/logs/system.log $D/system.log; grep -h 'Rejecting mutation\|CDC\|cdc' $C/logs/debug.log 2>/dev/null | head -100 > $D/debug-cdc-excerpt.txt || true
  grep -c '^ERROR' $D/system.log | sed 's/^/ERROR lines in system.log: /'
  grep -c 'Rejecting mutation' $D/system.log | sed 's/^/Rejecting mutation lines: /'
  du -sB1 $R/data $R/commitlog $R/cdc_raw | tee $D/du-end.txt; df -B1 $R | tee -a $D/du-end.txt
  rm -rf $R/data $R/commitlog $R/cdc_raw $R/hints $R/saved_caches $R/stress-$T.log $R/stress-$T.out
  log "== $label done"
}
[ -f $C/conf/cassandra.yaml.orig ] || cp $C/conf/cassandra.yaml $C/conf/cassandra.yaml.orig
labels=("$@"); [ "${1:-}" = all ] && labels=(b64 b128 b256 u4096 nb64 sp128)
for l in "${labels[@]}"; do ( run $l ) || { log "run $l failed"; exit 1; }; done
log "ALL DONE"
