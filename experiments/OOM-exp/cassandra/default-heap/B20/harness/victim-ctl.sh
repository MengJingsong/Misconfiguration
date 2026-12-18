#!/usr/bin/env bash
# A11 B20 victim controller (pc89, local), adapted from stage 2's victim-ctl.sh. One single-node Cassandra 5.0.9 per
# lifetime, unmodified build copied from /mydata/s4/cassandra-base. Only the directories change in cassandra.yaml
# (environment; everything else shipped) -- except LOADER=1 (data preparation only, DESIGN §5), which adds
# memtable_heap_space: 56GiB and memtable_cleanup_threshold: 0.95 so that each wide fragment is one flush
# (first attempt with 40GiB flushed at ~4,100 rows: the pool counts ≈ 1.33 x the value bytes; aborted before any fragment completed).
#   victim-ctl.sh start <label> <heap e.g. 48G | default> <direct e.g. 4096M | default> [extra JVM opts]
#   victim-ctl.sh ready|stop|alive|pid <label>
# heap/direct 'default': MAX_HEAP_SIZE, HEAP_NEWSIZE, MAX_DIRECT_MEMORY_SIZE unset -> cassandra-env.sh resolves them.
# Heap dumps go to $DUMPDIR (default /dev/shm/a11-B20/dump-<label>).
# Launch: setsid nohup systemd-run --user --scope -p MemorySwapMax=0 (no MemoryMax: the budget is the heap).
set -uo pipefail
ROOT=/mydata/jingsong-oom/a11-B20
BUILD=$ROOT/tree
NT="$BUILD/bin/nodetool -h 127.0.0.1"
JCMD=/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd   # pc89: JDK 11 is a JRE; JDK 8 jcmd attaches (A17 R22)
log(){ echo "[$(TZ=America/New_York date '+%F %T %Z')] $*"; }
rd(){ echo "$ROOT/runs/$1"; }
pid(){ pgrep -f "Dcassandra.logdir=$(rd "$1")/logs " | head -1; }

start(){
  local L=$1 HEAP=$2 DIRECT=$3 EXTRA=${4:-} R; R=$(rd "$L")
  local jp; for jp in $(pgrep -x java); do
    if tr '\0' ' ' < /proc/$jp/cmdline 2>/dev/null | grep -q 'org.apache.cassandra.service.CassandraDaemon'; then log "REFUSE: a CassandraDaemon is already running (pid $jp)"; return 1; fi
  done
  [ -d "$ROOT/work/data" ] || { log "no $ROOT/work/data"; return 1; }
  rm -rf "$R"; mkdir -p "$R/logs"
  local DD=${DUMPDIR:-/dev/shm/a11-B20/dump-$L}; mkdir -p "$DD"; echo "$DD" > "$R/dumpdir"
  cp -r "$ROOT/conf-pristine" "$R/conf"
  local y=$R/conf/cassandra.yaml
  sed -i \
    -e "s|^# data_file_directories:|data_file_directories:|" \
    -e "s|^#     - /var/lib/cassandra/data|    - $ROOT/work/data|" \
    -e "s|^# commitlog_directory: /var/lib/cassandra/commitlog|commitlog_directory: $ROOT/work/commitlog|" \
    -e "s|^# hints_directory: /var/lib/cassandra/hints|hints_directory: $ROOT/work/hints|" \
    -e "s|^# saved_caches_directory: /var/lib/cassandra/saved_caches|saved_caches_directory: $ROOT/work/saved_caches|" \
    -e "s|^# cdc_raw_directory: /var/lib/cassandra/cdc_raw|cdc_raw_directory: $ROOT/work/cdc_raw|" \
    "$y"
  if [ "${LOADER:-0}" = 1 ]; then printf '\n# A11 B20 loader only (data preparation, not a reading)\nmemtable_heap_space: 56GiB\nmemtable_cleanup_threshold: 0.95\n' >> "$y"; fi
  diff "$ROOT/conf-pristine/cassandra.yaml" "$y" > "$R/yaml.diff"
  echo "label=$L heap=$HEAP direct=$DIRECT loader=${LOADER:-0} extra=[$EXTRA] start=$(date -u +%FT%TZ)" > "$R/run.meta"
  sha256sum "$BUILD"/build/apache-cassandra-*.jar >> "$R/run.meta" 2>&1
  local ENVSET="env -u MAX_HEAP_SIZE -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE -u JVM_OPTS"
  [ "$HEAP" != default ] && ENVSET="$ENVSET MAX_HEAP_SIZE=$HEAP"
  [ "$DIRECT" != default ] && ENVSET="$ENVSET MAX_DIRECT_MEMORY_SIZE=$DIRECT"
  ( cd "$R" && $ENVSET CASSANDRA_CONF=$R/conf CASSANDRA_LOG_DIR=$R/logs \
    CASSANDRA_HEAPDUMP_DIR=$DD JVM_EXTRA_OPTS="$EXTRA" \
    setsid nohup systemd-run --user --scope --unit="a11b20-$L-$(date +%s)" -p MemorySwapMax=0 \
      "$BUILD/bin/cassandra" -f < /dev/null > "$R/stdout.log" 2>&1 & )
  local i p=""; for i in $(seq 1 30); do sleep 1; p=$(pid "$L"); [ -n "$p" ] && break; done
  [ -z "$p" ] && { log "no java pid for $L"; return 1; }
  echo "$p" > "$R/cass.pid"
  log "started $L pid $p"
}

ready(){
  local L=$1 i R; R=$(rd "$L")
  for i in $(seq 1 150); do
    if grep -q "Starting listening for CQL clients" "$R/logs/system.log" 2>/dev/null; then
      log "ready $L"
      local P; P=$(cat "$R/cass.pid")
      tr '\0' '\n' < /proc/$P/cmdline > "$R/cmdline.txt"
      grep -E '^-Xm[sx]|MaxDirect|HeapDump|OnOutOfMemory|UseG1|G1HeapRegion|javaagent|Xlog|G1NewSize|MaxGCPause|AlwaysPreTouch' "$R/cmdline.txt" | tr '\n' ' ' | sed 's/^/resolved: /' >> "$R/run.meta"; echo >> "$R/run.meta"
      timeout 60 $JCMD "$P" VM.flags > "$R/vmflags.txt" 2>&1
      tr ' ' '\n' < "$R/vmflags.txt" | grep -E '^-XX:(MaxHeapSize|InitialHeapSize|MaxDirectMemorySize|G1HeapRegionSize|ParallelGCThreads|ConcGCThreads|\+UseG1GC)' | tr '\n' ' ' | sed 's/^/vmflags: /' >> "$R/run.meta"; echo >> "$R/run.meta"
      grep -h -E "concurrent_index_builders=" "$R/logs/system.log" | head -1 | tr ';' '\n' | grep -oE "(concurrent_index_builders|memtable_heap_space|memtable_offheap_space|memtable_flush_writers|memtable_cleanup_threshold|memtable_allocation_type|key_cache_size|column_index_size|column_index_cache_size|compaction_throughput|default_secondary_index|default_secondary_index_enabled|secondary_indexes_enabled|partition_size_fail_threshold|column_value_size_fail_threshold|commitlog_segment_size|native_transport_max_frame_size|auto_snapshot)=[^,]*" | sed 's/^/config: /' >> "$R/run.meta"
      grep -h "Heap size:\|Global memtable" "$R/logs/system.log" | head -3 | cut -c1-400 | sed 's/^/log: /' >> "$R/run.meta"
      return 0
    fi
    [ "$(alive "$L")" = DEAD ] && { log "died during start"; return 1; }
    sleep 2
  done
  log "not ready in 300 s"; return 1
}

stop(){
  local L=$1 R p; R=$(rd "$L"); p=$(cat "$R/cass.pid" 2>/dev/null)
  if [ -n "$p" ] && kill -0 "$p" 2>/dev/null; then
    timeout 3600 $NT drain > "$R/drain.out" 2>&1
    kill "$p"; for i in $(seq 1 60); do kill -0 "$p" 2>/dev/null || break; sleep 1; done
    kill -0 "$p" 2>/dev/null && kill -9 "$p"
  fi
  log "stopped $L"
}

alive(){ local p; p=$(cat "$(rd "$1")/cass.pid" 2>/dev/null); if [ -n "$p" ] && kill -0 "$p" 2>/dev/null; then echo ALIVE; else echo DEAD; fi; }

cmd=$1; shift
case $cmd in
  start) start "$@";; ready) ready "$@";; stop) stop "$@";; alive) alive "$@";; pid) pid "$@";;
  *) echo "unknown $cmd"; exit 2;;
esac
